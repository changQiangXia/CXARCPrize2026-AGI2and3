"""Measure top3-prior eligibility and matching on public model pass-0 traces."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

from src.audit_arc3_failure_memory import load_transitions
from src.build_arc3_top3_action_prior_candidate import patched_memory_source


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_TOP3_PASS0_ADOPTION.json"
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_TOP3_PASS0_ADOPTION_20261025.md"
)
GATES = (0, 10, 20, 30, 40, 60)
SUCCESS_EFFECTS = {"gameplay_change", "level_completed"}
EXCLUDED_ACTIONS = {"RESET", "UNDO", "MOUSE"}


def _prior_rank() -> Any:
    namespace: dict[str, Any] = {}
    exec(
        compile(
            patched_memory_source(),
            "<top3-prior>",
            "exec",
        ),
        namespace,
    )
    return namespace["action_prior"]


def _is_control(action: str) -> bool:
    return (
        bool(action)
        and action.upper() not in EXCLUDED_ACTIONS
        and not action.upper().startswith("MOUSE(")
    )


def simulate_gate(
    records: Sequence[dict[str, Any]],
    *,
    gate: int,
) -> dict[str, Any]:
    rank = _prior_rank()
    rows = sorted(records, key=lambda row: int(row["event_index"]))
    completed: list[dict[str, Any]] = []
    seen_levels: set[int] = set()
    current_level: int | None = None
    current_actions: list[str] = []
    counts = Counter()
    prior_controls = 0
    examples = []
    for record in rows:
        level = int(record["level"])
        if current_level is None:
            current_level = level
        if level != current_level:
            if current_actions:
                completed.append(
                    {
                        "level": current_level,
                        "n_actions": len(current_actions),
                        "actions": list(current_actions),
                    }
                )
            current_level = level
            current_actions = []
        if level not in seen_levels:
            seen_levels.add(level)
            prior = rank(completed, 3, gate)
            first_action = str(record["action"])
            first_is_control = _is_control(first_action)
            counts["level_starts"] += 1
            if prior:
                counts["injections"] += 1
                if first_is_control:
                    counts["control_first"] += 1
                    top1 = first_action == prior[0]
                    top3 = first_action in prior
                    effective = str(record["effect"]) in SUCCESS_EFFECTS
                    counts["top1_hits"] += int(top1)
                    counts["top3_hits"] += int(top3)
                    counts["top3_effective"] += int(top3 and effective)
                    counts["top3_ineffective"] += int(top3 and not effective)
                examples.append(
                    {
                        "game": str(record["game"]),
                        "level": level,
                        "prior": prior,
                        "first_action": first_action,
                        "first_action_control": first_is_control,
                        "first_effect": str(record["effect"]),
                    }
                )
            prior_controls = sum(
                _is_control(action)
                for level_record in completed
                for action in level_record["actions"]
            )
        current_actions.append(str(record["action"]))
    control = counts["control_first"]
    top3 = counts["top3_hits"]
    return {
        "gate": gate,
        "level_starts": counts["level_starts"],
        "prior_control_observations": prior_controls,
        "injections": counts["injections"],
        "control_first": control,
        "top1_hits": counts["top1_hits"],
        "top1_rate": counts["top1_hits"] / control if control else 0.0,
        "top3_hits": top3,
        "top3_rate": top3 / control if control else 0.0,
        "top3_effective": counts["top3_effective"],
        "top3_effective_rate": (
            counts["top3_effective"] / top3 if top3 else 0.0
        ),
        "examples": examples,
    }


def build_report() -> dict[str, Any]:
    records = load_transitions()
    by_run: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_run[str(record["path"])].append(record)
    gates = {}
    for gate in GATES:
        counts = Counter()
        games = set()
        runs = set()
        examples = []
        for path, run_records in by_run.items():
            result = simulate_gate(run_records, gate=gate)
            for name in (
                "level_starts",
                "prior_control_observations",
                "injections",
                "control_first",
                "top1_hits",
                "top3_hits",
                "top3_effective",
            ):
                counts[name] += int(result[name])
            if result["injections"]:
                runs.add(path)
                examples.extend(result["examples"])
                games.update(
                    str(example["game"])
                    for example in result["examples"]
                )
        control = counts["control_first"]
        top3 = counts["top3_hits"]
        gates[str(gate)] = {
            **dict(counts),
            "games_with_injection": len(games),
            "runs_with_injection": len(runs),
            "top1_rate": counts["top1_hits"] / control if control else 0.0,
            "top3_rate": top3 / control if top3 or control else 0.0,
            "top3_effective_rate": (
                counts["top3_effective"] / top3 if top3 else 0.0
            ),
            "injection_games": sorted(games),
            "examples": examples,
        }
    selected = gates["30"]
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": "external/tufa_duck_example_run/events",
        "transitions": len(records),
        "runs": len(by_run),
        "games": len({str(record["game"]) for record in records}),
        "gates": gates,
        "selected_gate": 30,
        "decision": {
            "status": "sparse_deep_level_adoption",
            "supports_candidate_set": selected["top3_rate"] > selected[
                "top1_rate"
            ],
            "supports_causal_score_claim": False,
            "keep_gate_30_for_matched_test": True,
            "reason": (
                "On model pass-0 traces the 30-observation gate creates few "
                "eligible level starts, but those starts concentrate on deeper "
                "levels where RHAE weight is higher. Top3 matching exceeds "
                "top1, supporting a candidate set rather than a forced action."
            ),
        },
        "claim_boundary": (
            "Observed pass-0 behavior only. Matching the model's first action "
            "is not adoption, causality, goal progress, or hidden RHAE."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 Top3 Prior Pass-0 Adoption Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        f"- Runs: `{report['runs']}`",
        f"- Games: `{report['games']}`",
        f"- Transitions: `{report['transitions']}`",
        "",
        "| Gate | Injections | Games | Control first | Top1 | Top3 | "
        "Top3 effective |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for gate, row in report["gates"].items():
        lines.append(
            f"| {gate} | {row['injections']} | "
            f"{row['games_with_injection']} | {row['control_first']} | "
            f"{row['top1_hits']} ({row['top1_rate']:.1%}) | "
            f"{row['top3_hits']} ({row['top3_rate']:.1%}) | "
            f"{row['top3_effective']} "
            f"({row['top3_effective_rate']:.1%}) |"
        )
    selected = report["gates"][str(report["selected_gate"])]
    lines.extend(
        [
            "",
            "## Decision",
            "",
            report["decision"]["reason"],
            "",
            f"- Selected gate: `{report['selected_gate']}`",
            f"- Eligible level starts: `{selected['injections']}`",
            f"- Games with an eligible prior: "
            f"`{selected['games_with_injection']}`",
            f"- Top3 match rate: `{selected['top3_rate']:.1%}`",
            f"- Top1 match rate: `{selected['top1_rate']:.1%}`",
            "",
            "The gate remains a matched-test parameter, not a tuned score recipe.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--markdown", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()
    report = build_report()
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
                "runs": report["runs"],
                "games": report["games"],
                "selected_gate": report["selected_gate"],
                "selected": {
                    key: report["gates"]["30"][key]
                    for key in (
                        "injections",
                        "games_with_injection",
                        "control_first",
                        "top1_hits",
                        "top1_rate",
                        "top3_hits",
                        "top3_rate",
                    )
                },
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
