"""Validate the local cache-safe plus known-no-op guard branch."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_cache_safe_noop_guard_candidate import (
    GUARD_SOURCE,
    GUARD_PROFILE,
    NOTEBOOK,
    OUTPUT,
    STAGE0_PLAN,
    build_metadata,
    build_notebook,
)
from src.build_arc3_composite_candidate import (
    compress_writefile_cells,
    sha256,
    source,
)
from src.build_arc3_evidence_loop_candidate import (
    TREATMENT_OUTPUT,
    build_notebook as build_parent_notebook,
)
from src.build_arc3_memory_candidate import RTX_DOCKER_IMAGE


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_CACHE_SAFE_NOOP_GUARD_READINESS.json"
ENHANCED_FREEZE = (
    ROOT / "research" / "ARC3_NOOP_GUARD_ENHANCED_FREEZE_20261026.json"
)
DEV_APPROVAL = ROOT / "research" / "ARC3_DEV_APPROVAL_20261026.json"


def _guard_behavior(notebook: dict[str, Any]) -> dict[str, bool]:
    del notebook
    namespace: dict[str, Any] = {"__name__": "candidate_noop_guard"}
    exec(GUARD_SOURCE.read_text(encoding="utf-8"), namespace)
    guard_type = namespace["NoopRepeatGuard"]
    signature = namespace["action_signature"]

    guard = guard_type()
    guard.note_level(1)
    guard.observe("state-a", "UP", gameplay_changed=False)
    first_blocked = guard.should_block("state-a", "UP")
    override_allowed = not guard.should_block("state-a", "UP")
    third_blocked = guard.should_block("state-a", "UP")

    success_guard = guard_type()
    success_guard.observe("state-a", "UP", gameplay_changed=False)
    success_guard.observe("state-a", "UP", gameplay_changed=True)
    success_clears_record = not success_guard.should_block("state-a", "UP")

    level_guard = guard_type()
    level_guard.observe("state-b", "LEFT", gameplay_changed=False)
    level_guard.note_level(2)
    level_change_clears = not level_guard.should_block("state-b", "LEFT")

    return {
        "first_matching_noop_blocked": first_blocked,
        "immediate_override_allowed": override_allowed,
        "third_attempt_blocked_again": third_blocked,
        "success_clears_record": success_clears_record,
        "level_change_clears_record": level_change_clears,
        "mouse_signatures_canonical": (
            signature({"action": "MOUSE", "row": 4, "col": 7})
            == signature("MOUSE(row=4, col=7)")
            == "MOUSE(4,7)"
        ),
    }


def validate() -> dict[str, Any]:
    output = OUTPUT.resolve()
    notebook_path = output / NOTEBOOK
    metadata_path = output / "kernel-metadata.json"
    manifest_path = output / "candidate_manifest.json"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    plan = json.loads(STAGE0_PLAN.read_text(encoding="utf-8"))
    freeze = json.loads(ENHANCED_FREEZE.read_text(encoding="utf-8"))
    approval = (
        json.loads(DEV_APPROVAL.read_text(encoding="utf-8"))
        if DEV_APPROVAL.is_file()
        else {}
    )

    expected_notebook = compress_writefile_cells(build_notebook())
    expected_metadata = build_metadata()
    parent_path = TREATMENT_OUTPUT.resolve()
    parent_metadata = json.loads(
        (parent_path / "kernel-metadata.json").read_text(encoding="utf-8")
    )
    parent_notebook = json.loads(
        (parent_path / parent_metadata["code_file"]).read_text(encoding="utf-8")
    )
    parent_cells = [source(cell) for cell in parent_notebook["cells"]]
    candidate_cells = [source(cell) for cell in notebook["cells"]]
    differing = [
        index
        for index, (left, right) in enumerate(
            zip(parent_cells, candidate_cells)
        )
        if left != right
    ]

    normalized_profile = candidate_cells[30].replace(
        '"ARC3_NOOP_REPEAT_GUARD": "1"',
        '"ARC3_NOOP_REPEAT_GUARD": "0"',
        1,
    )
    profile_matches_single_variable = normalized_profile == parent_cells[30]
    behavior = _guard_behavior(notebook)
    text = "\n".join(candidate_cells)
    uncompressed_text = "\n".join(
        source(cell) for cell in build_notebook()["cells"]
    )

    checks = {
        "notebook_matches_generator": notebook == expected_notebook,
        "metadata_matches_generator": metadata == expected_metadata,
        "notebook_hash_matches_manifest": (
            manifest["files"]["notebook"]["sha256"]
            == sha256(notebook_path)
        ),
        "metadata_hash_matches_manifest": (
            manifest["files"]["metadata"]["sha256"]
            == sha256(metadata_path)
        ),
        "stage0_plan_hash_matches_manifest": (
            manifest["files"]["stage0_plan"]["sha256"]
            == sha256(STAGE0_PLAN)
        ),
        "freeze_status_allows_authorized_dev": (
            freeze.get("status")
            in {
                "frozen_waiting_user_dev_approval",
                "frozen_authorized_dev_retry",
                "frozen_post_dev_bugfix_pending_approval",
            }
        ),
        "treatment_identity_matches_freeze": (
            metadata.get("id")
            == freeze.get("treatment", {}).get("kernel_id")
            and notebook_path.stat().st_size
            == freeze.get("treatment", {}).get("notebook_bytes")
            and sha256(notebook_path)
            == freeze.get("treatment", {}).get("notebook_sha256")
        ),
        "control_identity_matches_freeze": (
            parent_metadata.get("id")
            == freeze.get("control", {}).get("kernel_id")
            and (
                parent_path / parent_metadata["code_file"]
            ).stat().st_size
            == freeze.get("control", {}).get("notebook_bytes")
            and sha256(parent_path / parent_metadata["code_file"])
            == freeze.get("control", {}).get("notebook_sha256")
        ),
        "only_title_and_profile_cells_differ": differing == [0, 30],
        "profile_is_single_guard_variable": profile_matches_single_variable,
        "guard_enabled": '"ARC3_NOOP_REPEAT_GUARD": "1"' in candidate_cells[30],
        "repeat_state_guard_disabled": (
            '"ARC3_REPEAT_STATE_GUARD": "0"' in candidate_cells[30]
        ),
        "death_repeat_guard_disabled": (
            '"ARC3_DEATH_REPEAT_GUARD": "0"' in candidate_cells[30]
        ),
        "death_ledger_disabled": (
            '"ARC3_DEATH_LEDGER": "0"' in candidate_cells[30]
        ),
        "guard_source_embedded_once": (
            uncompressed_text.count(
                "b/ARC3-Inference/inference/agent/noop_repeat_guard.py"
            )
            >= 1
            and uncompressed_text.count("class NoopRepeatGuard:") == 1
        ),
        "guard_override_present": (
            "This refusal is not catchable" in uncompressed_text
            and "very next action will override" in uncompressed_text
        ),
        "guard_minimum_level_two": (
            "'ARC3_GUARDS_FROM_LEVEL': 2" in uncompressed_text
        ),
        "guard_behavior": all(behavior.values()),
        "private_kernel": metadata.get("is_private") is True,
        "verified_rtx_image": (
            metadata.get("docker_image") == RTX_DOCKER_IMAGE
        ),
        "rtx_enabled": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "internet_disabled": metadata.get("enable_internet") is False,
        "competition_scope": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "below_upload_limit": notebook_path.stat().st_size < 1_000_000,
        "plan_single_pass": plan.get("passes_per_arm") == 1,
        "plan_guard_contract": (
            plan.get("guard_contract", {}).get(
                "immediate_same_action_reissue_overrides_once"
            )
            is True
            and plan.get("guard_contract", {}).get("death_repeat_guard")
            is False
            and plan.get("guard_contract", {}).get("repeat_state_guard")
            is False
        ),
        "remote_authorization_is_explicit_and_non_scoring": (
            plan.get("authorization", {}).get(
                "competition_submission_authorized"
            )
            is False
            and (
                plan.get("authorization", {}).get(
                    "remote_dev_authorized"
                )
                is False
                or (
                    bool(approval)
                    and approval.get("approval_text")
                    in {
                        "交dev",
                        "修复之后重新推。建议拉下来日志分析一波先",
                        "全部失败，拉取回执，继续改进",
                    }
                    and approval.get("protocol", {}).get(
                        "competition_scoring_authorized"
                    )
                    is False
                    and approval.get("control", {}).get("kernel_id")
                    == parent_metadata.get("id")
                    and approval.get("treatment", {}).get("kernel_id")
                    == metadata.get("id")
                )
            )
        ),
        "no_submission_call": (
            "competition_submit" not in text
            and "submission.csv" not in text
        ),
        "freeze_authorization_matches_plan": (
            freeze.get("authorization", {}).get(
                "kernel_push_authorized"
            )
            == plan.get("authorization", {}).get(
                "kernel_push_authorized"
            )
            and freeze.get("authorization", {}).get(
                "remote_dev_authorized"
            )
            == plan.get("authorization", {}).get(
                "remote_dev_authorized"
            )
            and freeze.get("authorization", {}).get(
                "competition_submission_authorized"
            )
            is False
            and plan.get("authorization", {}).get(
                "competition_submission_authorized"
            )
            is False
        ),
    }
    failed = [name for name, passed in checks.items() if not passed]
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "ok": not failed,
        "failed": failed,
        "candidate": str(output),
        "parent_candidate": str(parent_path),
        "kernel_id": metadata["id"],
        "freeze_manifest": str(ENHANCED_FREEZE),
        "notebook_bytes": notebook_path.stat().st_size,
        "notebook_sha256": sha256(notebook_path),
        "metadata_sha256": sha256(metadata_path),
        "differing_cell_indices": differing,
        "guard_profile": GUARD_PROFILE,
        "guard_behavior": behavior,
        "checks": checks,
        "ready_for_remote_dev": (
            not failed
            and plan.get("authorization", {}).get(
                "remote_dev_authorized"
            )
            is True
        ),
        "remote_dev_blocker": (
            "User approval is required after the local test suite passes."
        ),
        "claim_boundary": (
            "Static and behavior validation only; no model or hidden-score "
            "evidence exists."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-json", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate()
    args.output_json.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
