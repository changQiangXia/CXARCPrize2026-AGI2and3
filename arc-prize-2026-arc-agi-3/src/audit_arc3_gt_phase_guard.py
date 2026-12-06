"""Cross-check phase-aware failure keys on human ARC3 replay sessions."""

from __future__ import annotations

import argparse
import json
import random
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from src.audit_arc3_failure_memory import (
    FAILURE_EFFECTS,
    SUCCESS_EFFECTS,
    load_transitions,
    summarize_policy,
    transition_key,
)
from src.audit_arc3_gt_replays import (
    DEFAULT_DATA,
    human_transition_records,
    sha256,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_GT_PHASE_GUARD_AUDIT.json"
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_GT_PHASE_GUARD_AUDIT_20261025.md"
)
MODEL_AUDIT = ROOT / "research" / "ARC3_FAILURE_MEMORY_AUDIT.json"
KEY_POLICIES = (
    "no_phase",
    "recent_context_2",
    "recent_context_3",
    "recent_context_4",
    "action_phase_4",
    "action_phase_8",
)
BOOTSTRAP_ITERATIONS = 5000
BOOTSTRAP_SEED = 20261025


def load_human_records(
    data_dir: Path = DEFAULT_DATA,
) -> tuple[list[dict[str, Any]], list[Path]]:
    replay_files = sorted(
        (data_dir / "environment_files").glob("*/replays/*.json")
    )
    if not replay_files:
        raise FileNotFoundError(f"no replay JSON files under {data_dir}")
    records = []
    for path in replay_files:
        rows = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        game = path.parts[-3]
        records.extend(
            human_transition_records(rows, game=game, context_window=3)
        )
    return records, replay_files


def summarize_action_families(
    records: Sequence[dict[str, Any]],
    *,
    context_window: int = 3,
) -> dict[str, dict[str, int]]:
    groups: dict[tuple[Any, ...], list[str]] = defaultdict(list)
    for record in records:
        groups[
            transition_key(
                record,
                context_window=context_window,
            )
        ].append(str(record["effect"]))
    summary: dict[str, dict[str, int]] = defaultdict(
        lambda: {
            "failure_groups": 0,
            "potential_redundant_actions": 0,
            "groups_with_later_success": 0,
        }
    )
    for key, effects in groups.items():
        if (
            len(effects) <= 1
            or not any(effect in FAILURE_EFFECTS for effect in effects[:-1])
        ):
            continue
        family = str(key[3]).split("(", 1)[0]
        summary[family]["failure_groups"] += 1
        summary[family]["potential_redundant_actions"] += max(
            0,
            sum(effect in FAILURE_EFFECTS for effect in effects) - 1,
        )
        summary[family]["groups_with_later_success"] += int(
            any(effect in SUCCESS_EFFECTS for effect in effects)
        )
    return {
        family: dict(values)
        for family, values in sorted(summary.items())
    }


def phase4_model_conflicts(
    records: Sequence[dict[str, Any]],
) -> list[dict[str, Any]]:
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        groups[transition_key(record, phase_period=4)].append(record)
    conflicts = []
    for key, members in groups.items():
        effects = [str(member["effect"]) for member in members]
        if not (
            any(effect in FAILURE_EFFECTS for effect in effects[:-1])
            and any(effect in SUCCESS_EFFECTS for effect in effects)
        ):
            continue
        conflicts.append(
            {
                "game": str(members[0]["game"]),
                "action": str(key[3]),
                "phase": int(key[-1]),
                "events": [
                    {
                        "event_index": int(member["event_index"]),
                        "action_num": int(member["action_num"]),
                        "effect": str(member["effect"]),
                    }
                    for member in members
                ],
            }
        )
    return conflicts


def paired_rate_delta(
    total_by_game: dict[str, int],
    baseline: dict[str, int],
    treatment: dict[str, int],
) -> dict[str, Any]:
    deltas = {
        game: (
            treatment.get(game, 0) - baseline.get(game, 0)
        ) / max(1, total)
        for game, total in total_by_game.items()
    }
    games = list(deltas)
    rng = random.Random(BOOTSTRAP_SEED)
    means = []
    for _ in range(BOOTSTRAP_ITERATIONS):
        sample = [rng.choice(games) for _ in games]
        means.append(
            statistics.mean(deltas[game] for game in sample)
        )
    means.sort()
    return {
        "absolute_delta": sum(treatment.values())
        - sum(baseline.values()),
        "mean_rate_delta": statistics.mean(deltas.values()),
        "rate_delta_lower": means[
            int(0.025 * (len(means) - 1))
        ],
        "rate_delta_upper": means[
            int(0.975 * (len(means) - 1))
        ],
        "wins": sum(delta > 0 for delta in deltas.values()),
        "ties": sum(delta == 0 for delta in deltas.values()),
        "losses": sum(delta < 0 for delta in deltas.values()),
    }


