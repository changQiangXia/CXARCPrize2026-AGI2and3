"""Replay the safe structural-semantic finalizer on existing local panels."""

from __future__ import annotations

import json
from pathlib import Path

from src.audit_arc2_p4_structural_selector import _load_pool_dirs
from src.audit_arc2_structural_cross_experts import _panel


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = (
    ROOT
    / "research"
    / "ARC2_EVGEN_STRUCTURAL_SEMANTIC_PANEL_REPLAYS_20261102.json"
)


def _public_data() -> tuple[dict, dict]:
    return (
        json.loads(
            (
                ROOT / "input" / "arc-agi_evaluation_challenges.json"
            ).read_text(encoding="utf-8")
        ),
        json.loads(
            (
                ROOT / "input" / "arc-agi_evaluation_solutions.json"
            ).read_text(encoding="utf-8")
        ),
    )


def _subset(
    challenges: dict,
    solutions: dict,
    task_ids: set[str],
) -> tuple[dict, dict]:
    ordered = sorted(task_ids)
    return (
        {task_id: challenges[task_id] for task_id in ordered},
        {task_id: solutions[task_id] for task_id in ordered},
    )


def replay() -> dict:
    challenges, solutions = _public_data()
    ab_root = (
        ROOT / "research" / "arc2_evgen_structural_smoke_ab2"
    )
    ab_challenges, ab_solutions = _subset(
        challenges,
        solutions,
        {"c7f57c3e", "800d221b"},
    )
    ab_pool = _load_pool_dirs(
        [
            (ab_root / "treatment_outputs_pass_a", ""),
            (ab_root / "treatment_outputs_pass_b", ".second"),
        ]
    )
    ab = _panel(
        "evgen_selector_sparse_ab2",
        ab_pool,
        ab_challenges,
        ab_solutions,
        include_guard=False,
    )

    sparse_root = (
        ROOT / "research" / "arc2_structural_sparse_smoke3_run_v2"
    )
    sparse_pool = _load_pool_dirs(
        [(sparse_root / "treatment_outputs", "")]
    )
    sparse_ids = {
        key.rsplit("_", 1)[0] for key in sparse_pool
    }
    sparse_challenges, sparse_solutions = _subset(
        challenges,
        solutions,
        sparse_ids,
    )
    sparse = _panel(
        "structural_sparse_smoke3",
        sparse_pool,
        sparse_challenges,
        sparse_solutions,
        include_guard=False,
    )

    checks = {
        "ab2_zero_loss": not ab["final"]["lost_vs_structural"],
        "ab2_attempt1_unchanged": ab["checks"][
            "attempt1_unchanged"
        ],
        "ab2_both_tasks_solved": ab["scores"]["final"] == 2.0,
        "sparse_zero_loss": not sparse["final"][
            "lost_vs_structural"
        ],
        "sparse_attempt1_unchanged": sparse["checks"][
            "attempt1_unchanged"
        ],
        "sparse_gain_present": bool(
            sparse["final"]["gained_vs_structural"]
        ),
    }
    return {
        "schema_version": 1,
        "experiment_id": "ARC2_STRUCTURAL_SEMANTIC_PANEL_REPLAYS",
        "recorded_at_utc": "2026-11-02T14:04:00Z",
        "panels": {
            "evgen_selector_sparse_ab2": ab,
            "structural_sparse_smoke3": sparse,
        },
        "checks": checks,
        "ok": all(checks.values()),
        "claim_boundary": (
            "CPU replay over already completed local candidate pools. It "
            "checks safe-finalizer composition, not hidden transfer."
        ),
    }


def main() -> None:
    report = replay()
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
