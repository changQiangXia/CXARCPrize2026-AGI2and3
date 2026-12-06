"""Audit the real-Evgen-safe structural plus semantic composite."""

from __future__ import annotations

import json
from pathlib import Path

from src.audit_arc2_consensus_diversity_full import _load_pool
from src.audit_arc2_p4_structural_selector import _load_pool_dirs
from src.audit_arc2_structural_cross_experts import _panel


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "research" / "ARC2_STRUCTURAL_SEMANTIC_20261102.json"


def _inputs(panel: Path) -> tuple[dict, dict]:
    return (
        json.loads(
            (
                panel / "input" / "arc-agi_evaluation_challenges.json"
            ).read_text(encoding="utf-8")
        ),
        json.loads(
            (
                panel / "input" / "arc-agi_evaluation_solutions.json"
            ).read_text(encoding="utf-8")
        ),
    )


def audit() -> dict:
    challenges = json.loads(
        (
            ROOT / "input" / "arc-agi_evaluation_challenges.json"
        ).read_text(encoding="utf-8")
    )
    solutions = json.loads(
        (
            ROOT / "input" / "arc-agi_evaluation_solutions.json"
        ).read_text(encoding="utf-8")
    )
    panels = {
        "public_120": _panel(
            "public_120",
            _load_pool(),
            challenges,
            solutions,
            include_guard=False,
        )
    }

    stress = ROOT / "research" / "woguoat_pixel_stress_panel"
    stress_challenges, stress_solutions = _inputs(stress)
    for name, directory in (
        ("stress_seed1", stress / "inference_outputs"),
        (
            "stress_seed2",
            ROOT
            / "research"
            / "woguoat_pixel_stress_seed2"
            / "inference_outputs",
        ),
        (
            "stress_seed3",
            ROOT
            / "research"
            / "woguoat_lowrank_seed3"
            / "inference_outputs",
        ),
    ):
        panels[name] = _panel(
            name,
            _load_pool_dirs([(directory, "")]),
            stress_challenges,
            stress_solutions,
            include_guard=False,
        )

    targeted = ROOT / "research" / "targeted_support_panel"
    targeted_challenges, targeted_solutions = _inputs(targeted)
    panels["targeted_two_seed"] = _panel(
        "targeted_two_seed",
        _load_pool_dirs(
            [
                (targeted / "run_x" / "inference_outputs", ".x"),
                (targeted / "run_y" / "inference_outputs", ".y"),
            ]
        ),
        targeted_challenges,
        targeted_solutions,
        include_guard=False,
    )

    for name, root in (
        (
            "transformed_support",
            ROOT / "research" / "transformed_support_panel",
        ),
        (
            "rank_fusion_stress",
            ROOT / "research" / "rank_fusion_stress_panel",
        ),
    ):
        panel_challenges = json.loads(
            (
                root / "input" / "arc-agi_evaluation_challenges.json"
            ).read_text(encoding="utf-8")
        )
        panel_solutions = json.loads(
            (
                root / "input" / "arc-agi_evaluation_solutions.json"
            ).read_text(encoding="utf-8")
        )
        panels[name] = _panel(
            name,
            _load_pool_dirs(
                [(root / "run_x" / "inference_outputs", "")]
            ),
            panel_challenges,
            panel_solutions,
            include_guard=False,
        )

    local_ttt = ROOT / "research" / "local_ttt_consensus_panel"
    local_pool = _load_pool_dirs(
        [(local_ttt / "inference_outputs", "")]
    )
    local_ids = {
        key.rsplit("_", 1)[0] for key in local_pool
    }
    panels["local_ttt"] = _panel(
        "local_ttt",
        local_pool,
        {
            task_id: challenges[task_id]
            for task_id in sorted(local_ids)
        },
        {
            task_id: solutions[task_id]
            for task_id in sorted(local_ids)
        },
        include_guard=False,
    )

    public = panels["public_120"]
    independent = [
        values
        for name, values in panels.items()
        if name != "public_120"
    ]
    checks = {
        "public_positive": (
            public["scores"]["final"]
            > public["scores"]["structural"]
        ),
        "public_zero_loss": (
            not public["final"]["lost_vs_structural"]
        ),
        "public_bootstrap_lower_positive": (
            public["final"]["bootstrap_vs_structural"][
                "bootstrap_95_ci_points"
            ][0]
            > 0
        ),
        "semantic_transfer": any(
            values["semantic"]["gained"]
            for values in independent
        ),
        "all_panels_zero_loss": all(
            not values["final"]["lost_vs_structural"]
            for values in panels.values()
        ),
        "all_attempt1_unchanged": all(
            values["checks"]["attempt1_unchanged"]
            for values in panels.values()
        ),
        "all_outputs_valid": all(
            values["checks"]["all_grids_valid"]
            for values in panels.values()
        ),
    }
    return {
        "schema_version": 1,
        "experiment_id": "ARC2_STRUCTURAL_SEMANTIC",
        "recorded_at_utc": "2026-11-02T14:02:00Z",
        "panels": panels,
        "checks": checks,
        "decision": (
            "advance_safe_local_candidate"
            if all(checks.values())
            else "hold"
        ),
        "claim_boundary": (
            "CPU replay plus a separate three-task Evgen A/B transfer run. "
            "This is not a hidden-score estimate and authorizes no Kaggle "
            "operation."
        ),
    }


def main() -> None:
    report = audit()
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    public = report["panels"]["public_120"]
    print(
        public["scores"],
        "gains=",
        public["final"]["gained_vs_structural"],
        "losses=",
        public["final"]["lost_vs_structural"],
    )
    print("decision:", report["decision"])
    if report["decision"] != "advance_safe_local_candidate":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
