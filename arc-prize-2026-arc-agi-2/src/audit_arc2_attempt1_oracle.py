"""Audit deployable A/B oracle headroom when attempt 1 is wrong."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from audit_arc2_cross_architecture_pool import (  # noqa: E402
    DEFAULT_ASTRA_AUDIT,
    DEFAULT_BASE_INFERENCE,
    DEFAULT_BASE_SUBMISSION,
    _read_json,
    attempts_from_submission,
    load_base_rankings,
    output_weights,
    protected_astra_keys,
)
from audit_arc2_pixel_consensus import pixel_supermajority  # noqa: E402

DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC2_ATTEMPT1_WRONG_ORACLE_AUDIT_20261031.json"
)


def _rank_or_none(
    candidates,
    truth: np.ndarray,
) -> int | None:
    for rank, item in enumerate(candidates, start=1):
        if np.array_equal(np.asarray(item.grid), truth):
            return rank
    return None


def audit(
    *,
    base_submission_path: Path = DEFAULT_BASE_SUBMISSION,
    base_inference_dir: Path = DEFAULT_BASE_INFERENCE,
    astra_audit_path: Path = DEFAULT_ASTRA_AUDIT,
    input_dir: Path = ROOT / "input",
) -> dict:
    solutions = _read_json(input_dir / "arc-agi_evaluation_solutions.json")
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    weights = output_weights(solutions)
    base = attempts_from_submission(
        _read_json(base_submission_path)
    )
    primary, secondary = load_base_rankings(
        base_inference_dir,
        input_dir / "arc-agi_evaluation_challenges.json",
        input_dir / "arc-agi_evaluation_solutions.json",
    )
    protected = protected_astra_keys(_read_json(astra_audit_path))
    counts = {
        "nonprotected_outputs": 0,
        "attempt1_exact": 0,
        "attempt2_exact": 0,
        "either_incumbent_exact": 0,
        "neither_incumbent_exact": 0,
        "attempt1_wrong": 0,
        "attempt1_wrong_top4_oracle": 0,
        "attempt1_wrong_both_wrong_top4_oracle": 0,
    }
    rows = []
    for key in sorted(truth):
        if key in protected:
            continue
        counts["nonprotected_outputs"] += 1
        attempt1, attempt2 = base[key]
        attempt1_ok = np.array_equal(attempt1, truth[key])
        attempt2_ok = np.array_equal(attempt2, truth[key])
        counts["attempt1_exact"] += attempt1_ok
        counts["attempt2_exact"] += attempt2_ok
        counts["either_incumbent_exact"] += attempt1_ok or attempt2_ok
        counts["neither_incumbent_exact"] += not (
            attempt1_ok or attempt2_ok
        )
        if attempt1_ok:
            continue
        counts["attempt1_wrong"] += 1
        pass_a = primary.get(key, ())
        pass_b = secondary.get(key, ())
        top4 = pass_a[:4] + pass_b[:4]
        oracle = any(
            np.array_equal(np.asarray(item.grid), truth[key])
            for item in top4
        )
        if not oracle:
            continue
        counts["attempt1_wrong_top4_oracle"] += 1
        if not attempt2_ok:
            counts["attempt1_wrong_both_wrong_top4_oracle"] += 1
        candidates_top2 = pass_a[:2] + pass_b[:2]
        replacement = pixel_supermajority(
            [np.asarray(item.grid) for item in candidates_top2],
            attempt2,
            required_votes=3,
        )
        rows.append(
            {
                "output_key": key,
                "shape": list(attempt1.shape),
                "attempt2_exact": bool(attempt2_ok),
                "truth_rank_pass_a": _rank_or_none(
                    pass_a,
                    truth[key],
                ),
                "truth_rank_pass_b": _rank_or_none(
                    pass_b,
                    truth[key],
                ),
                "top2_supermajority_exact": bool(
                    np.array_equal(replacement, truth[key])
                ),
            }
        )
    net_new = [
        row
        for row in rows
        if not row["attempt2_exact"]
    ]
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_ATTEMPT1_WRONG_ORACLE_AUDIT",
        "counts": counts,
        "oracle_rows": rows,
        "both_incumbents_wrong_rows": net_new,
        "top2_supermajority_net_new_hits": [
            row["output_key"]
            for row in net_new
            if row["top2_supermajority_exact"]
        ],
        "remaining_lower_rank_targets": [
            row["output_key"]
            for row in net_new
            if not row["top2_supermajority_exact"]
        ],
        "decision": "diagnostic_only_no_dev",
        "claim_boundary": (
            "Public 120-task candidate-pool audit. Remaining lower-rank "
            "targets are hypotheses for a separate held-out selector test, "
            "not evidence for another threshold sweep or dev request."
        ),
    }


def main() -> None:
    report = audit()
    DEFAULT_OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["counts"], indent=2, sort_keys=True))
    print(
        "top2_hits=",
        report["top2_supermajority_net_new_hits"],
    )
    print(
        "remaining=",
        report["remaining_lower_rank_targets"],
    )
    print("wrote", DEFAULT_OUTPUT)


if __name__ == "__main__":
    main()
