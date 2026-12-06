"""Simulate deterministic CURRENT repair on recorded H63 summaries."""

from __future__ import annotations

import argparse
import json
import random
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from src.audit_arc3_summary_prompt_outputs import (
    _contract_missing,
    _status_contradiction,
)
from src.arc3_summary_current_normalizer import normalize_current_line
from src.eval_arc3_summary_prompts_local import score_summary


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT
    / "research"
    / "ARC3_SUMMARY_CURRENT_NORMALIZER_SIMULATION_20261029.json"
)
PANELS = {
    "dev": (
        ROOT
        / "research"
        / "ARC3_SUMMARY_PROMPT_LOCAL_EVAL_CHECKPOINTS_20261029.json",
        ROOT / "research" / "ARC3_SUMMARY_CHECKPOINT_CASES_20261029.json",
    ),
    "holdout": (
        ROOT
        / "research"
        / "ARC3_SUMMARY_PROMPT_TRANSCRIPT_HOLDOUT_20261029.json",
        ROOT
        / "research"
        / "ARC3_SUMMARY_TRANSCRIPT_HOLDOUT_CASES_20261029.json",
    ),
    "control_base": (
        ROOT
        / "research"
        / "ARC3_SUMMARY_PROMPT_CONTROL_BASE_EVAL_20261029.json",
        ROOT / "research" / "ARC3_SUMMARY_CONTROL_BASE_CASES_20261029.json",
    ),
}
ACTION_FACT = re.compile(r"^(?:MOUSE\(|[A-Z]+$)")


def _macro(
    rows: list[dict[str, Any]],
    metric: str,
) -> dict[str, float]:
    grouped: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        grouped[str(row["game"])].append(float(row[metric]))
    return {
        game: sum(values) / len(values)
        for game, values in grouped.items()
    }


def _bootstrap(values: list[float]) -> list[float]:
    rng = random.Random(20261029)
    means = []
    for _ in range(5_000):
        means.append(
            sum(values[rng.randrange(len(values))] for _ in values)
            / len(values)
        )
    means.sort()
    return [means[124], means[4_874]]


def _runtime_state(facts: list[str]) -> dict[str, Any]:
    level = next(
        (int(fact.split()[1]) for fact in facts if fact.startswith("level ")),
        None,
    )
    step = next(
        (int(fact.split()[1]) for fact in facts if fact.startswith("step ")),
        None,
    )
    actions = [fact for fact in facts if ACTION_FACT.match(fact)]
    state: dict[str, Any] = {
        "level": level,
        "end_action_num": step,
        "executed_count": 1,
        "gameplay_changed": True,
        "executed_actions": actions[-1:],
    }
    if "completed the previous level" in facts:
        state["level_transition"] = True
    return state


def simulate_panel(
    summary_path: Path,
    cases_path: Path,
) -> dict[str, Any]:
    rows = json.loads(summary_path.read_text(encoding="utf-8"))["handoff"][
        "rows"
    ]
    cases = {
        str(case["id"]): case
        for case in json.loads(cases_path.read_text(encoding="utf-8"))["cases"]
    }
    repaired_rows = []
    status_contradictions_before = []
    status_contradictions_after = []
    contract_missing_before = []
    contract_missing_after = []
    for row in rows:
        case = cases[str(row["case_id"])]
        facts = list(case["facts"])
        summary = normalize_current_line(
            str(row["summary"]),
            _runtime_state(facts),
        )
        repaired_rows.append(
            {
                "case_id": row["case_id"],
                "game": row["game"],
                "summary": summary,
                **score_summary(summary, facts),
            }
        )
        if _status_contradiction(str(row["summary"]), facts):
            status_contradictions_before.append(row["case_id"])
        if _status_contradiction(summary, facts):
            status_contradictions_after.append(row["case_id"])
        if _contract_missing(str(row["summary"]), facts):
            contract_missing_before.append(row["case_id"])
        if _contract_missing(summary, facts):
            contract_missing_after.append(row["case_id"])
    metrics = {}
    for key in (
        "fact_recall",
        "field_coverage_rate",
        "label_coverage_rate",
        "summary_chars",
    ):
        before = _macro(rows, key)
        after = _macro(repaired_rows, key)
        diffs = [after[game] - before[game] for game in sorted(before)]
        metrics[key] = {
            "before": sum(before.values()) / len(before),
            "after": sum(after.values()) / len(after),
            "delta": sum(diffs) / len(diffs),
            "bootstrap_95": _bootstrap(diffs),
        }
    return {
        "cases": len(rows),
        "games": len({row["game"] for row in rows}),
        "metrics": metrics,
        "runtime_consistency": {
            "status_contradictions_before": status_contradictions_before,
            "status_contradictions_after": status_contradictions_after,
            "contract_missing_before": contract_missing_before,
            "contract_missing_after": contract_missing_after,
        },
        "rows": repaired_rows,
    }


def build_report() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "claim_boundary": (
            "Deterministic simulation on recorded H63 outputs. Runtime state "
            "is reconstructed from audited checkpoint facts; this is not a "
            "production full-game result."
        ),
        "panels": {
            name: simulate_panel(summary_path, cases_path)
            for name, (summary_path, cases_path) in PANELS.items()
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = build_report()
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    for name, panel in report["panels"].items():
        print(
            name,
            {
                metric: {
                    "delta": round(values["delta"], 6),
                    "bootstrap_95": [
                        round(bound, 6)
                        for bound in values["bootstrap_95"]
                    ],
                }
                for metric, values in panel["metrics"].items()
            },
        )


if __name__ == "__main__":
    main()
