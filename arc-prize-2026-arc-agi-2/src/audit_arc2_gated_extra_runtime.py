"""Project runtime for confidence-gated extra views from recorded A-pass runs."""

from __future__ import annotations

import importlib.util
import json
from collections import Counter
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"
if str(WORK) not in sys.path:
    sys.path.insert(0, str(WORK))

from arc_loader import ArcDataset  # noqa: E402


OUTPUT = ROOT / "research" / "ARC2_GATED_EXTRA_RUNTIME_20261031.json"
MEASURED_EXTRA_RATIOS = (
    77.9 / 140.9,
    135.3 / 281.1,
    273.5 / 509.5,
    154.2 / 577.8,
)
HIDDEN_SCALE = 2.0
FOUR_L4_TWELVE_HOURS = 4.0 * 12.0


def _decoder_module():
    spec = importlib.util.spec_from_file_location(
        "runtime_audit_decoder",
        WORK / "arc_decoder.py",
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load decoder")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _output_confident(
    support_counts: list[int],
    views: int,
) -> bool:
    c1 = support_counts[0] if support_counts else 0
    c2 = support_counts[1] if len(support_counts) > 1 else 0
    return c1 >= max(6, views // 2) and c1 >= 2 * c2 + 2


def audit() -> dict:
    module = _decoder_module()
    challenges = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    data = ArcDataset.from_file(
        ROOT / "input" / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        ROOT / "input" / "arc-agi_evaluation_solutions.json"
    )
    decoder = module.ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(str(WORK / "full_eval_passA"))
    primary, _ = decoder.split_passes(decoder.decoded_results)
    telemetry_path = WORK / "telemetry.jsonl"
    telemetry = [
        json.loads(line)
        for line in telemetry_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    a_rows = {
        row["task"]: row
        for row in telemetry
        if row.get("pass_name") == "A"
        and row.get("task") in challenges
    }
    low_tasks = set()
    low_outputs = []
    for output_key, samples in primary.items():
        support = Counter(
            module.hashable(sample["solution"])
            for sample in samples.values()
        )
        counts = sorted(support.values(), reverse=True)
        views = max(
            [
                int(
                    row.get("unc", {})
                    .get(output_key, {})
                    .get("views", 16)
                )
                for row in a_rows.values()
                if output_key in row.get("unc", {})
            ]
            or [16]
        )
        if not _output_confident(counts, views):
            low_outputs.append(output_key)
            low_tasks.add(output_key.rsplit("_", 1)[0])
    base_eval_gpuh = sum(
        row["elapsed"] for row in a_rows.values()
    ) / 3600.0
    low_base_gpuh = sum(
        a_rows[task]["elapsed"]
        for task in low_tasks
        if task in a_rows
    ) / 3600.0
    ratios = sorted(MEASURED_EXTRA_RATIOS)
    median_ratio = statistics.median(ratios)
    max_ratio = max(ratios)
    projections = {
        f"extra_ratio_{ratio:.3f}": {
            "base_gpuh": HIDDEN_SCALE * base_eval_gpuh,
            "extra_gpuh": (
                HIDDEN_SCALE * low_base_gpuh * ratio
            ),
            "total_gpuh": (
                HIDDEN_SCALE * base_eval_gpuh
                + HIDDEN_SCALE * low_base_gpuh * ratio
            ),
            "budget_fraction": (
                (
                    HIDDEN_SCALE * base_eval_gpuh
                    + HIDDEN_SCALE * low_base_gpuh * ratio
                )
                / FOUR_L4_TWELVE_HOURS
            ),
        }
        for ratio in (median_ratio, max_ratio)
    }
    conservative = projections[f"extra_ratio_{max_ratio:.3f}"]
    checks = {
        "all_eval_a_tasks_have_telemetry": (
            set(a_rows) == set(challenges)
        ),
        "low_confidence_trigger_nonempty": bool(low_tasks),
        "median_projection_below_80pct": (
            projections[f"extra_ratio_{median_ratio:.3f}"][
                "budget_fraction"
            ]
            <= 0.8
        ),
        "conservative_projection_below_budget": (
            conservative["budget_fraction"] <= 1.0
        ),
    }
    return {
        "schema_version": 1,
        "created_at": "2026-10-31T20:32:00Z",
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_GATED_EXTRA_RUNTIME",
        "eval_tasks": len(a_rows),
        "base_eval_gpuh": base_eval_gpuh,
        "low_confidence_outputs": len(low_outputs),
        "low_confidence_tasks": len(low_tasks),
        "low_confidence_base_gpuh": low_base_gpuh,
        "measured_extra_ratios": list(MEASURED_EXTRA_RATIOS),
        "median_extra_ratio": median_ratio,
        "max_extra_ratio": max_ratio,
        "hidden_task_scale": HIDDEN_SCALE,
        "four_l4_twelve_hour_budget_gpuh": FOUR_L4_TWELVE_HOURS,
        "projections": projections,
        "checks": checks,
        "ok": all(checks.values()),
        "decision": (
            "runtime_plausible_for_dev_smoke"
            if all(checks.values())
            else "runtime_risk_too_high"
        ),
        "claim_boundary": (
            "Linear projection from 120 evaluation tasks to 240 test tasks. "
            "It is not measured hidden runtime and cannot guarantee worker "
            "admission or task completion."
        ),
    }


def main() -> None:
    report = audit()
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

