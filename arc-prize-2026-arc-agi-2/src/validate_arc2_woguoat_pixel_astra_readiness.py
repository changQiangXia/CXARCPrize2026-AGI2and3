"""Combine static, paired replay, and local TTT evidence into one dev gate."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTROL_VALIDATION = (
    ROOT / "research" / "ARC2_WOGUOAT_TRIPLE_PASS_EXACT_VALIDATION.json"
)
TREATMENT_VALIDATION = (
    ROOT
    / "research"
    / "ARC2_WOGUOAT_TRIPLE_PASS_PIXEL_ASTRA_VALIDATION.json"
)
PAIRED_AUDIT = (
    ROOT / "research" / "ARC2_WOGUOAT_PIXEL_ASTRA_COMPOSITE_20261031.json"
)
LOCAL_REPLAY = (
    ROOT
    / "kaggle_kernels"
    / "arc2_woguoat_triple_pass_pixel_astra"
    / "local_work"
    / "local_composite_replay.json"
)
STRESS_PANEL = (
    ROOT / "research" / "ARC2_WOGUOAT_PIXEL_STRESS_PANEL_20261031.json"
)
STRESS_SEED2 = (
    ROOT / "research" / "ARC2_WOGUOAT_PIXEL_STRESS_SEED2_20261031.json"
)
OUTPUT = (
    ROOT
    / "research"
    / "ARC2_WOGUOAT_PIXEL_ASTRA_READINESS.json"
)


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def validate() -> dict:
    control = _read(CONTROL_VALIDATION)
    treatment = _read(TREATMENT_VALIDATION)
    paired = _read(PAIRED_AUDIT)
    local = _read(LOCAL_REPLAY)
    stress = _read(STRESS_PANEL)
    seed2 = _read(STRESS_SEED2)
    composite = paired["pixel_plus_astra"]
    checks = {
        "control_static_valid": control.get("ok") is True,
        "control_public_score_31_94": control.get("public_score") == 31.94,
        "treatment_static_valid": treatment.get("ok") is True,
        "candidate_hashes_match": (
            treatment.get("treatment_sha256")
            == paired.get("candidate_notebook_sha256")
            == local.get("candidate_notebook_sha256")
        ),
        "paired_composite_ok": paired.get("ok") is True,
        "paired_delta_at_least_2_5": composite["delta_points"] >= 2.5,
        "paired_three_gains": len(composite["gained"]) >= 3,
        "paired_zero_losses": composite["lost"] == [],
        "paired_bootstrap_nonnegative": (
            composite["bootstrap"]["bootstrap_95_ci_points"][0] >= 0
        ),
        "local_replay_ok": local.get("ok") is True,
        "local_candidate_files_130": local.get("candidate_files") == 130,
        "local_control_3_of_4": (
            local["score"]["control"]["task_units"] == 3.0
        ),
        "local_composite_4_of_4": (
            local["score"]["composite"]["task_units"] == 4.0
        ),
        "local_expert_promotion": (
            local.get("promoted") == ["0934a4d8:0"]
        ),
        "local_attempt1_unchanged": (
            local["checks"]["control_attempt1_unchanged"]
            and local["checks"]["pixel_attempt1_unchanged"]
        ),
        "local_schema_valid": local["checks"]["all_grids_valid"],
        "stress_panel_advances": (
            stress.get("decision") == "advance_pixel_mechanism"
        ),
        "stress_panel_at_least_one_gain": bool(
            stress["pixel"]["gained"]
        ),
        "stress_panel_zero_losses": stress["pixel"]["lost"] == [],
        "stress_seed2_advances": (
            seed2.get("decision") == "advance_seed2_stable"
        ),
        "stress_seed2_gain": bool(seed2["pixel"]["gained"]),
        "stress_seed2_zero_losses": seed2["pixel"]["lost"] == [],
    }
    ready = all(checks.values())
    report = {
        "schema_version": 1,
        "competition": "arc-prize-2026-arc-agi-2",
        "checks": checks,
        "failed": sorted(
            key for key, value in checks.items() if not value
        ),
        "ready_for_user_matched_dev_review": ready,
        "decision": (
            "ready_for_user_review_matched_dev"
            if ready
            else "held_seed2_failed_replication"
        ),
        "public_control_score": 31.94,
        "private_paired_delta_points": composite["delta_points"],
        "private_paired_gains": composite["gained"],
        "private_paired_losses": composite["lost"],
        "stress_panel_gains": stress["pixel"]["gained"],
        "stress_panel_losses": stress["pixel"]["lost"],
        "stress_seed2_decision": seed2["decision"],
        "stress_seed2_gains": seed2["pixel"]["gained"],
        "stress_seed2_losses": seed2["pixel"]["lost"],
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "claim_boundary": (
            "Readiness for a matched integration dev review only. It is not "
            "a hidden-score estimate and does not authorize push or scoring."
        ),
    }
    return report


def main() -> None:
    report = validate()
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ready_for_user_matched_dev_review"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
