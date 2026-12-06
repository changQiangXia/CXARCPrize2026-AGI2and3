"""Audit repeated-failure support for the ARC3 Beta-Bernoulli guard."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from src.audit_arc3_failure_memory import (
    FAILURE_EFFECTS,
    SUCCESS_EFFECTS,
    load_transitions,
    transition_key,
)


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
SUPPORTS = (1, 2, 3)
DEFAULT_JSON = ROOT / "research" / "ARC3_PHASE_BETA_GATE_AUDIT.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_PHASE_BETA_GATE_AUDIT.md"


def summarize_effects(
    effects_by_key: dict[tuple[Any, ...], list[str]],
    *,
    minimum_support: int,
) -> dict[str, Any]:
    groups = 0
    potential = 0
    conflicts = 0
    by_game: Counter[str] = Counter()
    evidence_by_game: Counter[str] = Counter()
    for key, effects in effects_by_key.items():
        failures = sum(effect in FAILURE_EFFECTS for effect in effects)
        if failures < minimum_support:
            continue
        groups += 1
        evidence_by_game[str(key[0])] += 1
        saved = max(0, failures - minimum_support)
        potential += saved
        by_game[str(key[0])] += saved
        if any(effect in SUCCESS_EFFECTS for effect in effects):
            conflicts += 1
    return {
        "minimum_support": minimum_support,
        "repeated_failure_groups": groups,
        "potential_redundant_actions": potential,
        "games_with_support": len(evidence_by_game),
        "groups_by_game": dict(sorted(evidence_by_game.items())),
        "later_success_conflicts": conflicts,
        "largest_game_share": (
            max(by_game.values()) / potential if potential else 0.0
        ),
    }


def evaluate_dataset(path: Path) -> dict[str, Any]:
    records = load_transitions(path)
    effects_by_key: dict[tuple[Any, ...], list[str]] = defaultdict(list)
    for record in records:
        key = transition_key(record, context_window=3)
        effects_by_key[key].append(str(record["effect"]))
    return {
        "events_dir": str(path),
        "games": len({record["game"] for record in records}),
        "transitions": len(records),
        "supports": {
            str(support): summarize_effects(
                effects_by_key,
                minimum_support=support,
            )
            for support in SUPPORTS
        },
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
        "selected_minimum_support": 2,
        "posterior": {
            "family": "Beta-Bernoulli",
            "prior": "Jeffreys Beta(0.5, 0.5)",
            "maximum_success_probability": 0.2,
            "override": "one immediate reissue",
        },
        "decision": {
            "use_in_safe_profile": True,
            "reason": (
                "Requiring two failures retains most audited public "
                "opportunities while eliminating single-observation blocks. "
                "The current memory-dev traces produce no eligible block at "
                "support two."
            ),
        },
        "claim_boundary": (
            "Public and memory-dev trajectory audit only. Potential actions "
            "saved are not accepted live actions or hidden RHAE."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 Beta-Bernoulli Phase Guard Audit",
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
                f"- Games: `{dataset['games']}`",
                f"- Transitions: `{dataset['transitions']}`",
                "",
                "| Minimum support | Groups | Potential actions | "
                "Games with support | "
                "Later-success conflicts |",
                "|---:|---:|---:|---:|---:|",
            ]
        )
        for support, row in dataset["supports"].items():
            lines.append(
                f"| {support} | {row['repeated_failure_groups']} | "
                f"{row['potential_redundant_actions']} | "
                f"{row['games_with_support']} | "
                f"{row['later_success_conflicts']} |"
            )
        lines.append("")
    lines.extend(
        [
            "## Decision",
            "",
            f"Safe-profile minimum support: "
            f"`{report['selected_minimum_support']}`.",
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
        "selected_minimum_support": report["selected_minimum_support"],
        "datasets": {
            name: dataset["supports"]["2"]
            for name, dataset in report["datasets"].items()
        },
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
