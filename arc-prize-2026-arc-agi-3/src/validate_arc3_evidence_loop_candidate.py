"""Validate the AGI Boys cache-safe-playbook candidate and control."""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import (
    compress_writefile_cells,
    embedded_file_source,
    sha256,
    source,
)
from src.build_arc3_evidence_loop_candidate import (
    CONTROL_OUTPUT,
    DEV_REQUEST,
    EVIDENCE_LOOP_MODULE,
    EPISODIC_MODULE,
    STAGE0_GATE,
    STAGE0_PLAN,
    REPLAY_AUDIT,
    TREATMENT_OUTPUT,
    build_notebook,
)
from src.build_arc3_memory_candidate import RTX_DOCKER_IMAGE
from src.arc3_evidence_loop import run_self_test


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_AGI_BOYS_CACHE_SAFE_READINESS.json"
)
FREEZE_MANIFEST = ROOT / "research" / "ARC3_CANDIDATE_FREEZE_20261026.json"
AGI_AUDIT = ROOT / "research" / "ARC3_AGI_BOYS_NOTEBOOK_AUDIT.json"
WINNER_REPLAY_AUDIT = ROOT / "research" / "ARC3_WINNER_REPLAY_AUDIT.json"


def _notebook_path(candidate_dir: Path) -> Path:
    metadata = json.loads(
        (candidate_dir / "kernel-metadata.json").read_text(encoding="utf-8")
    )
    return candidate_dir / metadata["code_file"]


def _cell_sources(notebook: dict[str, Any]) -> list[str]:
    return [source(cell) for cell in notebook.get("cells", [])]


