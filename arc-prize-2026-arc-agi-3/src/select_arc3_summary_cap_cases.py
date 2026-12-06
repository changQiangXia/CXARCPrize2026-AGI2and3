"""Select summary-checkpoint cases that hit a generation cap."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EVAL = (
    ROOT / "research" / "ARC3_SUMMARY_TRANSCRIPT_EXPANDED_EVAL_20261029.json"
)
DEFAULT_CASES = (
    ROOT / "research" / "ARC3_SUMMARY_TRANSCRIPT_EXPANDED_CASES_20261029.json"
)
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_SUMMARY_TRANSCRIPT_CAP_CASES_20261029.json"
)


def select_cap_cases(
    evaluation: dict[str, Any],
    cases: dict[str, Any],
) -> dict[str, Any]:
    cap = int(evaluation.get("max_new_tokens") or 0)
    if cap <= 0:
        raise ValueError("evaluation must declare a positive max_new_tokens")
    hits: dict[str, list[str]] = {}
    for prompt, aggregate in evaluation.items():
        if not isinstance(aggregate, dict) or "rows" not in aggregate:
            continue
        for row in aggregate["rows"]:
            if int(row.get("completion_tokens") or 0) >= cap:
                hits.setdefault(str(row["case_id"]), []).append(str(prompt))
    by_id = {str(case["id"]): case for case in cases["cases"]}
    missing = sorted(set(hits) - set(by_id))
    if missing:
        raise ValueError(f"cap-hit cases missing from source: {missing}")
    selected = [by_id[case_id] for case_id in sorted(hits)]
    return {
        "schema_version": 1,
        "source_cases": cases.get("source"),
        "cap_tokens": cap,
        "selected_case_count": len(selected),
        "selected_game_count": len({case["game"] for case in selected}),
        "prompt_hits": {
            case_id: sorted(set(prompts))
            for case_id, prompts in sorted(hits.items())
        },
        "cases": selected,
        "claim_boundary": (
            "Cases whose surrogate generation reached the prior cap. They are "
            "selected only to measure complete output length and must still be "
            "clustered by game."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--evaluation", type=Path, default=DEFAULT_EVAL)
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = select_cap_cases(
        json.loads(args.evaluation.read_text(encoding="utf-8")),
        json.loads(args.cases.read_text(encoding="utf-8")),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "cases": report["selected_case_count"],
                "games": report["selected_game_count"],
                "prompt_hits": report["prompt_hits"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