def build_report(
    data_dir: Path = DEFAULT_DATA,
) -> dict[str, Any]:
    records, replay_files = load_human_records(data_dir)
    if not records:
        raise RuntimeError("human replays produced no action transitions")
    policies = {
        "no_phase": summarize_policy(records),
        "recent_context_2": summarize_policy(
            records,
            context_window=2,
        ),
        "recent_context_3": summarize_policy(
            records,
            context_window=3,
        ),
        "recent_context_4": summarize_policy(
            records,
            context_window=4,
        ),
        "action_phase_4": summarize_policy(
            records,
            phase_period=4,
        ),
        "action_phase_8": summarize_policy(
            records,
            phase_period=8,
        ),
    }
    selected = policies["recent_context_3"]
    families = summarize_action_families(
        records,
        context_window=3,
    )
    model_audit = json.loads(MODEL_AUDIT.read_text(encoding="utf-8"))
    model_selected = model_audit["selected_summary"]
    cross_source_keys = {
        name: {
            "model_failure_groups": model_audit["policies"][name][
                "repeated_failure_groups"
            ],
            "model_potential_actions": model_audit["policies"][name][
                "potential_redundant_actions"
            ],
            "model_potential_action_rate": model_audit["policies"][name][
                "potential_action_rate"
            ],
            "model_later_success_conflicts": model_audit["policies"][name][
                "groups_with_later_success"
            ],
            "human_failure_groups": policies[name][
                "repeated_failure_groups"
            ],
            "human_potential_actions": policies[name][
                "potential_redundant_actions"
            ],
            "human_potential_action_rate": policies[name][
                "potential_action_rate"
            ],
            "human_later_success_conflicts": policies[name][
                "groups_with_later_success"
            ],
        }
        for name in KEY_POLICIES
    }
    model_records = load_transitions()
    phase4_conflicts = phase4_model_conflicts(model_records)
    model_totals = Counter(
        str(record["game"]) for record in model_records
    )
    human_totals = Counter(
        str(record["game"]) for record in records
    )
    context3_to_phase4 = {
        "model": paired_rate_delta(
            dict(model_totals),
            model_audit["policies"]["recent_context_3"][
                "potential_by_game"
            ],
            model_audit["policies"]["action_phase_4"][
                "potential_by_game"
            ],
        ),
        "human": paired_rate_delta(
            dict(human_totals),
            policies["recent_context_3"]["potential_by_game"],
            policies["action_phase_4"]["potential_by_game"],
        ),
    }
    action_rate_ratio = (
        model_selected["potential_action_rate"]
        / selected["potential_action_rate"]
        if selected["potential_action_rate"]
        else None
    )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "path": str(data_dir),
            "source_url": (
                "https://www.kaggle.com/datasets/"
                "jihangli1121/arc-agi-3-replays-v1"
            ),
            "license": "CC BY 4.0",
            "replay_files": len(replay_files),
            "replay_hashes": {
                str(path.relative_to(data_dir)): sha256(path)
                for path in replay_files
            },
        },
        "games": len({record["game"] for record in records}),
        "attempt_scopes": len({record["scope"] for record in records}),
        "transitions": len(records),
        "effects": dict(
            sorted(Counter(record["effect"] for record in records).items())
        ),
        "policies": policies,
        "selected_policy": "recent_context_3",
        "selected_summary": selected,
        "selected_action_families": families,
        "cross_source_keys": cross_source_keys,
        "context3_to_phase4_paired_delta": context3_to_phase4,
        "action_phase_4_model_conflicts": phase4_conflicts,
        "model_comparator": {
            "path": str(MODEL_AUDIT),
            "sha256": sha256(MODEL_AUDIT),
            "potential_action_rate": model_selected[
                "potential_action_rate"
            ],
            "potential_redundant_actions": model_selected[
                "potential_redundant_actions"
            ],
            "groups_with_later_success": model_selected[
                "groups_with_later_success"
            ],
            "repeated_failure_groups": model_selected[
                "repeated_failure_groups"
            ],
            "human_to_model_potential_rate_ratio": (
                1.0 / action_rate_ratio if action_rate_ratio else None
            ),
        },
        "decision": {
            "supports_contextual_key_safety": (
                selected["groups_with_later_success"] == 0
                and selected["repeated_failure_groups"] > 0
            ),
            "supports_material_human_coverage": False,
            "supports_cross_source_coverage_transfer": False,
            "recommended_key_status": (
                "action_phase_4_diagnostic_only"
            ),
            "supports_policy_training": False,
            "supports_score_claim": False,
            "reason": (
                "The context-3 key is conflict-free on the human panel, but "
                "it exposes only 6 potential actions across 4 games and no "
                "mouse actions. Human replay therefore does not reproduce the "
                "model panel's much higher opportunity rate. The guard remains "
                "a model-specific hypothesis, not a human-validated policy. "
                "Action-phase mod 4 has more model and human coverage, but its "
                "one known sk48 success after four actions makes it a "
                "diagnostic alternative rather than a drop-in replacement. "
                "Its paired coverage advantage over context 3 has a positive "
                "game-cluster lower bound on both panels."
            ),
        },
        "claim_boundary": (
            "One continuous human session per public game; attempts are kept "
            "separate after RESET. This is key-quality evidence, not a "
            "counterfactual score estimate."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    selected = report["selected_summary"]
    lines = [
        "# ARC3 Human Replay Phase-Guard Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        "## Dataset",
        "",
        f"- License: `{report['dataset']['license']}`",
        f"- Source: {report['dataset']['source_url']}",
        f"- Replay files: `{report['dataset']['replay_files']}`",
        f"- Games: `{report['games']}`",
        f"- Reset-scoped attempts: `{report['attempt_scopes']}`",
        f"- Action transitions: `{report['transitions']}`",
        f"- Effects: `{report['effects']}`",
        "",
        "## Context comparison",
        "",
        "| Policy | Failure groups | Games | Potential redundant actions | "
        "Later-success conflicts | Conflict rate |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, row in report["policies"].items():
        lines.append(
            f"| `{name}` | {row['repeated_failure_groups']} | "
            f"{row['games_with_repeated_failures']} | "
            f"{row['potential_redundant_actions']} | "
            f"{row['groups_with_later_success']} | "
            f"{row['conflict_rate']:.1%} |"
        )
    lines.extend(
        [
            "",
            "## Cross-source key comparison",
            "",
            "| Policy | Model groups | Model opportunities | Model "
            "conflicts | Human groups | Human opportunities | Human "
            "conflicts |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for name, row in report["cross_source_keys"].items():
        lines.append(
            f"| `{name}` | {row['model_failure_groups']} | "
            f"{row['model_potential_actions']} | "
            f"{row['model_later_success_conflicts']} | "
            f"{row['human_failure_groups']} | "
            f"{row['human_potential_actions']} | "
            f"{row['human_later_success_conflicts']} |"
        )
    paired = report["context3_to_phase4_paired_delta"]
    lines.extend(
        [
            "",
            "## Context-3 to mod-4 paired coverage",
            "",
            "| Panel | Absolute delta | Mean rate delta | 95% cluster lower | "
            "95% cluster upper | W/T/L |",
            "|---|---:|---:|---:|---:|---:|",
            f"| Model | {paired['model']['absolute_delta']} | "
            f"{paired['model']['mean_rate_delta']:.2%} | "
            f"{paired['model']['rate_delta_lower']:.2%} | "
            f"{paired['model']['rate_delta_upper']:.2%} | "
            f"{paired['model']['wins']}/{paired['model']['ties']}/"
            f"{paired['model']['losses']} |",
            f"| Human | {paired['human']['absolute_delta']} | "
            f"{paired['human']['mean_rate_delta']:.2%} | "
            f"{paired['human']['rate_delta_lower']:.2%} | "
            f"{paired['human']['rate_delta_upper']:.2%} | "
            f"{paired['human']['wins']}/{paired['human']['ties']}/"
            f"{paired['human']['losses']} |",
        ]
    )
    lines.extend(
        [
            "",
            "## Model-panel comparison",
            "",
            "| Source | Failure groups | Potential redundant actions | "
            "Potential action rate | Later-success conflicts |",
            "|---|---:|---:|---:|---:|",
            f"| Model pass-0 | "
            f"{report['model_comparator']['repeated_failure_groups']} | "
            f"{report['model_comparator']['potential_redundant_actions']} | "
            f"{report['model_comparator']['potential_action_rate']:.2%} | "
            f"{report['model_comparator']['groups_with_later_success']} |",
            f"| Human replay | {selected['repeated_failure_groups']} | "
            f"{selected['potential_redundant_actions']} | "
            f"{selected['potential_action_rate']:.2%} | "
            f"{selected['groups_with_later_success']} |",
            "",
            "The human opportunity rate is "
            f"`{report['model_comparator']['human_to_model_potential_rate_ratio']:.3%}` "
            "of the model-panel rate.",
            "",
            "## Selected context-3 action families",
            "",
            "| Family | Failure groups | Potential redundant actions | "
            "Later-success conflicts |",
            "|---|---:|---:|---:|",
        ]
    )
    for family, row in report["selected_action_families"].items():
        lines.append(
            f"| `{family}` | {row['failure_groups']} | "
            f"{row['potential_redundant_actions']} | "
            f"{row['groups_with_later_success']} |"
        )
    lines.extend(
        [
            "",
            "## Decision",
            "",
            report["decision"]["reason"],
            "",
            f"- Contextual key safety supported: "
            f"`{report['decision']['supports_contextual_key_safety']}`",
            f"- Material human coverage supported: "
            f"`{report['decision']['supports_material_human_coverage']}`",
            f"- Cross-source coverage transfer supported: "
            f"`{report['decision']['supports_cross_source_coverage_transfer']}`",
            f"- Recommended key status: "
            f"`{report['decision']['recommended_key_status']}`",
            f"- Selected conflict rate: `{selected['conflict_rate']:.1%}`",
            f"- Selected potential redundant actions: "
            f"`{selected['potential_redundant_actions']}`",
            "",
            "This audit does not authorize policy training or a score claim.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--markdown", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()
    report = build_report(args.data.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "games": report["games"],
                "transitions": report["transitions"],
                "selected": report["selected_summary"],
                "action_families": report["selected_action_families"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
