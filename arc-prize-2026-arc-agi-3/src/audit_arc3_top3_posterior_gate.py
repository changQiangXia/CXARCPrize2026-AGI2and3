"""Audit a Dirichlet-smoothed posterior gate for the ARC3 top3 prior."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from src.audit_arc3_failure_memory import load_transitions
from src.build_arc3_top3_action_prior_candidate import patched_memory_source


ROOT = Path(__file__).resolve().parents[1]
DATASETS = {
    "public_tufa": ROOT / "external" / "tufa_duck_example_run" / "events",
    "memory_off_v1": (
        ROOT
        / "remote_outputs"
        / "memory_attribution_off_v1_stage0"
        / "artifacts"
    ),
    "memory_on_v6": (
        ROOT
        / "remote_outputs"
        / "memory_attribution_on_v6_stage0"
        / "artifacts"
    ),
}
THRESHOLDS = (0.5, 0.6, 0.7, 0.75, 0.8, 0.85)
ALIASES = {
    "ACTION1": "UP",
    "ACTION2": "DOWN",
    "ACTION3": "LEFT",
    "ACTION4": "RIGHT",
    "ACTION5": "INTERACT",
    "SPACE": "INTERACT",
    "ACTION7": "UNDO",
}
CONTROL_UNIVERSE = ("UP", "DOWN", "LEFT", "RIGHT", "INTERACT")
SUCCESS_EFFECTS = {"gameplay_change", "level_completed"}
DEFAULT_JSON = ROOT / "research" / "ARC3_TOP3_POSTERIOR_GATE_AUDIT.json"
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_TOP3_POSTERIOR_GATE_AUDIT.md"
)


def _rank_prior():
    namespace: dict[str, Any] = {}
    exec(
        compile(
            patched_memory_source(),
            "<top3-memory>",
            "exec",
        ),
        namespace,
    )
    return namespace["action_prior"]


def canonical_action(value: Any) -> str:
    action = " ".join(str(value or "").split()).upper()
    return ALIASES.get(action, action)


def is_control(action: str) -> bool:
    action = canonical_action(action)
    return (
        bool(action)
        and action not in {"RESET", "UNDO", "MOUSE"}
        and not action.startswith("MOUSE(")
    )


def posterior_mass(
    actions: Iterable[str],
    *,
    limit: int = 3,
    alpha: float = 0.5,
) -> tuple[float, list[str], int]:
    counts = Counter(
        canonical_action(action)
        for action in actions
        if is_control(action)
    )
    total = sum(counts.values())
    ranked = sorted(
        counts,
        key=lambda action: (-counts[action], action),
    )[: max(1, min(5, int(limit)))]
    mass = (
        sum(counts[action] for action in ranked)
        + alpha * len(ranked)
    ) / (total + alpha * len(CONTROL_UNIVERSE))
    return mass, ranked, total


def evaluate_dataset(path: Path) -> dict[str, Any]:
    records = load_transitions(path)
    by_run: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_run[str(record["path"])].append(record)
    rank = _rank_prior()
    observations = []
    for run_records in by_run.values():
        ordered = sorted(
            run_records,
            key=lambda row: int(row["event_index"]),
        )
        current_level = None
        actions: list[str] = []
        completed: list[dict[str, Any]] = []
        seen_levels: set[int] = set()
        for record in ordered:
            level = int(record["level"])
            if current_level is None:
                current_level = level
            if level != current_level:
                if actions:
                    completed.append({"actions": list(actions)})
                current_level = level
                actions = []
            if level not in seen_levels:
                seen_levels.add(level)
                prior = rank(completed, 3, 30)
                if prior:
                    all_actions = [
                        action
                        for item in completed
                        for action in item["actions"]
                    ]
                    mass, _, support = posterior_mass(all_actions)
                    first = canonical_action(record["action"])
                    control_first = is_control(first)
                    observations.append(
                        {
                            "game": str(record["game"]),
                            "level": level,
                            "mass": mass,
                            "support": support,
                            "control_first": control_first,
                            "top3_hit": (
                                first in prior
                                if control_first
                                else False
                            ),
                            "effective_after_hit": (
                                str(record["effect"]) in SUCCESS_EFFECTS
                            ),
                        }
                    )
            actions.append(str(record["action"]))
    thresholds = {}
    for threshold in THRESHOLDS:
        selected = [
            row for row in observations if row["mass"] >= threshold
        ]
        control_first = [
            row for row in selected if row["control_first"]
        ]
        hits = [row for row in control_first if row["top3_hit"]]
        effective = [
            row for row in hits if row["effective_after_hit"]
        ]
        thresholds[str(threshold)] = {
            "injections": len(selected),
            "games_with_injection": len(
                {row["game"] for row in selected}
            ),
            "control_first": len(control_first),
            "top3_hits": len(hits),
            "top3_rate": len(hits) / len(control_first)
            if control_first
            else 0.0,
            "top3_effective": len(effective),
            "top3_effective_rate": len(effective) / len(hits)
            if hits
            else 0.0,
        }
    return {
        "events_dir": str(path),
        "runs": len(by_run),
        "games": len({record["game"] for record in records}),
        "transitions": len(records),
        "ungated_injections": len(observations),
        "ungated_mean_posterior_mass": (
            sum(row["mass"] for row in observations)
            / len(observations)
            if observations
            else 0.0
        ),
        "thresholds": thresholds,
    }


def build_report() -> dict[str, Any]:
    datasets = {
        name: evaluate_dataset(path)
        for name, path in DATASETS.items()
        if path.is_dir()
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "datasets": datasets,
        "selected_threshold": 0.8,
        "regime": "Dirichlet(alpha=0.5) over five canonical controls",
        "decision": {
            "use_posterior_gate_in_safe_profile": True,
            "reason": (
                "The 0.8 gate preserves almost all observed top3 hits while "
                "removing lower-confidence injections. It is a safety gate, "
                "not a score-promotion claim."
            ),
        },
        "claim_boundary": (
            "Observed public and memory-dev trajectories only. Matching the "
            "model's first action is not adoption, causality, or hidden RHAE."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 Top3 Posterior Gate Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
    ]
    for name, dataset in report["datasets"].items():
        lines.extend(
            [
                f"## {name}",
                "",
                f"- Runs: `{dataset['runs']}`",
                f"- Games: `{dataset['games']}`",
                f"- Transitions: `{dataset['transitions']}`",
                f"- Ungated injections: `{dataset['ungated_injections']}`",
                "",
                "| Threshold | Injections | Games | Top3 hits | Top3 rate |",
                "|---:|---:|---:|---:|---:|",
            ]
        )
        for threshold, row in dataset["thresholds"].items():
            lines.append(
                f"| {threshold} | {row['injections']} | "
                f"{row['games_with_injection']} | {row['top3_hits']} | "
                f"{row['top3_rate']:.1%} |"
            )
        lines.append("")
    lines.extend(
        [
            "## Decision",
            "",
            f"Selected posterior threshold: "
            f"`{report['selected_threshold']}`.",
            "",
            report["decision"]["reason"],
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--markdown", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()
    report = build_report()
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(json.dumps({
        "selected_threshold": report["selected_threshold"],
        "datasets": {
            name: dataset["thresholds"]["0.8"]
            for name, dataset in report["datasets"].items()
        },
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
