"""Audit paired local ARC3 summary-prompt outputs by game cluster."""

from __future__ import annotations

import argparse
import json
import random
import re
from collections import defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_SUMMARY_PROMPT_PAIR_AUDIT.json"
BOOTSTRAP_SEED = 20261029
BOOTSTRAP_ROUNDS = 5_000


def _load_rows(path: Path, prompt: str) -> dict[str, dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    prompt_data = payload.get(prompt)
    if not isinstance(prompt_data, dict):
        raise ValueError(f"{path} has no prompt {prompt!r}")
    rows = prompt_data.get("rows")
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{path} prompt {prompt!r} has no rows")
    result = {}
    for row in rows:
        case_id = str(row.get("case_id") or "")
        if not case_id or case_id in result:
            raise ValueError(f"missing or duplicate case id: {case_id!r}")
        result[case_id] = row
    return result


def _load_cases(path: Path) -> dict[str, dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    raw = payload.get("cases") if isinstance(payload, dict) else payload
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"{path} has no cases")
    result = {}
    for case in raw:
        if not isinstance(case, dict):
            raise ValueError(f"invalid case: {case!r}")
        case_id = str(case.get("id") or "")
        if not case_id or case_id in result:
            raise ValueError(f"missing or duplicate case id: {case_id!r}")
        result[case_id] = case
    return result


def _game(case_id: str, row: dict[str, Any]) -> str:
    return str(row.get("game") or case_id.split("_", 1)[0])


def _bootstrap(values: list[float]) -> list[float]:
    if not values:
        return [0.0, 0.0]
    rng = random.Random(BOOTSTRAP_SEED)
    means = []
    for _ in range(BOOTSTRAP_ROUNDS):
        sample = [values[rng.randrange(len(values))] for _ in values]
        means.append(sum(sample) / len(sample))
    means.sort()
    lower = int(0.025 * (len(means) - 1))
    upper = int(0.975 * (len(means) - 1))
    return [means[lower], means[upper]]


def _paired_game_deltas(
    baseline: dict[str, dict[str, Any]],
    treatment: dict[str, dict[str, Any]],
    metric: str,
) -> list[float]:
    grouped: dict[str, list[float]] = defaultdict(list)
    for case_id, before in baseline.items():
        after = treatment[case_id]
        grouped[_game(case_id, before)].append(
            float(after[metric]) - float(before[metric])
        )
    return [
        sum(values) / len(values)
        for _, values in sorted(grouped.items())
    ]


def _expected_status(facts: list[str]) -> str | None:
    if "completed the previous level" in facts:
        return "LEVEL_ADVANCED"
    if "still on the same level" in facts:
        return "SAME_LEVEL"
    return None


def _current_block(summary: str) -> str:
    match = re.search(r"(?im)^\s*[-*]?\s*CURRENT:\s*(.*)$", summary)
    if match:
        return match.group(1)
    return summary.splitlines()[0] if summary.splitlines() else summary


def _status_contradiction(
    summary: str,
    facts: list[str],
) -> bool:
    expected = _expected_status(facts)
    if expected is None:
        return False
    current = _current_block(summary).lower()
    if expected == "SAME_LEVEL":
        negative = any(
            phrase in current
            for phrase in (
                "still on the same level",
                "same level",
                "not completed",
                "no progress",
                "no-op",
                "level_completed: false",
                "level completed: false",
            )
        )
        positive = bool(
            re.search(
                r"(progress\s*[:=]?\s*(completed|success|advanced)"
                r"|level[- ]progress\s*[:=]?\s*completed"
                r"|level completed\s*[:=]?\s*true)",
                current,
            )
        )
        previous = bool(
            re.search(
                r"completed (?:the )?previous level|now (?:on|in) level",
                current,
            )
        )
        return positive and not negative and not previous
    if "still on the same level" in current or "not completed" in current:
        return not any(
            phrase in current
            for phrase in (
                "previous level",
                "advanced",
                "now on level",
                "now in level",
            )
        )
    return False


def _contract_missing(
    summary: str,
    facts: list[str],
) -> list[str]:
    current = _current_block(summary).lower()
    missing = []
    level = next(
        (int(fact.split()[1]) for fact in facts if fact.startswith("level ")),
        None,
    )
    step = next(
        (int(fact.split()[1]) for fact in facts if fact.startswith("step ")),
        None,
    )
    if level is not None and not re.search(
        rf"\blevel\s*[:=]?\s*{level}\b",
        current,
    ):
        missing.append("level")
    if step is not None and not re.search(
        rf"\b(?:step|action)\s*[:=]?\s*{step}\b",
        current,
    ):
        missing.append("step")
    return missing


def audit(
    baseline_path: Path,
    treatment_path: Path,
    cases_path: Path,
    *,
    baseline_prompt: str,
    treatment_prompt: str,
) -> dict[str, Any]:
    baseline = _load_rows(baseline_path, baseline_prompt)
    treatment = _load_rows(treatment_path, treatment_prompt)
    cases = _load_cases(cases_path)
    if set(baseline) != set(treatment):
        raise ValueError("baseline and treatment case ids differ")
    if not set(baseline) <= set(cases):
        raise ValueError("output case ids are missing from the case file")
    metrics = (
        "fact_recall",
        "field_coverage_rate",
        "label_coverage_rate",
        "summary_chars",
        "completion_tokens",
    )
    delta = {}
    for metric in metrics:
        by_game = _paired_game_deltas(baseline, treatment, metric)
        delta[metric] = {
            "game_macro_mean": sum(by_game) / len(by_game),
            "game_cluster_bootstrap_95": _bootstrap(by_game),
            "per_game": by_game,
        }
    treatment_audit = {
        "status_contradictions": [],
        "contract_missing": [],
    }
    for case_id, row in treatment.items():
        facts = cases[case_id].get("facts")
        if not isinstance(facts, list):
            raise ValueError(f"case {case_id} has no facts")
        if _status_contradiction(str(row.get("summary") or ""), facts):
            treatment_audit["status_contradictions"].append(case_id)
        missing = _contract_missing(str(row.get("summary") or ""), facts)
        if missing:
            treatment_audit["contract_missing"].append(
                {"case_id": case_id, "fields": missing}
            )
    return {
        "schema_version": 1,
        "baseline_source": str(baseline_path),
        "treatment_source": str(treatment_path),
        "cases_source": str(cases_path),
        "baseline_prompt": baseline_prompt,
        "treatment_prompt": treatment_prompt,
        "cases": len(baseline),
        "games": len(
            {_game(case_id, row) for case_id, row in baseline.items()}
        ),
        "delta": delta,
        "treatment_contract_audit": treatment_audit,
        "claim_boundary": (
            "Paired local Qwen summary-prompt audit. It does not estimate a "
            "production-model or hidden-leaderboard score."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--treatment", type=Path, required=True)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--baseline-prompt", required=True)
    parser.add_argument("--treatment-prompt", required=True)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = audit(
        args.baseline,
        args.treatment,
        args.cases,
        baseline_prompt=args.baseline_prompt,
        treatment_prompt=args.treatment_prompt,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
