"""Repeated-pass experiment management and paired ARC-AGI-3 evaluation."""

from __future__ import annotations

import json
import statistics
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np

from src.arc3_local_eval import evaluate_run

from .panels import Panel, PanelRegistry


class ExperimentError(ValueError):
    """An experiment plan or run result is inconsistent."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class RunRecord:
    game_id: str
    pass_id: str
    score: float
    levels_completed: int
    number_of_levels: int
    actions: int
    completion_tokens: int
    wallclock_seconds: float
    state: str = "unknown"
    valid: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _short_game_id(value: Any) -> str:
    return str(value).split("-", 1)[0]


def clean_terminal_state(value: Any) -> bool:
    state = str(value or "").strip().lower()
    return not any(
        marker in state
        for marker in ("crash", "error", "failed", "exception")
    )


def records_from_public_audit(path: Path) -> list[RunRecord]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    records = []
    for index, item in enumerate(payload.get("records", [])):
        records.append(
            RunRecord(
                game_id=_short_game_id(item["game_id"]),
                pass_id=f"public-p{int(item.get('pass_id', index))}",
                score=float(item.get("score") or 0.0),
                levels_completed=int(item.get("levels_completed") or 0),
                number_of_levels=int(item.get("number_of_levels") or 0),
                actions=int(item.get("actions") or 0),
                completion_tokens=int(item.get("generated_tokens") or 0),
                wallclock_seconds=float(item.get("elapsed_seconds") or 0.0),
                state=str(item.get("state") or "unknown"),
                valid=clean_terminal_state(item.get("state")),
                metadata={
                    "human_actions": item.get("human_actions"),
                    "agent_actions": item.get("agent_actions"),
                },
            )
        )
    return records


def records_from_scorecard(path: Path) -> list[RunRecord]:
    """Read the JSON representation of an ARC Toolkit EnvironmentScorecard."""

    payload = json.loads(path.read_text(encoding="utf-8"))
    environments = payload.get("environments")
    if not isinstance(environments, list):
        raise ExperimentError(f"{path} is not a scorecard JSON file")
    records = []
    for env in environments:
        runs = env.get("runs") or []
        if not runs:
            continue
        run = runs[-1]
        full_game_id = str(env["id"])
        pass_id = str(run.get("guid") or f"{full_game_id}-pass")[:12]
        records.append(
            RunRecord(
                game_id=_short_game_id(full_game_id),
                pass_id=pass_id,
                score=float(run.get("score") or env.get("score") or 0.0),
                levels_completed=int(
                    run.get("levels_completed")
                    if run.get("levels_completed") is not None
                    else env.get("levels_completed")
                    or 0
                ),
                number_of_levels=int(
                    env.get("level_count")
                    or run.get("number_of_levels")
                    or len(run.get("level_actions") or [])
                ),
                actions=int(
                    run.get("actions")
                    if run.get("actions") is not None
                    else env.get("actions")
                    or 0
                ),
                completion_tokens=0,
                wallclock_seconds=0.0,
                state=str(run.get("state") or "unknown"),
                valid=clean_terminal_state(run.get("state")),
                metadata={
                    "level_actions": run.get("level_actions"),
                    "level_baseline_actions": run.get("level_baseline_actions"),
                    "level_scores": run.get("level_scores"),
                    "resets": run.get("resets"),
                    "full_game_id": full_game_id,
                },
            )
        )
    return records


def records_from_evaluation_report(
    path: Path,
    *,
    pass_prefix: str = "report",
) -> list[RunRecord]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return _records_from_report(payload, pass_prefix=pass_prefix)


def _records_from_report(
    payload: dict[str, Any],
    *,
    pass_prefix: str,
) -> list[RunRecord]:
    if "games" not in payload:
        raise ExperimentError("payload is not an arc3_local_eval report")
    records = []
    for item in payload["games"]:
        request = item.get("request") or {}
        records.append(
            RunRecord(
                game_id=_short_game_id(item["game_id"]),
                pass_id=pass_prefix,
                score=float(item.get("rhae") or 0.0),
                levels_completed=int(item.get("levels_completed") or 0),
                number_of_levels=int(item.get("number_of_levels") or 0),
                actions=int(item.get("actions") or 0),
                completion_tokens=int(
                    request.get("completion_tokens")
                    or item.get("action_attributed_tokens")
                    or 0
                ),
                wallclock_seconds=float(
                    item.get("final_wallclock_seconds") or 0.0
                ),
                state=str(item.get("state") or "unknown"),
                valid=(
                    not bool(item.get("timed_out", False))
                    and clean_terminal_state(item.get("state"))
                ),
                metadata={
                    "first_action_seconds": item.get("first_action_seconds"),
                    "context_trim_observed": item.get("context_trim_observed"),
                },
            )
        )
    return records


def records_from_run_dir(run_dir: Path, *, pass_prefix: str = "run") -> list[RunRecord]:
    report = evaluate_run(run_dir)
    return _records_from_report(report, pass_prefix=pass_prefix)


def records_from_run_dirs(
    run_dirs: Iterable[Path],
) -> list[RunRecord]:
    records: list[RunRecord] = []
    for index, run_dir in enumerate(run_dirs):
        records.extend(
            records_from_run_dir(run_dir, pass_prefix=f"run-{index}")
        )
    return records


def _panel_records(records: Iterable[RunRecord], panel: Panel) -> list[RunRecord]:
    return [
        record
        for record in records
        if record.valid and panel.includes(record.game_id)
    ]


@dataclass(frozen=True)
class GameAggregate:
    game_id: str
    passes: int
    mean_score: float
    std_score: float
    mean_levels: float
    mean_actions: float
    mean_tokens: float
    positive_rate: float
    number_of_levels: int


def aggregate_by_game(records: Iterable[RunRecord]) -> dict[str, GameAggregate]:
    grouped: dict[str, list[RunRecord]] = defaultdict(list)
    for record in records:
        if record.valid:
            grouped[record.game_id].append(record)
    aggregates = {}
    for game_id, game_records in sorted(grouped.items()):
        scores = [record.score for record in game_records]
        aggregates[game_id] = GameAggregate(
            game_id=game_id,
            passes=len(game_records),
            mean_score=statistics.mean(scores),
            std_score=statistics.pstdev(scores) if len(scores) > 1 else 0.0,
            mean_levels=statistics.mean(
                record.levels_completed for record in game_records
            ),
            mean_actions=statistics.mean(
                record.actions for record in game_records
            ),
            mean_tokens=statistics.mean(
                record.completion_tokens for record in game_records
            ),
            positive_rate=sum(score > 0 for score in scores) / len(scores),
            number_of_levels=max(
                record.number_of_levels for record in game_records
            ),
        )
    return aggregates


def summarize(
    records: Iterable[RunRecord],
    panel: Panel,
) -> dict[str, Any]:
    selected = _panel_records(records, panel)
    if not selected:
        raise ExperimentError(f"panel {panel.name!r} has no valid records")
    aggregates = aggregate_by_game(selected)
    missing = sorted(set(panel.games) - set(aggregates))
    scores = [item.mean_score for item in aggregates.values()]
    levels = [item.mean_levels for item in aggregates.values()]
    actions = [item.mean_actions for item in aggregates.values()]
    tokens = [item.mean_tokens for item in aggregates.values()]
    return {
        "panel": panel.name,
        "games": len(aggregates),
        "expected_games": len(panel.games),
        "missing_games": missing,
        "min_passes_per_game": min(
            (item.passes for item in aggregates.values()), default=0
        ),
        "max_passes_per_game": max(
            (item.passes for item in aggregates.values()), default=0
        ),
        "mean_rhae": statistics.mean(scores),
        "median_rhae": statistics.median(scores),
        "std_rhae": statistics.pstdev(scores) if len(scores) > 1 else 0.0,
        "positive_games": sum(score > 0 for score in scores),
        "complete_game_mean": statistics.mean(levels),
        "levels_mean": statistics.mean(levels),
        "actions_mean": statistics.mean(actions),
        "tokens_mean": statistics.mean(tokens),
        "tokens_available": any(
            record.completion_tokens > 0 for record in selected
        ),
        "tokens_per_action": (
            sum(tokens) / max(1e-9, sum(actions))
        ),
        "wins": sum(
            item.mean_levels >= item.number_of_levels > 0
            for item in aggregates.values()
        ),
        "aggregates": {
            game_id: asdict(item)
            for game_id, item in aggregates.items()
        },
    }


def paired_comparison(
    control: Iterable[RunRecord],
    treatment: Iterable[RunRecord],
    panel: Panel,
    *,
    mde: float = 1.0,
    minimum_passes: int = 1,
    bootstrap_iterations: int = 5000,
    seed: int = 0,
) -> dict[str, Any]:
    control_records = _panel_records(control, panel)
    treatment_records = _panel_records(treatment, panel)
    control_tokens_available = any(
        record.completion_tokens > 0 for record in control_records
    )
    treatment_tokens_available = any(
        record.completion_tokens > 0 for record in treatment_records
    )
    control_games = aggregate_by_game(control_records)
    treatment_games = aggregate_by_game(treatment_records)
    games = sorted(set(control_games) & set(treatment_games))
    missing_control = sorted(set(panel.games) - set(control_games))
    missing_treatment = sorted(set(panel.games) - set(treatment_games))
    if not games:
        raise ExperimentError("paired comparison has no overlapping games")

    deltas = np.asarray(
        [
            treatment_games[game].mean_score - control_games[game].mean_score
            for game in games
        ],
        dtype=float,
    )
    level_deltas = np.asarray(
        [
            treatment_games[game].mean_levels - control_games[game].mean_levels
            for game in games
        ],
        dtype=float,
    )
    control_actions = np.asarray(
        [control_games[game].mean_actions for game in games],
        dtype=float,
    )
    treatment_actions = np.asarray(
        [treatment_games[game].mean_actions for game in games],
        dtype=float,
    )
    control_tokens = np.asarray(
        [control_games[game].mean_tokens for game in games],
        dtype=float,
    )
    treatment_tokens = np.asarray(
        [treatment_games[game].mean_tokens for game in games],
        dtype=float,
    )
    rng = np.random.default_rng(seed)
    indexes = rng.integers(
        0,
        len(games),
        size=(max(100, int(bootstrap_iterations)), len(games)),
    )
    bootstrap = deltas[indexes].mean(axis=1)
    delta = float(deltas.mean())
    ci_low, ci_high = np.quantile(bootstrap, [0.025, 0.975]).tolist()
    min_passes = min(
        min(control_games[game].passes for game in games),
        min(treatment_games[game].passes for game in games),
    )
    if min_passes < minimum_passes:
        verdict = "insufficient_passes"
    elif delta >= mde and ci_low > 0 and float(level_deltas.mean()) >= 0:
        verdict = "pass"
    elif delta <= -0.5 or float(level_deltas.mean()) < 0:
        verdict = "kill"
    else:
        verdict = "inconclusive"
    return {
        "created_utc": _utc_now(),
        "panel": panel.name,
        "games": len(games),
        "missing_control": missing_control,
        "missing_treatment": missing_treatment,
        "minimum_passes": minimum_passes,
        "required_passes": minimum_passes,
        "mde": mde,
        "control_mean_rhae": float(
            np.mean([control_games[game].mean_score for game in games])
        ),
        "treatment_mean_rhae": float(
            np.mean([treatment_games[game].mean_score for game in games])
        ),
        "delta_rhae": delta,
        "delta_ci95": [float(ci_low), float(ci_high)],
        "probability_delta_positive": float((bootstrap > 0).mean()),
        "delta_levels": float(level_deltas.mean()),
        "control_mean_actions": float(control_actions.mean()),
        "treatment_mean_actions": float(treatment_actions.mean()),
        "delta_actions": float(
            (treatment_actions - control_actions).mean()
        ),
        "control_mean_tokens": float(control_tokens.mean()),
        "treatment_mean_tokens": float(treatment_tokens.mean()),
        "control_tokens_available": control_tokens_available,
        "treatment_tokens_available": treatment_tokens_available,
        "delta_tokens": float(
            (treatment_tokens - control_tokens).mean()
        ),
        "control_tokens_per_action": float(
            control_tokens.sum() / max(1e-9, control_actions.sum())
        ),
        "treatment_tokens_per_action": float(
            treatment_tokens.sum() / max(1e-9, treatment_actions.sum())
        ),
        "games_won": int((deltas > 0).sum()),
        "games_lost": int((deltas < 0).sum()),
        "games_tied": int((deltas == 0).sum()),
        "verdict": verdict,
        "per_games": {
            game: {
                "control_score": control_games[game].mean_score,
                "treatment_score": treatment_games[game].mean_score,
                "delta_score": float(deltas[index]),
                "control_levels": control_games[game].mean_levels,
                "treatment_levels": treatment_games[game].mean_levels,
                "delta_levels": float(level_deltas[index]),
                "control_actions": control_games[game].mean_actions,
                "treatment_actions": treatment_games[game].mean_actions,
                "control_tokens": control_games[game].mean_tokens,
                "treatment_tokens": treatment_games[game].mean_tokens,
                "control_passes": control_games[game].passes,
                "treatment_passes": treatment_games[game].passes,
            }
            for index, game in enumerate(games)
        },
        "launch_gate": {
            "panel_complete": not missing_control and not missing_treatment,
            "minimum_passes_met": min_passes >= minimum_passes,
            "positive_ci": ci_low > 0,
            "levels_not_regressed": float(level_deltas.mean()) >= 0,
        },
    }


def _atomic_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


class RunMatrix:
    """Track repeated runs for one or more variants without launching them."""

    def __init__(
        self,
        plan_id: str,
        panel: str,
        target_passes: int,
        *,
        created_utc: str | None = None,
        variants: dict[str, dict[str, str]] | None = None,
        seeds: Iterable[int] | None = None,
    ) -> None:
        if target_passes < 1:
            raise ExperimentError("target_passes must be positive")
        self.plan_id = plan_id
        self.panel = panel
        self.target_passes = int(target_passes)
        self.created_utc = created_utc or _utc_now()
        seed_values = (
            [int(value) for value in seeds]
            if seeds is not None
            else list(range(self.target_passes))
        )
        if len(seed_values) != self.target_passes:
            raise ExperimentError(
                "seed count must equal target_passes"
            )
        self.seeds = seed_values
        self.variants: dict[str, dict[str, str]] = {
            name: dict(runs) for name, runs in (variants or {}).items()
        }

    def record(
        self,
        variant: str,
        pass_id: str,
        run_dir: Path,
    ) -> None:
        if not variant.strip() or not pass_id.strip():
            raise ExperimentError("variant and pass_id must not be empty")
        target = Path(run_dir).expanduser().resolve()
        if not target.is_dir():
            raise ExperimentError(f"run directory does not exist: {target}")
        runs = self.variants.setdefault(variant, {})
        if pass_id in runs and Path(runs[pass_id]) != target:
            raise ExperimentError(
                f"{variant}/{pass_id} already points to {runs[pass_id]}"
            )
        runs[pass_id] = str(target)

    def status(self) -> dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "panel": self.panel,
            "target_passes": self.target_passes,
            "seeds": list(self.seeds),
            "variants": {
                variant: {
                    "recorded": len(runs),
                    "remaining": max(0, self.target_passes - len(runs)),
                    "complete": len(runs) >= self.target_passes,
                    "passes": sorted(runs),
                }
                for variant, runs in sorted(self.variants.items())
            },
        }

    def records(self, variant: str) -> list[RunRecord]:
        runs = self.variants.get(variant)
        if not runs:
            raise ExperimentError(f"variant {variant!r} has no runs")
        records: list[RunRecord] = []
        for pass_id, path in sorted(runs.items()):
            records.extend(
                records_from_run_dir(
                    Path(path),
                    pass_prefix=pass_id,
                )
            )
        return records

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "plan_id": self.plan_id,
            "created_utc": self.created_utc,
            "panel": self.panel,
            "target_passes": self.target_passes,
            "seeds": list(self.seeds),
            "variants": self.variants,
        }

    @classmethod
    def load(cls, path: Path) -> "RunMatrix":
        payload = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            str(payload["plan_id"]),
            str(payload["panel"]),
            int(payload["target_passes"]),
            created_utc=payload.get("created_utc"),
            variants=payload.get("variants") or {},
            seeds=payload.get("seeds"),
        )

    def save(self, path: Path) -> None:
        _atomic_json(path, self.to_dict())


def compare_plan(
    plan: RunMatrix,
    registry: PanelRegistry,
    *,
    control: str,
    treatment: str,
    mde: float = 1.0,
    minimum_passes: int | None = None,
    bootstrap_iterations: int = 5000,
    seed: int = 0,
) -> dict[str, Any]:
    status = plan.status()
    for variant in (control, treatment):
        detail = status["variants"].get(variant)
        if detail is None:
            raise ExperimentError(f"plan does not define variant {variant!r}")
        if not detail["complete"]:
            raise ExperimentError(
                f"{variant} has {detail['recorded']}/{plan.target_passes} passes"
            )
    panel = registry.get(plan.panel)
    required = plan.target_passes if minimum_passes is None else minimum_passes
    return paired_comparison(
        plan.records(control),
        plan.records(treatment),
        panel,
        mde=mde,
        minimum_passes=required,
        bootstrap_iterations=bootstrap_iterations,
        seed=seed,
    )


def comparison_markdown(report: dict[str, Any]) -> str:
    lines = [
        f"# ARC-AGI-3 paired comparison: {report['panel']}",
        "",
        f"- Games compared: `{report['games']}`",
        f"- Control mean RHAE: `{report['control_mean_rhae']:.3f}`",
        f"- Treatment mean RHAE: `{report['treatment_mean_rhae']:.3f}`",
        f"- Delta: `{report['delta_rhae']:+.3f}`",
        "- Game-cluster bootstrap 95% CI: "
        f"`[{report['delta_ci95'][0]:+.3f}, {report['delta_ci95'][1]:+.3f}]`",
        f"- Delta levels: `{report['delta_levels']:+.3f}`",
        f"- Mean actions: `{report['control_mean_actions']:.1f} -> "
        f"{report['treatment_mean_actions']:.1f}`",
        (
            f"- Mean completion tokens: `{report['control_mean_tokens']:.0f} -> "
            f"{report['treatment_mean_tokens']:.0f}`"
            if report["control_tokens_available"]
            or report["treatment_tokens_available"]
            else "- Completion tokens: unavailable in one or both inputs"
        ),
        (
            f"- Tokens/action: `{report['control_tokens_per_action']:.1f} -> "
            f"{report['treatment_tokens_per_action']:.1f}`"
            if report["control_tokens_available"]
            and report["treatment_tokens_available"]
            else "- Tokens/action: not comparable"
        ),
        f"- Win/loss/tie: `{report['games_won']}/{report['games_lost']}/{report['games_tied']}`",
        f"- Minimum passes: `{report['minimum_passes']}`",
        f"- Verdict: **{report['verdict']}**",
        "",
        "## Game deltas",
        "",
        "| Game | Control | Treatment | Delta | Levels delta |",
        "|---|---:|---:|---:|---:|",
    ]
    for game, item in report["per_games"].items():
        lines.append(
            f"| `{game}` | {item['control_score']:.2f} | "
            f"{item['treatment_score']:.2f} | {item['delta_score']:+.2f} | "
            f"{item['delta_levels']:+.2f} |"
        )
    lines.extend(
        [
            "",
            "## Launch gate",
            "",
            *[
                f"- `{name}`: `{value}`"
                for name, value in report["launch_gate"].items()
            ],
            "",
        ]
    )
    return "\n".join(lines)


def write_comparison(
    report: dict[str, Any],
    output_json: Path,
    *,
    output_markdown: Path | None = None,
) -> None:
    _atomic_json(output_json, report)
    if output_markdown is not None:
        output_markdown.parent.mkdir(parents=True, exist_ok=True)
        output_markdown.write_text(
            comparison_markdown(report),
            encoding="utf-8",
        )
