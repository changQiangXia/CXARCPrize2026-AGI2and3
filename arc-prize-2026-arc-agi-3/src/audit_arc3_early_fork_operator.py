"""Audit the ARC3 level-1 early goal-fork operator offline."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from math import comb
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
RANKING_AUDIT = ROOT / "research" / "ARC3_OPTIMAL_ROUTE_RANKING_AUDIT.json"
SKYFALL_AUDIT = ROOT / "research" / "SKYFALL_OPERATOR_COUNTERFACTUAL.json"
TUFA_BENCHMARK = (
    ROOT / "external" / "tufa_duck_example_run" / "benchmark.json"
)
TUFA_EVENTS = ROOT / "external" / "tufa_duck_example_run" / "events"
DEFAULT_JSON = ROOT / "research" / "ARC3_EARLY_FORK_OPERATOR_AUDIT.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_EARLY_FORK_OPERATOR_AUDIT.md"
FORK_BOOTSTRAP_SEED = 20261025
FORK_BOOTSTRAP_REPLICATES = 10_000


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rate(hits: int, total: int) -> float:
    return float(hits) / total if total else 0.0


def _exact_two_sided_binomial(
    wins: int,
    losses: int,
) -> float:
    trials = wins + losses
    if trials == 0:
        return 1.0
    tail = sum(
        comb(trials, index)
        for index in range(min(wins, losses) + 1)
    ) / (2**trials)
    return min(1.0, 2.0 * tail)


def _fisher_exact_two_sided(
    a: int,
    b: int,
    c: int,
    d: int,
) -> float:
    row1 = a + b
    row2 = c + d
    col1 = a + c
    total = row1 + row2
    if total == 0:
        return 1.0

    def probability(cell: int) -> float:
        return (
            comb(row1, cell) * comb(row2, col1 - cell)
        ) / comb(total, col1)

    observed = probability(a)
    low = max(0, col1 - row2)
    high = min(row1, col1)
    return min(
        1.0,
        sum(
            value
            for cell in range(low, high + 1)
            if (value := probability(cell)) <= observed + 1e-15
        ),
    )


def _cluster_bootstrap(
    deltas: list[float],
) -> dict[str, Any]:
    if not deltas:
        return {
            "games": 0,
            "mean_delta": 0.0,
            "ci95_low": 0.0,
            "ci95_median": 0.0,
            "ci95_high": 0.0,
            "wins_ties_losses": {"wins": 0, "ties": 0, "losses": 0},
        }
    values = np.asarray(deltas, dtype=float)
    rng = np.random.default_rng(FORK_BOOTSTRAP_SEED)
    samples = []
    for _ in range(FORK_BOOTSTRAP_REPLICATES):
        draw = values[rng.integers(0, len(values), len(values))]
        samples.append(float(draw.mean()))
    low, median, high = np.quantile(samples, [0.025, 0.5, 0.975])
    return {
        "games": len(values),
        "mean_delta": float(values.mean()),
        "ci95_low": float(low),
        "ci95_median": float(median),
        "ci95_high": float(high),
        "wins_ties_losses": {
            "wins": int((values > 0).sum()),
            "ties": int((values == 0).sum()),
            "losses": int((values < 0).sum()),
        },
    }


def ranking_offset_summary(
    ranking_audit: dict[str, Any],
) -> dict[int, dict[str, Any]]:
    counts: dict[int, dict[str, dict[str, int]]] = {}
    for row in ranking_audit.get("records", []):
        offset = int(row["offset"])
        strategy_counts = counts.setdefault(offset, {})
        for result in row.get("strategies", []):
            name = str(result["strategy"])
            one = strategy_counts.setdefault(
                name,
                {"checkpoints": 0, "rank1": 0, "any": 0},
            )
            one["checkpoints"] += 1
            one["rank1"] += int(bool(result.get("rank1_state_hit")))
            one["any"] += int(bool(result.get("any_state_hit")))
    rendered = {}
    for offset, strategies in sorted(counts.items()):
        current = strategies["current"]
        selected = strategies.get(
            "conditional_noop",
            strategies["continuation"],
        )
        rendered[offset] = {
            "checkpoints": current["checkpoints"],
            "current_rank1_hits": current["rank1"],
            "current_rank1_state_rate": _rate(
                current["rank1"],
                current["checkpoints"],
            ),
            "selected_rank1_hits": selected["rank1"],
            "selected_rank1_state_rate": _rate(
                selected["rank1"],
                selected["checkpoints"],
            ),
            "current_any_hits": current["any"],
            "current_any_state_rate": _rate(
                current["any"],
                current["checkpoints"],
            ),
            "selected_any_hits": selected["any"],
            "selected_any_state_rate": _rate(
                selected["any"],
                selected["checkpoints"],
            ),
        }
        per_game_counts = {}
        for row in ranking_audit.get("records", []):
            if int(row["offset"]) != offset:
                continue
            strategy_map = {
                str(result["strategy"]): result
                for result in row.get("strategies", [])
            }
            row_current = strategy_map.get("current")
            row_selected = strategy_map.get(
                "conditional_noop",
                strategy_map.get("continuation"),
            )
            if row_current is None or row_selected is None:
                continue
            game_counts = per_game_counts.setdefault(
                str(row["game"]),
                {"current": [0, 0], "selected": [0, 0]},
            )
            for name, result in (
                ("current", row_current),
                ("selected", row_selected),
            ):
                game_counts[name][0] += int(
                    bool(result.get("rank1_state_hit"))
                )
                game_counts[name][1] += 1
        per_game = {}
        deltas = []
        for game, game_counts in sorted(per_game_counts.items()):
            current_rate = _rate(
                game_counts["current"][0],
                game_counts["current"][1],
            )
            selected_rate = _rate(
                game_counts["selected"][0],
                game_counts["selected"][1],
            )
            delta = selected_rate - current_rate
            deltas.append(delta)
            per_game[game] = {
                "current_rank1_state_rate": current_rate,
                "selected_rank1_state_rate": selected_rate,
                "delta": delta,
                "checkpoints": game_counts["current"][1],
            }
        rendered[offset]["per_game"] = per_game
        rendered[offset]["game_cluster_bootstrap_rank1_delta"] = (
            _cluster_bootstrap(deltas)
        )
        level1_games = {}
        selected_only = current_only = both = neither = 0
        for row in ranking_audit.get("records", []):
            if int(row["offset"]) != offset or int(row["level"]) != 1:
                continue
            strategy_map = {
                str(result["strategy"]): result
                for result in row.get("strategies", [])
            }
            row_current = strategy_map.get("current")
            row_selected = strategy_map.get(
                "conditional_noop",
                strategy_map.get("continuation"),
            )
            if row_current is None or row_selected is None:
                continue
            game = str(row["game"])
            counts = level1_games.setdefault(
                game,
                {"current": [0, 0], "selected": [0, 0]},
            )
            for name, result in (
                ("current", row_current),
                ("selected", row_selected),
            ):
                counts[name][0] += int(
                    bool(result.get("rank1_state_hit"))
                )
                counts[name][1] += 1
            current_hit = bool(row_current.get("rank1_state_hit"))
            selected_hit = bool(row_selected.get("rank1_state_hit"))
            if selected_hit and current_hit:
                both += 1
            elif selected_hit:
                selected_only += 1
            elif current_hit:
                current_only += 1
            else:
                neither += 1
        level1_per_game = {}
        level1_deltas = []
        for game, counts in sorted(level1_games.items()):
            current_hits, checkpoints = counts["current"]
            selected_hits, _ = counts["selected"]
            current_rate = _rate(current_hits, checkpoints)
            selected_rate = _rate(selected_hits, checkpoints)
            level1_deltas.append(selected_rate - current_rate)
            level1_per_game[game] = {
                "checkpoints": checkpoints,
                "current_rank1_hits": current_hits,
                "selected_rank1_hits": selected_hits,
                "current_rank1_state_rate": current_rate,
                "selected_rank1_state_rate": selected_rate,
                "delta": selected_rate - current_rate,
            }
        sign_wins = sum(delta > 0 for delta in level1_deltas)
        sign_losses = sum(delta < 0 for delta in level1_deltas)
        rendered[offset]["level1_only"] = {
            "checkpoints": sum(
                values["current"][1]
                for values in level1_games.values()
            ),
            "games": len(level1_games),
            "current_rank1_hits": sum(
                values["current"][0]
                for values in level1_games.values()
            ),
            "selected_rank1_hits": sum(
                values["selected"][0]
                for values in level1_games.values()
            ),
            "current_rank1_state_rate": _rate(
                sum(
                    values["current"][0]
                    for values in level1_games.values()
                ),
                sum(
                    values["current"][1]
                    for values in level1_games.values()
                ),
            ),
            "selected_rank1_state_rate": _rate(
                sum(
                    values["selected"][0]
                    for values in level1_games.values()
                ),
                sum(
                    values["current"][1]
                    for values in level1_games.values()
                ),
            ),
            "game_cluster_bootstrap_rank1_delta": _cluster_bootstrap(
                level1_deltas
            ),
            "per_game": level1_per_game,
            "paired_checkpoint_counts": {
                "selected_only": selected_only,
                "current_only": current_only,
                "both": both,
                "neither": neither,
            },
            "mcnemar_exact_two_sided_p": _exact_two_sided_binomial(
                selected_only,
                current_only,
            ),
            "game_sign_test_exact_two_sided_p": (
                _exact_two_sided_binomial(
                    sign_wins,
                    sign_losses,
                )
            ),
        }
    return rendered


def tufa_trigger_summary(benchmark: dict[str, Any]) -> dict[int, dict[str, Any]]:
    runs = benchmark.get("game_runs", [])
    output = {}
    for offset in (4, 6, 8):
        triggered = completed = failed = 0
        for run in runs:
            actions = run.get("actions_per_level") or []
            if not actions or int(actions[0]) < offset:
                continue
            triggered += 1
            if int(run.get("levels_completed") or 0) >= 1:
                completed += 1
            else:
                failed += 1
        output[offset] = {
            "runs": len(runs),
            "triggers": triggered,
            "trigger_rate_per_run": _rate(triggered, len(runs)),
            "level1_completed": completed,
            "level1_failed": failed,
            "failed_share": _rate(failed, triggered),
        }
    return output


def _transition_kind(before: np.ndarray, after: np.ndarray) -> str:
    changed = before != after
    count = int(changed.sum())
    if count == 0:
        return "noop"
    border = np.zeros_like(changed, dtype=bool)
    border[0, :] = True
    border[-1, :] = True
    border[:, 0] = True
    border[:, -1] = True
    if not (changed & ~border).any():
        return "border_only"
    return "gameplay_change"


def tufa_retry_summary(events_dir: Path, offset: int = 8) -> dict[str, Any]:
    files = sorted(events_dir.glob("*_p0_events.jsonl"))
    total = retryable = completed = failed = 0
    for path in files:
        rows = []
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row.get("type") == "action":
                rows.append(row)
                if row.get("level_completed"):
                    break
        if len(rows) < offset:
            continue
        total += 1
        before = np.asarray(rows[offset - 2]["board"], dtype=np.int16)
        after = np.asarray(rows[offset - 1]["board"], dtype=np.int16)
        if _transition_kind(before, after) in {"noop", "border_only"}:
            retryable += 1
            if any(row.get("level_completed") for row in rows):
                completed += 1
            else:
                failed += 1
    return {
        "offset": offset,
        "event_files": len(files),
        "level1_started": total,
        "retryable_actions": retryable,
        "retry_rate": _rate(retryable, total),
        "retryable_completed_level1": completed,
        "retryable_failed_level1": failed,
        "retryable_failed_share": _rate(failed, retryable),
    }


def skyfall_offset_summary(
    audit: dict[str, Any],
    offset: int = 8,
) -> dict[str, Any]:
    rank1 = []
    for game in audit.get("games", []):
        for row in game.get("records", []):
            if int(row.get("checkpoint") or 0) == offset:
                rank1.append(bool(row.get("probe_advances_canonical")))
    return {
        "offset": offset,
        "games": len(
            {
                str(game.get("game"))
                for game in audit.get("games", [])
                if any(
                    int(row.get("checkpoint") or 0) == offset
                    for row in game.get("records", [])
                )
            }
        ),
        "rank1_probes": len(rank1),
        "rank1_canonical_hits": sum(rank1),
        "rank1_canonical_rate": _rate(sum(rank1), len(rank1)),
    }


def tufa_pass0_completion_association(
    ranking_audit: dict[str, Any],
    benchmark: dict[str, Any],
    events_dir: Path,
    *,
    offset: int = 8,
) -> dict[str, Any]:
    """Measure whether a level-1 route hit co-occurs with pass-0 completion."""

    records = {}
    for row in ranking_audit.get("records", []):
        if int(row.get("level")) != 1 or int(row.get("offset")) != offset:
            continue
        strategies = {
            str(result["strategy"]): result
            for result in row.get("strategies", [])
        }
        selected = strategies.get(
            "conditional_noop",
            strategies.get("continuation"),
        )
        current = strategies.get("current")
        if selected is None or current is None:
            continue
        records[str(row["game"]).split("-")[0]] = {
            "selected_rank1_state_hit": bool(
                selected.get("rank1_state_hit")
            ),
            "current_rank1_state_hit": bool(
                current.get("rank1_state_hit")
            ),
        }
    first_runs = {}
    for run in benchmark.get("game_runs", []):
        short = str(run["game_id"]).split("-")[0]
        first_runs.setdefault(short, run)
    rows = []
    for path in sorted(events_dir.glob("*_p0_events.jsonl")):
        short = path.name.split("-")[0]
        if short not in records or short not in first_runs:
            continue
        completed = any(
            bool(row.get("level_completed"))
            for row in (
                json.loads(line)
                for line in path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            )
            if row.get("type") == "action"
        )
        rows.append(
            {
                "game": short,
                **records[short],
                "pass0_level1_completed": completed,
                "pass0_final_score": float(
                    first_runs[short]["final_score"]
                ),
            }
        )
    hit_rows = [
        row for row in rows if row["selected_rank1_state_hit"]
    ]
    miss_rows = [
        row for row in rows if not row["selected_rank1_state_hit"]
    ]
    hit_completed = sum(
        row["pass0_level1_completed"] for row in hit_rows
    )
    miss_completed = sum(
        row["pass0_level1_completed"] for row in miss_rows
    )
    hit_rate = _rate(hit_completed, len(hit_rows))
    miss_rate = _rate(miss_completed, len(miss_rows))
    hit_scores = np.asarray(
        [row["pass0_final_score"] for row in hit_rows],
        dtype=float,
    )
    miss_scores = np.asarray(
        [row["pass0_final_score"] for row in miss_rows],
        dtype=float,
    )
    score_delta = (
        float(hit_scores.mean() - miss_scores.mean())
        if len(hit_scores) and len(miss_scores)
        else 0.0
    )
    rng = np.random.default_rng(FORK_BOOTSTRAP_SEED)
    score_deltas = []
    completion_deltas = []
    if len(hit_rows) and len(miss_rows):
        for _ in range(FORK_BOOTSTRAP_REPLICATES):
            hit_draw = rng.choice(hit_scores, len(hit_scores))
            miss_draw = rng.choice(miss_scores, len(miss_scores))
            score_deltas.append(
                float(hit_draw.mean() - miss_draw.mean())
            )
            hit_completion = rng.binomial(len(hit_rows), hit_rate)
            miss_completion = rng.binomial(len(miss_rows), miss_rate)
            completion_deltas.append(
                hit_completion / len(hit_rows)
                - miss_completion / len(miss_rows)
            )
    score_ci = (
        np.quantile(score_deltas, [0.025, 0.975]).tolist()
        if score_deltas
        else [0.0, 0.0]
    )
    completion_ci = (
        np.quantile(completion_deltas, [0.025, 0.975]).tolist()
        if completion_deltas
        else [0.0, 0.0]
    )
    return {
        "offset": offset,
        "games": len(rows),
        "selected_rank1_hit_games": len(hit_rows),
        "selected_rank1_miss_games": len(miss_rows),
        "hit_level1_completed": hit_completed,
        "miss_level1_completed": miss_completed,
        "hit_completion_rate": hit_rate,
        "miss_completion_rate": miss_rate,
        "completion_risk_difference": hit_rate - miss_rate,
        "completion_risk_difference_bootstrap_95": completion_ci,
        "completion_fisher_exact_two_sided_p": _fisher_exact_two_sided(
            hit_completed,
            len(hit_rows) - hit_completed,
            miss_completed,
            len(miss_rows) - miss_completed,
        ),
        "mean_pass0_final_score_hit": (
            float(hit_scores.mean()) if len(hit_scores) else 0.0
        ),
        "mean_pass0_final_score_miss": (
            float(miss_scores.mean()) if len(miss_scores) else 0.0
        ),
        "pass0_final_score_delta": score_delta,
        "pass0_final_score_delta_bootstrap_95": score_ci,
        "claim_boundary": (
            "Ecological association between canonical-route hit and the "
            "separate Tufa pass-0 outcome. It is not a fork intervention and "
            "cannot prove completion uplift."
        ),
        "rows": rows,
    }


def build_report(
    ranking_path: Path = RANKING_AUDIT,
    skyfall_path: Path = SKYFALL_AUDIT,
    benchmark_path: Path = TUFA_BENCHMARK,
    events_dir: Path = TUFA_EVENTS,
) -> dict[str, Any]:
    ranking = json.loads(ranking_path.read_text(encoding="utf-8"))
    skyfall = json.loads(skyfall_path.read_text(encoding="utf-8"))
    benchmark = json.loads(benchmark_path.read_text(encoding="utf-8"))
    offsets = ranking_offset_summary(ranking)
    if 4 not in offsets or 8 not in offsets:
        raise ValueError("ranking audit must contain offsets 4 and 8")
    completion_association = tufa_pass0_completion_association(
        ranking,
        benchmark,
        events_dir,
        offset=8,
    )
    level1_offset8 = offsets[8]["level1_only"]
    summary = {
        "offset_4_checkpoints": offsets[4]["checkpoints"],
        "offset_4_current_rank1_state_rate": offsets[4][
            "current_rank1_state_rate"
        ],
        "offset_4_rank1_state_rate": offsets[4][
            "selected_rank1_state_rate"
        ],
        "offset_8_checkpoints": offsets[8]["checkpoints"],
        "offset_8_current_rank1_state_rate": offsets[8][
            "current_rank1_state_rate"
        ],
        "offset_8_rank1_state_rate": offsets[8][
            "selected_rank1_state_rate"
        ],
        "offset_8_level1_mcnemar_exact_two_sided_p": level1_offset8[
            "mcnemar_exact_two_sided_p"
        ],
        "offset_8_level1_game_sign_test_exact_two_sided_p": (
            level1_offset8[
                "game_sign_test_exact_two_sided_p"
            ]
        ),
        "offset_8_pass0_completion_risk_difference": (
            completion_association["completion_risk_difference"]
        ),
        "offset_8_pass0_completion_fisher_exact_two_sided_p": (
            completion_association[
                "completion_fisher_exact_two_sided_p"
            ]
        ),
        "offset_8_skyfall_rank1_canonical_rate": skyfall_offset_summary(
            skyfall
        )["rank1_canonical_rate"],
        "maximum_initial_forks_per_game": 1,
        "maximum_contradiction_retries_per_game": 1,
        "total_probe_cap_per_level": 2,
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "purpose": (
            "Offline audit of an early level-1 goal fork and one "
            "no-op/HUD-only contradiction retry."
        ),
        "claim_boundary": (
            "This audit selects timing and bounds operator exposure. It does "
            "not estimate hidden score or prove extra level completion."
        ),
        "sources": {
            "ranking_audit": {
                "path": str(ranking_path),
                "sha256": _sha256(ranking_path),
            },
            "skyfall_audit": {
                "path": str(skyfall_path),
                "sha256": _sha256(skyfall_path),
            },
            "tufa_benchmark": {
                "path": str(benchmark_path),
                "sha256": _sha256(benchmark_path),
            },
            "tufa_events": {
                "path": str(events_dir),
                "files": len(list(events_dir.glob("*_p0_events.jsonl"))),
            },
        },
        "ranking_offsets": offsets,
        "tufa_trigger_frequency": tufa_trigger_summary(benchmark),
        "tufa_retry_opportunity": tufa_retry_summary(events_dir),
        "tufa_pass0_completion_association": completion_association,
        "skyfall": skyfall_offset_summary(skyfall),
        "summary": summary,
    }


def render_markdown(report: dict[str, Any]) -> str:
    offsets = report["ranking_offsets"]
    triggers = report["tufa_trigger_frequency"]
    retry = report["tufa_retry_opportunity"]
    skyfall = report["skyfall"]
    lines = [
        "# ARC-AGI-3 Early Goal-Fork Operator Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        "This audit selects the early-fork timing and exposure cap. It does "
        "not establish a hidden score gain.",
        "",
        "## Successful-route ranking at early offsets",
        "",
        "| Offset | Checkpoints | Current rank-1 | Fork rank-1 | Delta |",
        "|---:|---:|---:|---:|---:|",
    ]
    for offset in (4, 8):
        row = offsets[offset]
        lines.append(
            f"| {offset} | {row['checkpoints']} | "
            f"{row['current_rank1_state_rate']:.3f} | "
            f"{row['selected_rank1_state_rate']:.3f} | "
            f"{row['selected_rank1_state_rate'] - row['current_rank1_state_rate']:+.3f} |"
        )
    lines.extend(
        [
            "",
            "Game-cluster bootstrap on the rank-1 delta:",
            "",
            "| Offset | Games | Mean delta | 95% CI | W/T/L |",
            "|---:|---:|---:|---:|---:|",
        ]
    )
    for offset in (4, 8):
        bootstrap = offsets[offset]["game_cluster_bootstrap_rank1_delta"]
        wtl = bootstrap["wins_ties_losses"]
        lines.append(
            f"| {offset} | {bootstrap['games']} | "
            f"{bootstrap['mean_delta']:+.3f} | "
            f"[{bootstrap['ci95_low']:+.3f}, "
            f"{bootstrap['ci95_high']:+.3f}] | "
            f"{wtl['wins']}/{wtl['ties']}/{wtl['losses']} |"
        )
    lines.extend(
        [
            "",
            "Level-1-only checkpoints, matching the candidate scope:",
            "",
            "| Offset | Games | Current rank-1 | Fork rank-1 | Mean delta | 95% CI | W/T/L |",
            "|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for offset in (4, 8):
        row = offsets[offset]["level1_only"]
        bootstrap = row["game_cluster_bootstrap_rank1_delta"]
        wtl = bootstrap["wins_ties_losses"]
        lines.append(
            f"| {offset} | {row['games']} | "
            f"{row['current_rank1_state_rate']:.3f} | "
            f"{row['selected_rank1_state_rate']:.3f} | "
            f"{bootstrap['mean_delta']:+.3f} | "
            f"[{bootstrap['ci95_low']:+.3f}, "
            f"{bootstrap['ci95_high']:+.3f}] | "
            f"{wtl['wins']}/{wtl['ties']}/{wtl['losses']} |"
        )
    lines.extend(
        [
            "",
            "Paired checkpoint significance:",
            "",
            "| Offset | Selected only | Current only | Both | Neither | "
            "McNemar exact p | Game sign-test p |",
            "|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for offset in (4, 8):
        row = offsets[offset]["level1_only"]
        counts = row["paired_checkpoint_counts"]
        lines.append(
            f"| {offset} | {counts['selected_only']} | "
            f"{counts['current_only']} | {counts['both']} | "
            f"{counts['neither']} | "
            f"{row['mcnemar_exact_two_sided_p']:.4f} | "
            f"{row['game_sign_test_exact_two_sided_p']:.4f} |"
        )
    association = report["tufa_pass0_completion_association"]
    lines.extend(
        [
            "",
            "## Level-1 trigger frequency",
            "",
            "| Actions before fork | Tufa runs | Triggers/run | L1 completed | "
            "L1 failed | Failed share |",
            "|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for offset, row in sorted(triggers.items()):
        lines.append(
            f"| {offset} | {row['runs']} | "
            f"{row['trigger_rate_per_run']:.3f} | "
            f"{row['level1_completed']} | {row['level1_failed']} | "
            f"{row['failed_share']:.3f} |"
        )
    lines.extend(
        [
            "",
            "## Contradiction retry opportunity",
            "",
            f"- Audited pass-0 runs: `{retry['level1_started']}`",
            f"- Action at offset {retry['offset']} was no-op/HUD-only: "
            f"`{retry['retryable_actions']}` "
            f"({retry['retry_rate']:.3f})",
            f"- Retryable failed level 1: `{retry['retryable_failed_level1']}`",
            f"- Retryable completed level 1: "
            f"`{retry['retryable_completed_level1']}`",
            "",
            "A retry is armed at most once and remains inside the existing "
            "two-probe-per-level cap.",
            "",
            "## Native-engine early checkpoint",
            "",
            f"- Skyfall games at offset {skyfall['offset']}: "
            f"`{skyfall['games']}`",
            f"- Rank-1 canonical hits: `{skyfall['rank1_canonical_hits']}` / "
            f"`{skyfall['rank1_probes']}` "
            f"({skyfall['rank1_canonical_rate']:.3f})",
            "",
            "## Pass-0 completion association",
            "",
            "This joins canonical-route rank-1 hits to the separate Tufa "
            "pass-0 outcome. It is an ecological association, not a fork "
            "intervention.",
            "",
            f"- Matched games: `{association['games']}`",
            f"- Rank-1 hit games completing level 1: "
            f"`{association['hit_level1_completed']}` / "
            f"`{association['selected_rank1_hit_games']}` "
            f"({association['hit_completion_rate']:.3f})",
            f"- Rank-1 miss games completing level 1: "
            f"`{association['miss_level1_completed']}` / "
            f"`{association['selected_rank1_miss_games']}` "
            f"({association['miss_completion_rate']:.3f})",
            f"- Completion risk difference: "
            f"`{association['completion_risk_difference']:+.3f}`; "
            f"bootstrap interval "
            f"`[{association['completion_risk_difference_bootstrap_95'][0]:+.3f}, "
            f"{association['completion_risk_difference_bootstrap_95'][1]:+.3f}]`",
            f"- Fisher exact two-sided p: "
            f"`{association['completion_fisher_exact_two_sided_p']:.4f}`",
            f"- Pass-0 score delta for route hit: "
            f"`{association['pass0_final_score_delta']:+.3f}`; "
            f"bootstrap interval "
            f"`[{association['pass0_final_score_delta_bootstrap_95'][0]:+.3f}, "
            f"{association['pass0_final_score_delta_bootstrap_95'][1]:+.3f}]`",
            "",
            "## Decision",
            "",
            "Use offset 8 as the single initial level-1 fork. On level-1-only "
            "checkpoints it has the strongest observed route-ranking signal, "
            "a positive game-cluster bootstrap lower bound, and no per-game "
            "rank-1 regression across the audited games. However, the gain "
            "comes from only 15 level-1 checkpoints: five selected-only and "
            "zero current-only pairs give an exact McNemar p of 0.0625. The "
            "separate pass-0 completion association is not positive, so the "
            "route-ranking signal does not establish extra level completion. "
            "Keep the branch as a dev hypothesis, not a promoted mechanism. "
            "It adds at most two early calls per game, one initial fork and "
            "one contradiction retry.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ranking", type=Path, default=RANKING_AUDIT)
    parser.add_argument("--skyfall", type=Path, default=SKYFALL_AUDIT)
    parser.add_argument("--benchmark", type=Path, default=TUFA_BENCHMARK)
    parser.add_argument("--events-dir", type=Path, default=TUFA_EVENTS)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    args = parser.parse_args()
    report = build_report(
        args.ranking,
        args.skyfall,
        args.benchmark,
        args.events_dir,
    )
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.output_markdown.parent.mkdir(parents=True, exist_ok=True)
    args.output_markdown.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
