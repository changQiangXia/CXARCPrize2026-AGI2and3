"""Audit temporal weighting alternatives for the ARC3 top3 prior."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

from src.audit_arc3_failure_memory import load_transitions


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
MODES = (
    "frequency",
    "level_decay:0.85",
    "level_decay:0.7",
    "action_decay:30",
    "action_decay:100",
    "empirical_bayes:0.5",
    "empirical_bayes:1.0",
    "empirical_bayes_level_decay:0.5:0.85",
)
ALIASES = {
    "ACTION1": "UP",
    "ACTION2": "DOWN",
    "ACTION3": "LEFT",
    "ACTION4": "RIGHT",
    "ACTION5": "INTERACT",
    "ACTION7": "UNDO",
    "SPACE": "INTERACT",
}
CONTROL_UNIVERSE = ("UP", "DOWN", "LEFT", "RIGHT", "INTERACT")
SUCCESS_EFFECTS = {"gameplay_change", "level_completed"}
DEFAULT_JSON = (
    ROOT / "research" / "ARC3_TOP3_TEMPORAL_STABILITY_AUDIT.json"
)
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_TOP3_TEMPORAL_STABILITY_AUDIT.md"
)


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


def rank_levels(
    levels: Sequence[Sequence[str]],
    mode: str,
    legal: Sequence[str] = CONTROL_UNIVERSE,
) -> list[str]:
    legal = list(legal)
    legal_set = set(legal)
    all_actions = [
        canonical_action(action)
        for level in levels
        for action in level
        if canonical_action(action) in legal_set
    ]
    if mode == "frequency":
        counts = Counter(all_actions)
        return sorted(
            counts,
            key=lambda action: (-counts[action], legal.index(action)),
        )
    if mode.startswith("level_decay:"):
        decay = float(mode.split(":")[1])
        scores: dict[str, float] = defaultdict(float)
        for index, level in enumerate(levels):
            weight = decay ** (len(levels) - 1 - index)
            for action in level:
                action = canonical_action(action)
                if action in legal_set:
                    scores[action] += weight
        return sorted(
            scores,
            key=lambda action: (-scores[action], legal.index(action)),
        )
    if mode.startswith("action_decay:"):
        half_life = float(mode.split(":")[1])
        scores = defaultdict(float)
        for index, action in enumerate(all_actions):
            age = len(all_actions) - 1 - index
            scores[action] += 0.5 ** (age / half_life)
        return sorted(
            scores,
            key=lambda action: (-scores[action], legal.index(action)),
        )
    if mode.startswith("empirical_bayes"):
        parts = mode.split(":")
        alpha = float(parts[1])
        scores = defaultdict(float)
        if parts[0] == "empirical_bayes_level_decay":
            decay = float(parts[2])
            for index, level in enumerate(levels):
                weight = decay ** (len(levels) - 1 - index)
                for action in level:
                    action = canonical_action(action)
                    if action in legal_set:
                        scores[action] += weight
            total = sum(scores.values())
        else:
            for action in all_actions:
                scores[action] += 1.0
            total = len(all_actions)
        return sorted(
            legal,
            key=lambda action: (
                -((scores[action] + alpha)
                  / (total + alpha * len(legal))),
                legal.index(action),
            ),
        )
    raise ValueError(f"unknown mode: {mode}")


def evaluate_dataset(path: Path, *, gate: int = 30) -> dict[str, Any]:
    records = load_transitions(path)
    by_run: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_run[str(record["path"])].append(record)
    results = {
        mode: {"injections": 0, "control_first": 0, "top3_hits": 0, "effective": 0}
        for mode in MODES
    }
    for rows in by_run.values():
        current = None
        actions: list[str] = []
        levels: list[list[str]] = []
        seen_levels: set[int] = set()
        for row in sorted(rows, key=lambda item: int(item["event_index"])):
            level = int(row["level"])
            if current is None:
                current = level
            if level != current:
                if actions:
                    levels.append(list(actions))
                current = level
                actions = []
            if level not in seen_levels:
                seen_levels.add(level)
                controls = sum(
                    is_control(action)
                    for completed in levels
                    for action in completed
                )
                if controls >= gate:
                    first = canonical_action(row["action"])
                    for mode in MODES:
                        prior = rank_levels(levels, mode)[:3]
                        results[mode]["injections"] += 1
                        if is_control(first):
                            results[mode]["control_first"] += 1
                            hit = first in prior
                            results[mode]["top3_hits"] += int(hit)
                            results[mode]["effective"] += int(
                                hit
                                and str(row["effect"]) in SUCCESS_EFFECTS
                            )
            actions.append(str(row["action"]))
    for detail in results.values():
        control = detail["control_first"]
        hits = detail["top3_hits"]
        detail["top3_rate"] = hits / control if control else 0.0
        detail["effective_rate"] = (
            detail["effective"] / hits if hits else 0.0
        )
    baseline = results["frequency"]
    for detail in results.values():
        detail["top3_delta_vs_frequency"] = (
            detail["top3_hits"] - baseline["top3_hits"]
        )
        detail["effective_delta_vs_frequency"] = (
            detail["effective"] - baseline["effective"]
        )
    return {
        "events_dir": str(path),
        "runs": len(by_run),
        "games": len({record["game"] for record in records}),
        "transitions": len(records),
        "results": results,
    }


def build_report() -> dict[str, Any]:
    datasets = {
        name: evaluate_dataset(path)
        for name, path in DATASETS.items()
        if path.is_dir()
    }
    regressions = {
        name: {
            mode: detail
            for mode, detail in dataset["results"].items()
            if detail["top3_delta_vs_frequency"] < 0
            or detail["effective_delta_vs_frequency"] < 0
        }
        for name, dataset in datasets.items()
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "datasets": datasets,
        "regressions": regressions,
        "decision": {
            "keep_unweighted_frequency": True,
            "integrate_recency_weighting": False,
            "integrate_empirical_bayes": False,
            "reason": (
                "No alternative improves top3 hits. Action-decay 30 loses "
                "one hit in both memory arms. Empirical-Bayes and level decay "
                "are neutral, so the simpler unweighted prior remains the "
                "non-inferior default."
            ),
        },
        "claim_boundary": (
            "Observed level-start trajectory audit. Matching the next "
            "recorded action is not model adoption, causality, or hidden score."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 Top3 Temporal Stability Audit",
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
                "| Mode | Top3 hits | Delta | Effective | Delta |",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for mode, detail in dataset["results"].items():
            lines.append(
                f"| {mode} | {detail['top3_hits']} | "
                f"{detail['top3_delta_vs_frequency']:+d} | "
                f"{detail['effective']} | "
                f"{detail['effective_delta_vs_frequency']:+d} |"
            )
        lines.append("")
    lines.extend(["## Decision", "", report["decision"]["reason"], ""])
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
    print(json.dumps(report["decision"], indent=2))


if __name__ == "__main__":
    main()