def _validate_one(
    candidate_dir: Path,
    role: str,
    freeze_entry: dict[str, Any],
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    notebook_path = _notebook_path(candidate_dir)
    metadata = json.loads(
        (candidate_dir / "kernel-metadata.json").read_text(encoding="utf-8")
    )
    manifest = json.loads(
        (candidate_dir / "candidate_manifest.json").read_text(encoding="utf-8")
    )
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    sources = _cell_sources(notebook)
    text = "\n".join(sources)
    evidence_source, evidence_count = embedded_file_source(
        notebook,
        "/kaggle/arc3_evidence_loop.py",
    )
    episodic_source, episodic_count = embedded_file_source(
        notebook,
        "/kaggle/arc3_episodic_controller.py",
    )
    compile(evidence_source, "<embedded-evidence-loop>", "exec")
    expected_notebook = compress_writefile_cells(build_notebook(role))
    treatment_sources = [
        source(cell) for cell in build_notebook("treatment")["cells"]
    ]
    control_sources = [
        source(cell) for cell in build_notebook("control")["cells"]
    ]
    differing = [
        index
        for index, (left, right) in enumerate(
            zip(treatment_sources, control_sources)
        )
        if left != right
    ]
    stage0_plan = json.loads(STAGE0_PLAN.read_text(encoding="utf-8"))
    checks = {
        "role_matches_directory": (
            manifest.get("role") == role
            and candidate_dir
            == (TREATMENT_OUTPUT if role == "treatment" else CONTROL_OUTPUT)
        ),
        "notebook_matches_generator": notebook == expected_notebook,
        "notebook_hash_matches_manifest": (
            manifest["files"]["notebook"]["sha256"]
            == sha256(notebook_path)
        ),
        "metadata_hash_matches_manifest": (
            manifest["files"]["metadata"]["sha256"]
            == sha256(candidate_dir / "kernel-metadata.json")
        ),
        "metadata_private": metadata.get("is_private") is True,
        "metadata_uses_verified_rtx_image": (
            metadata.get("docker_image") == RTX_DOCKER_IMAGE
        ),
        "metadata_competition": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "kernel_id_matches_freeze": (
            metadata.get("id") == freeze_entry.get("kernel_id")
            and manifest.get("kernel_id") == freeze_entry.get("kernel_id")
        ),
        "notebook_hash_matches_freeze": (
            manifest["files"]["notebook"]["sha256"]
            == freeze_entry.get("notebook_sha256")
            == sha256(notebook_path)
        ),
        "notebook_bytes_match_freeze": (
            notebook_path.stat().st_size
            == freeze_entry.get("notebook_bytes")
            == manifest["upload"]["notebook_bytes"]
        ),
        "profile_matches_freeze": (
            manifest.get("default_profile") == freeze_entry.get("profile")
        ),
        "evidence_module_once": evidence_count == 1,
        "evidence_module_exact": (
            evidence_source
            == EVIDENCE_LOOP_MODULE.read_text(encoding="utf-8")
        ),
        "evidence_module_hash_matches": (
            manifest["files"]["evidence_loop_module"]["sha256"]
            == sha256(EVIDENCE_LOOP_MODULE)
        ),
        "episodic_module_once": episodic_count == 1,
        "episodic_module_exact": (
            episodic_source == EPISODIC_MODULE.read_text(encoding="utf-8")
        ),
        "evidence_loop_installed_in_frontier_cell": (
            "import arc3_evidence_loop as _evidence_loop" in text
            and "_EPISODIC_STATUS = _evidence_loop.install(" in text
        ),
        "server_startup_is_nonblocking": (
            "SERVER_HEALTH monitor active" in text
            and '"ARC3_SERVER_PREBENCH_WAIT_SECONDS", "0"' in text
            and '"server_health.json"' in text
            and "'ARC3_HTTP_RETRY_INITIAL_SECONDS'] = '3300'" in text
            and "'ARC3_HTTP_RETRY_INITIAL_SECONDS': '9000'" in text
            and '"ARC3_DEV_WAIT_FOR_SERVER", "1"' in text
            and "DEV_SERVER_GATE ready after" in text
            and "[KA] keep-alive armed" in text
            and "[GW] start retry installed" in text
            and "timeout_s: float = 3600.0" in text
            and "competition game list failed" in text
            and "'threads': 12" in text
            and text.count("precache_model_thread.start()") == 1
            and 'ARC3_DEV_RUNTIME_MINUTES", "45"' in text
            and "DEADLINE at {int(time.time()-NOTEBOOK_START_TIME)}s"
            not in text
        ),
        "startup_preflight_is_fail_closed": (
            '"startup_preflight.json"' in text
            and "_preflight_indexed_model(" in text
            and "_preflight_shard_sample(" in text
            and '"asset_fingerprint"' in text
            and "startup preflight expected" in text
            and '"ARC3_GPU_READY_TIMEOUT_SECONDS", "120"' in text
            and '"elapsed_seconds"' in text
            and 'STARTUP_PREFLIGHT["status"] = "failed"' in text
            and "target_shards=" in text
            and "draft_shards=" in text
        ),
        "exactly_two_role_cells_differ": (
            len(treatment_sources) == len(control_sources)
            and differing == [0, 30]
            and manifest["difference_contract"][
                "differing_cell_indices"
            ]
            == differing
        ),
        "runtime_cells_identical": (
            manifest["difference_contract"].get("runtime_cells_identical")
            is True
        ),
        "treatment_profile_is_agi_cache": (
            role == "control"
            or (
                manifest.get("default_profile") == "agi_cache"
                and '_profile_os.environ.get("ARC3_COMPOSITE_PROFILE", '
                '"agi_cache")' in text
                and '"ARC3_EPISODIC_MEMORY": "1"' in text
                and '"ARC3_EVIDENCE_LOOP": "1"' in text
                and '"ARC3_EVIDENCE_LOOP_ACTIVE_DELTA": "1"' in text
                and '"ARC3_EVIDENCE_LOOP_ACTIVE_DELTA_CHARS": "420"'
                in text
            )
        ),
        "control_profile_is_agi_control": (
            role == "treatment"
            or (
                manifest.get("default_profile") == "agi_control"
                and '_profile_os.environ.get("ARC3_COMPOSITE_PROFILE", '
                '"agi_control")' in text
                and '"ARC3_EVIDENCE_LOOP": "0"' in text
            )
        ),
        "no_progress_threshold_remains_disabled": (
            '"ARC3_HP_NO_PROGRESS_ACTIONS": "1000000000"' in text
            and '"ARC3_HP_REPEAT_ACTIONS": "0"' in text
        ),
        "context_drain_remains_disabled": (
            '"ARC3_HP_CONTEXT_DRAIN": "0"' in text
        ),
        "optional_aggressive_layers_remain_disabled": all(
            marker in text
            for marker in (
                '"ARC3_PREDICTION_GATE": "0"',
                '"ARC3_EPISTEMIC_CONTROLLER": "0"',
                '"ARC3_GOAL_PREDICATE_VERIFIER": "0"',
            )
        ),
        "self_test_passes": run_self_test()["ok"],
        "stage0_plan_valid": (
            stage0_plan.get("panel") == "dev_default_10"
            and len(stage0_plan.get("panel_games") or []) == 10
            and stage0_plan.get("status")
            in {
                "local_ready_waiting_online_score",
                "stage0_pushed_running",
                "stage0_ready_for_corrected_retry",
                "stage0_corrected_retry_running",
                "stage0_clean_identity_retry_running",
                "clean_identity_retry_cancelled_infrastructure",
                "stage0_retry3_driver_wait_ready",
                "stage0_retry3_driver_wait_running",
                "stage0_retry3_failed_no_gpu_driver",
                "stage0_retry4_explicit_accelerator_ready",
                "stage0_retry4_explicit_accelerator_running",
                "stage0_retry4_failed_no_rtx",
                "stage0_retry5_byod_ready",
                "stage0_retry5_byod_running",
                "stage0_retry5_failed_no_rtx",
                "stage0_retry5_byod_complete_guard_inert",
                "frozen_waiting_user_dev_approval",
            }
            and stage0_plan.get("authorization", {}).get(
                "competition_submission_authorized"
            )
            is False
        ),
        "gate_hash_matches": (
            manifest["files"]["stage0_gate"]["sha256"]
            == sha256(STAGE0_GATE)
        ),
        "operating_consensus_hash_matches": (
            manifest["files"]["operating_consensus"]["sha256"]
            == sha256(
                Path(manifest["files"]["operating_consensus"]["path"])
            )
        ),
        "improvement_record_hash_matches": (
            manifest["files"]["improvement_record"]["sha256"]
            == sha256(
                Path(manifest["files"]["improvement_record"]["path"])
            )
        ),
        "plan_hash_matches": (
            manifest["files"]["stage0_plan"]["sha256"]
            == sha256(STAGE0_PLAN)
        ),
        "plan_kernel_matches_metadata": (
            stage0_plan.get("arms", {})
            .get(role, {})
            .get("kernel")
            == metadata.get("id")
        ),
        "replay_audit_passes": (
            REPLAY_AUDIT.is_file()
            and json.loads(REPLAY_AUDIT.read_text(encoding="utf-8")).get(
                "ok"
            )
            is True
            and manifest["files"]["replay_audit"]["sha256"]
            == sha256(REPLAY_AUDIT)
        ),
        "agi_boys_audit_passes": (
            AGI_AUDIT.is_file()
            and json.loads(AGI_AUDIT.read_text(encoding="utf-8")).get("ok")
            is True
            and manifest["files"]["agi_boys_audit"]["sha256"]
            == sha256(AGI_AUDIT)
        ),
        "winner_replay_technical_audit_passes": (
            WINNER_REPLAY_AUDIT.is_file()
            and json.loads(
                WINNER_REPLAY_AUDIT.read_text(encoding="utf-8")
            ).get("ok")
            is True
            and json.loads(
                WINNER_REPLAY_AUDIT.read_text(encoding="utf-8")
            ).get("eligible_to_integrate")
            is False
            and manifest["files"]["winner_path_replay_audit"]["sha256"]
            == sha256(WINNER_REPLAY_AUDIT)
        ),
        "authorization_matches_approved_scope": (
            isinstance(manifest.get("authorization"), dict)
            and manifest["authorization"].get(
                "competition_submission_authorized"
            )
            is False
            and manifest["authorization"].get(
                "kernel_push_authorized"
            )
            == stage0_plan["authorization"].get(
                "kernel_push_authorized"
            )
            and manifest["authorization"].get(
                "remote_dev_authorized"
            )
            == stage0_plan["authorization"].get(
                "remote_dev_authorized"
            )
        ),
        "dev_request_is_complete": (
            DEV_REQUEST.is_file()
            and "不提交 scoring" in DEV_REQUEST.read_text(encoding="utf-8")
            and manifest["files"]["dev_request"]["sha256"]
            == sha256(DEV_REQUEST)
        ),
        "below_upload_limit": (
            notebook_path.stat().st_size < 1_000_000
            and manifest["upload"]["below_limit"] is True
        ),
        "upload_size_matches": (
            manifest["upload"]["notebook_bytes"]
            == notebook_path.stat().st_size
        ),
        "no_submission_call": not re.search(
            r"competition[_ ]submit|kaggle\s+competitions\s+submit",
            text,
            re.IGNORECASE,
        ),
    }
    failed = [name for name, ok in checks.items() if not ok]
    return {
        "candidate": str(candidate_dir),
        "role": role,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "notebook_sha256": sha256(notebook_path),
        "notebook_bytes": notebook_path.stat().st_size,
        "differing_cell_indices": differing,
    }


def validate(
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    freeze = json.loads(FREEZE_MANIFEST.read_text(encoding="utf-8"))
    frozen_pair = freeze.get("primary_pair", {})
    treatment = _validate_one(
        TREATMENT_OUTPUT,
        "treatment",
        frozen_pair.get("treatment", {}),
    )
    control = _validate_one(
        CONTROL_OUTPUT,
        "control",
        frozen_pair.get("control", {}),
    )
    stage0_authorization = json.loads(
        STAGE0_PLAN.read_text(encoding="utf-8")
    ).get("authorization", {})
    stage0_plan_authorized = (
        stage0_authorization.get("kernel_push_authorized") is True
        and stage0_authorization.get("remote_dev_authorized") is True
        and stage0_authorization.get("competition_submission_authorized")
        is False
    )
    freeze_checks = {
        "freeze_status_allows_authorized_dev": (
            freeze.get("status")
            in {
                "frozen_waiting_user_dev_approval",
                "frozen_authorized_dev_retry",
                "frozen_post_dev_bugfix_pending_approval",
            }
        ),
        "freeze_authorization_is_non_scoring": (
            freeze.get("authorization", {}).get(
                "competition_submission_authorized"
            )
            is False
            and stage0_authorization.get(
                "competition_submission_authorized"
            )
            is False
            and (
                (
                    freeze.get("status")
                    in {
                        "frozen_waiting_user_dev_approval",
                        "frozen_post_dev_bugfix_pending_approval",
                    }
                    and all(
                        value is False
                        for value in freeze.get(
                            "authorization",
                            {},
                        ).values()
                    )
                )
                or (
                    freeze.get("status")
                    == "frozen_authorized_dev_retry"
                    and freeze.get("authorization", {}).get(
                        "kernel_push_authorized"
                    )
                    is True
                    and freeze.get("authorization", {}).get(
                        "remote_dev_authorized"
                    )
                    is True
                )
            )
        ),
        "freeze_remote_state_records_submission": isinstance(
            freeze.get("remote_state", {}).get(
                "competition_submission_after_freeze"
            ),
            bool,
        ),
    }
    local_ready = treatment["ok"] and control["ok"]
    freeze_ready = all(freeze_checks.values())
    freeze_authorized = (
        freeze.get("status") == "frozen_authorized_dev_retry"
        and freeze.get("authorization", {}).get(
            "kernel_push_authorized"
        )
        is True
        and freeze.get("authorization", {}).get(
            "remote_dev_authorized"
        )
        is True
        and freeze.get("authorization", {}).get(
            "competition_submission_authorized"
        )
        is False
    )
    effective_remote_authorized = stage0_plan_authorized or freeze_authorized
    remote_blocker = (
        None
        if effective_remote_authorized
        else "Waiting for explicit user approval before pushing or running dev."
    )
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "treatment": treatment,
        "control": control,
        "freeze_checks": freeze_checks,
        "ok": local_ready and freeze_ready,
        "ready_for_local_replay": local_ready,
        "remote_dev_preflight_ready": local_ready and freeze_ready,
        "ready_for_remote_dev": (
            local_ready
            and freeze_ready
            and effective_remote_authorized
        ),
        "remote_dev_blocker": remote_blocker,
        "remote_dev_status": (
            "Current frozen treatment/control pair is local-only; "
            "no kernel push or dev run is authorized."
            if not effective_remote_authorized
            else "Explicit user approval recorded; remote actions remain manual."
        ),
        "claim_boundary": (
            "Static/local candidate incubation over the public AGI Boys v83 "
            "harness. Cache-safe playbook checks are not hidden-score evidence."
        ),
    }
    destination = output or DEFAULT_OUTPUT
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
