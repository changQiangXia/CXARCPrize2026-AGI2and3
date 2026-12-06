"""Static validation for the stacked operator and scheduler candidate."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CANDIDATE = (
    ROOT / "kaggle_kernels" / "candidate_duck_memory_scheduler_stack"
)
NOTEBOOK_NAME = "candidate_duck_memory_scheduler_stack.ipynb"
PROBE_MODULE = ROOT / "src" / "arc3_operator_stack_probe.py"
EVIDENCE_MODULE = ROOT / "src" / "arc3_state_evidence_v2.py"
BASE_EVIDENCE_MODULE = ROOT / "src" / "arc3_state_evidence.py"
PRIORITY_MODULE = ROOT / "src" / "arc3_level1_priority.py"
TRIGGER_AUDIT = ROOT / "research" / "ARC3_HYPOTHESIS_PROBE_TRIGGER_AUDIT.json"
EARLY_FORK_AUDIT = ROOT / "research" / "ARC3_EARLY_FORK_OPERATOR_AUDIT.json"
MIXED_ROUTE_AUDIT = ROOT / "research" / "ARC3_MIXED_ROUTE_MODALITY_AUDIT.json"
SKYFALL_V2_AUDIT = (
    ROOT / "research" / "SKYFALL_OPERATOR_COUNTERFACTUAL_V2.json"
)
EVIDENCE_AUDIT = ROOT / "research" / "ARC3_STATE_EVIDENCE_AUDIT_20261024.json"
RANKING_AUDIT = ROOT / "research" / "ARC3_OPTIMAL_ROUTE_RANKING_AUDIT.json"
CLICK_AUDIT = ROOT / "research" / "ARC3_CLICK_OPERATOR_AUDIT.json"
MIXED_CLICK_AUDIT = (
    ROOT / "research" / "ARC3_CLICK_OPERATOR_MIXED_AUDIT.json"
)
CLICK_RANKER_AUDIT = ROOT / "research" / "ARC3_CLICK_RANKER_AUDIT.json"
DUCK_AGENT = (
    ROOT
    / "research"
    / "work"
    / "dprime-base"
    / "ARC3-Inference"
    / "inference"
    / "agent"
    / "tool_agent.py"
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


def class_methods(path: Path, class_name: str) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            return {
                child.name
                for child in node.body
                if isinstance(
                    child,
                    (ast.FunctionDef, ast.AsyncFunctionDef),
                )
            }
    raise ValueError(f"class {class_name!r} not found in {path}")


def validate(candidate: Path) -> dict:
    candidate = candidate.resolve()
    notebook_path = candidate / NOTEBOOK_NAME
    metadata_path = candidate / "kernel-metadata.json"
    manifest_path = candidate / "candidate_manifest.json"
    required = [
        notebook_path,
        metadata_path,
        manifest_path,
        PROBE_MODULE,
        EVIDENCE_MODULE,
        PRIORITY_MODULE,
        TRIGGER_AUDIT,
        EARLY_FORK_AUDIT,
        MIXED_ROUTE_AUDIT,
        SKYFALL_V2_AUDIT,
        EVIDENCE_AUDIT,
        RANKING_AUDIT,
        CLICK_AUDIT,
        MIXED_CLICK_AUDIT,
        CLICK_RANKER_AUDIT,
        DUCK_AGENT,
    ]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError("missing required files: " + ", ".join(missing))

    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    audit = json.loads(TRIGGER_AUDIT.read_text(encoding="utf-8"))
    early_fork_audit = json.loads(
        EARLY_FORK_AUDIT.read_text(encoding="utf-8")
    )
    mixed_route_audit = json.loads(
        MIXED_ROUTE_AUDIT.read_text(encoding="utf-8")
    )
    skyfall_v2_audit = json.loads(
        SKYFALL_V2_AUDIT.read_text(encoding="utf-8")
    )
    ranking_audit = json.loads(RANKING_AUDIT.read_text(encoding="utf-8"))
    click_audit = json.loads(CLICK_AUDIT.read_text(encoding="utf-8"))
    mixed_click_audit = json.loads(
        MIXED_CLICK_AUDIT.read_text(encoding="utf-8")
    )
    click_ranker_audit = json.loads(
        CLICK_RANKER_AUDIT.read_text(encoding="utf-8")
    )
    cells = notebook.get("cells", [])
    all_source = "\n".join(source(cell) for cell in cells)
    module_cells = [
        source(cell)
        for cell in cells
        if source(cell).startswith(
            "%%writefile /kaggle/arc3_hypothesis_probe.py\n"
        )
    ]
    module_matches = (
        len(module_cells) == 1
        and module_cells[0].split("\n", 1)[1]
        == PROBE_MODULE.read_text(encoding="utf-8")
    )
    evidence_module_cells = [
        source(cell)
        for cell in cells
        if source(cell).startswith(
            "%%writefile /kaggle/arc3_state_evidence.py\n"
        )
    ]
    evidence_module_matches = (
        len(evidence_module_cells) == 1
        and evidence_module_cells[0].split("\n", 1)[1]
        == EVIDENCE_MODULE.read_text(encoding="utf-8")
    )
    priority_module_cells = [
        source(cell)
        for cell in cells
        if source(cell).startswith(
            "%%writefile /kaggle/arc3_level1_priority.py\n"
        )
    ]
    priority_module_matches = (
        len(priority_module_cells) == 1
        and priority_module_cells[0].split("\n", 1)[1]
        == PRIORITY_MODULE.read_text(encoding="utf-8")
    )
    methods = class_methods(DUCK_AGENT, "ToolAgent")
    required_hooks = {
        "analyze",
        "_build_user_prompt",
        "_ensure_session",
        "_note_history_evicted",
        "_normalize_python_actions",
    }
    threshold_rows = {
        int(row["threshold_actions"]): row
        for row in audit.get("thresholds", [])
    }
    threshold_50 = threshold_rows.get(50, {})
    checks = {
        "private_kernel": metadata.get("is_private") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "rtx_pro_6000": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "correct_competition": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "correct_code_file": metadata.get("code_file") == NOTEBOOK_NAME,
        "no_competition_submit_call": not re.search(
            r"competitions?\s+submit|kaggle\s+competitions",
            all_source,
            re.IGNORECASE,
        ),
        "memory_base_present": (
            "%%writefile /kaggle/arc3_solved_level_memory.py" in all_source
            and "install_solved_level_memory(" in all_source
        ),
        "probe_module_embedded_exactly": module_matches,
        "probe_activation_present": (
            "install_hypothesis_probe(" in all_source
            and "HYPOTHESIS_PROBE_STATUS" in all_source
        ),
        "probe_treatment_default": (
            'os.environ.setdefault("ARC3_HYPOTHESIS_PROBE", "1")'
            in all_source
        ),
        "probe_control_switch_documented": (
            manifest.get("control_switch")
            == "ARC3_HYPOTHESIS_PROBE=0"
        ),
        "probe_strict_install": "strict=True" in all_source,
        "probe_status_artifact": (
            "/kaggle/working/hypothesis_probe_install_status.json"
            in all_source
        ),
        "probe_per_game_metrics_dir": (
            "/kaggle/working/hypothesis_probe_metrics" in all_source
        ),
        "priority_module_embedded_exactly": priority_module_matches,
        "priority_floor_activation_present": (
            "install_level1_priority_floor(" in all_source
            and "LEVEL1_PRIORITY_STATUS" in all_source
        ),
        "priority_floor_status_artifact": (
            "/kaggle/working/level1_priority_status.json" in all_source
        ),
        "priority_floor_enabled": manifest.get(
            "trigger_policy", {}
        ).get("level1_priority_floor")
        is True,
        "priority_floor_bounds": (
            manifest.get("trigger_policy", {}).get(
                "level1_priority_value"
            )
            == 250
            and manifest.get("trigger_policy", {}).get(
                "level1_priority_actions"
            )
            == 75
        ),
        "priority_floor_matched_controls_documented": (
            manifest.get("matched_scheduler_control")
            == "ARC3_LEVEL1_PRIORITY_FLOOR=0"
            and manifest.get("matched_scheduler_treatment")
            == "ARC3_LEVEL1_PRIORITY_FLOOR=1"
        ),
        "early_fork_trigger_present": (
            'reason = "early_fork"' in all_source
            and "early_fork_done_this_level" in all_source
        ),
        "early_fork_retry_present": (
            'reason = "early_fork_retry"' in all_source
            and "early_fork_retry_pending" in all_source
        ),
        "early_fork_enabled": manifest.get(
            "trigger_policy", {}
        ).get("early_fork")
        is True,
        "early_fork_after_four_actions": manifest.get(
            "trigger_policy", {}
        ).get("early_fork_actions")
        == 4,
        "early_fork_level_one_only": manifest.get(
            "trigger_policy", {}
        ).get("early_fork_scope")
        == "level_1_only",
        "early_fork_retry_enabled": manifest.get(
            "trigger_policy", {}
        ).get("early_fork_retry_after_failure")
        is True,
        "early_fork_matched_control_documented": manifest.get(
            "matched_fork_control"
        )
        == "ARC3_HP_EARLY_FORK=0",
        "early_fork_matched_treatment_documented": manifest.get(
            "matched_fork_treatment"
        )
        == "ARC3_HP_EARLY_FORK=1",
        "early_fork_transition_evidence_present": (
            "EARLY GOAL FORK" in all_source
            or "earliest point" in all_source
        ),
        "early_fork_retry_hud_noop_guard": (
            'effect in {"noop", "border_only"}' in all_source
        ),
        "early_fork_audit_recorded": manifest.get("source_audit")
        == "research/ARC3_MIXED_ROUTE_MODALITY_AUDIT.md",
        "early_fork_audit_offsets_supported": (
            early_fork_audit.get("summary", {})
            .get("offset_4_rank1_state_rate", 0.0)
            > early_fork_audit.get("summary", {})
            .get("offset_4_current_rank1_state_rate", 1.0)
            and early_fork_audit.get("summary", {})
            .get("offset_8_rank1_state_rate", 0.0)
            > early_fork_audit.get("summary", {})
            .get("offset_8_current_rank1_state_rate", 1.0)
        ),
        "mixed_click_with_controls_enabled": manifest.get(
            "trigger_policy", {}
        ).get("mixed_control_click_exposure")
        is True,
        "mixed_click_control_switch_present": (
            "expose_click_with_controls" in all_source
            and '"ARC3_HP_MIXED_CLICK"' in all_source
            and "mixed_click_with_controls" in all_source
        ),
        "mixed_click_matched_controls_documented": (
            manifest.get("matched_mixed_click_control")
            == "ARC3_HP_MIXED_CLICK=0"
            and manifest.get("matched_mixed_click_treatment")
            == "ARC3_HP_MIXED_CLICK=1"
        ),
        "mixed_click_exposure_capped": (
            manifest.get("trigger_policy", {}).get("mixed_control_count")
            == 2
            and manifest.get("trigger_policy", {}).get("mixed_click_count")
            == 1
            and manifest.get("trigger_policy", {}).get(
                "second_click_deployed"
            )
            is False
        ),
        "mixed_click_priority_present": (
            "persist last click coordinate" in all_source
            and "nearest gameplay change" in all_source
        ),
        "mixed_route_audit_hash_matches": (
            mixed_route_audit.get("state_evidence_v2_sha256")
            == sha256(EVIDENCE_MODULE)
        ),
        "mixed_route_audit_positive": (
            float(
                mixed_route_audit.get("summary", {}).get(
                    "v2_any_delta_vs_v1",
                    0.0,
                )
            )
            > 0.0
            and float(
                mixed_route_audit.get("summary", {}).get(
                    "any_state_delta_game_bootstrap_lower",
                    0.0,
                )
            )
            > 0.0
        ),
        "mixed_route_audit_zero_click_errors": (
            int(
                mixed_route_audit.get("summary", {}).get(
                    "click_errors",
                    1,
                )
            )
            == 0
        ),
        "skyfall_v2_audit_recorded": manifest.get(
            "skyfall_operator_audit"
        )
        == "research/SKYFALL_OPERATOR_COUNTERFACTUAL_V2.md",
        "skyfall_v2_audit_hash_matches": (
            skyfall_v2_audit.get("state_evidence_v2_sha256")
            == sha256(EVIDENCE_MODULE)
        ),
        "skyfall_v2_no_canonical_regression": (
            int(
                skyfall_v2_audit.get("summary", {}).get(
                    "probe_advances_canonical",
                    0,
                )
            )
            >= 48
            and int(
                skyfall_v2_audit.get("summary", {}).get(
                    "rank1_probe_advances_canonical",
                    0,
                )
            )
            >= 45
        ),
        "skyfall_v2_zero_probe_errors": (
            int(
                skyfall_v2_audit.get("summary", {}).get(
                    "probe_errors",
                    1,
                )
            )
            == 0
        ),
        "one_action_constraint_present": (
            "decision-reset checkpoint permits exactly one environment action"
            in all_source
        ),
        "checkpoint_carryover_present": (
            "Previous checkpoint record from this level" in all_source
            and "capture_checkpoint_text" in all_source
            and "carry_prompts_injected" in all_source
        ),
        "checkpoint_carryover_enabled": manifest.get(
            "trigger_policy", {}
        ).get("carry_checkpoint")
        is True,
        "state_evidence_module_embedded": evidence_module_matches,
        "state_evidence_activation_present": (
            "frame_loader=_hp_load_state" in all_source
            and "Code-derived visible evidence" in all_source
        ),
        "action_effect_compiler_present": (
            "summarize_action_effects(" in all_source
            and "Action-effect operator" in all_source
        ),
        "action_effect_compiler_enabled": manifest.get(
            "trigger_policy", {}
        ).get("action_effect_compiler")
        is True,
        "inverse_control_inference_present": (
            "inferred_controls" in all_source
            and "Inferred inverse controls" in all_source
        ),
        "inverse_control_inference_enabled": manifest.get(
            "trigger_policy", {}
        ).get("inverse_control_inference")
        is True,
        "control_first_modality_present": (
            "Primary probes (not commands): controls" in all_source
        ),
        "control_first_modality_enabled": manifest.get(
            "trigger_policy", {}
        ).get("control_first_modality")
        is True,
        "probe_modality_arbitration_present": (
            "arbitrate_probe_modalities(" in all_source
        ),
        "probe_exposure_capped": (
            manifest.get("trigger_policy", {}).get("max_control_probes") == 2
            and manifest.get("trigger_policy", {}).get("max_click_probes") == 1
        ),
        "click_operator_present": (
            "repeat click target" in all_source
            and "coordinate_probe_reasons" in all_source
            and "shape_hash" in all_source
            and "_border_hud_component" in all_source
        ),
        "click_operator_telemetry_present": (
            "click_continuations_exposed" in all_source
            and "click_continuation_effective" in all_source
        ),
        "mixed_modality_interact_guard_present": (
            '"INTERACT" not in' in all_source
            and '"valid_actions": normalized_valid' in all_source
        ),
        "probe_priority_state_conditioned": (
            manifest.get("trigger_policy", {})
            .get("probe_priority", [""])[0]
            == "continue stable control unless cycle/HUD/noop"
        ),
        "ranking_audit_recorded": manifest.get("ranking_audit")
        == "research/ARC3_OPTIMAL_ROUTE_RANKING_AUDIT.md",
        "ranking_audit_positive": (
            float(
                ranking_audit.get("summary", {})
                .get("paired_vs_current", {})
                .get("conditional_noop", {})
                .get("rank1_state_game_bootstrap_lower", 0.0)
            )
            > 0.0
        ),
        "ranking_audit_state_hash_matches": (
            ranking_audit.get("state_evidence_sha256")
            == sha256(BASE_EVIDENCE_MODULE)
        ),
        "click_operator_enabled": manifest.get(
            "trigger_policy", {}
        ).get("click_operator")
        == "non-HUD components with spatial-repeat continuation",
        "click_operator_border_hud_filter_enabled": manifest.get(
            "trigger_policy", {}
        ).get("exclude_border_hud_components")
        is True,
        "click_operator_compact_border_allowed": manifest.get(
            "trigger_policy", {}
        ).get("allow_compact_border_objects")
        is True,
        "click_operator_audit_recorded": manifest.get(
            "click_operator_audit"
        )
        == "research/ARC3_CLICK_OPERATOR_AUDIT.md",
        "click_operator_audit_positive": (
            float(
                click_audit.get("summary", {})
                .get("strategies", {})
                .get("repeat_radius_16", {})
                .get("paired_game_bootstrap_lower", 0.0)
            )
            > 0.0
        ),
        "click_operator_audit_state_hash_matches": (
            click_audit.get("state_evidence_sha256")
            == sha256(BASE_EVIDENCE_MODULE)
        ),
        "mixed_modality_enabled": manifest.get(
            "trigger_policy", {}
        ).get("last_click_modality_priority")
        == (
            "repeat or unique same-shape successor only when INTERACT is "
            "unavailable and state is safe"
        ),
        "unique_same_shape_successor_enabled": manifest.get(
            "trigger_policy", {}
        ).get("unique_same_shape_successor")
        is True,
        "unique_same_shape_successor_present": (
            "unique same-shape successor" in all_source
        ),
        "mixed_modality_audit_recorded": manifest.get(
            "mixed_modality_audit"
        )
        == "research/ARC3_CLICK_OPERATOR_MIXED_AUDIT.md",
        "mixed_modality_audit_state_hash_matches": (
            mixed_click_audit.get("state_evidence_sha256")
            == sha256(BASE_EVIDENCE_MODULE)
        ),
        "mixed_modality_audit_no_current_regression": (
            int(
                mixed_click_audit.get("summary", {})
                .get("strategies", {})
                .get("shape_nearest_count1", {})
                .get("vs_repeat_16_game_losses", 1)
            )
            == 0
            and int(
                mixed_click_audit.get("summary", {})
                .get("strategies", {})
                .get("shape_nearest_count1", {})
                .get("state_hits", 0)
            )
            > int(
                mixed_click_audit.get("summary", {})
                .get("strategies", {})
                .get("repeat_radius_16", {})
                .get("state_hits", 0)
            )
        ),
        "click_ranker_audit_recorded": manifest.get(
            "click_ranker_audit"
        )
        == "research/ARC3_CLICK_RANKER_AUDIT.md",
        "click_ranker_audit_state_hash_matches": (
            click_ranker_audit.get("state_evidence_sha256")
            == sha256(BASE_EVIDENCE_MODULE)
        ),
        "learned_click_ranker_rejected": (
            float(
                click_ranker_audit.get("summary", {})
                .get("model_top1", {})
                .get("rate", 1.0)
            )
            < float(
                click_ranker_audit.get("summary", {})
                .get("production_fallback", {})
                .get("rate", 0.0)
            )
        ),
        "probe_outcome_feedback_present": (
            "record_probe_observation(" in all_source
            and "Last probe result:" in all_source
        ),
        "probe_outcome_feedback_enabled": manifest.get(
            "trigger_policy", {}
        ).get("probe_feedback")
        is True,
        "state_evidence_enabled": manifest.get(
            "trigger_policy", {}
        ).get("evidence")
        is True,
        "repeat_guard_present": (
            "repeat_guard_armed" in all_source
            and "call the identical action again to override" in all_source
        ),
        "repeat_guard_enabled": manifest.get(
            "trigger_policy", {}
        ).get("repeat_guard")
        is True,
        "context_drain_trigger_present": (
            'reason = "context_drain"' in all_source
        ),
        "no_progress_trigger_present": (
            'reason = "no_progress"' in all_source
        ),
        "persistent_cycle_trigger_present": (
            'reason = "cycle"' in all_source
            and "detect_interior_cycle_period(" in all_source
        ),
        "persistent_cycle_trigger_enabled": manifest.get(
            "trigger_policy", {}
        ).get("persistent_cycle")
        is True,
        "required_tool_agent_hooks_exist": required_hooks.issubset(methods),
        "trigger_audit_present": bool(threshold_50),
        "trigger_audit_mostly_incomplete": (
            float(threshold_50.get("incomplete_share", 0.0)) >= 0.8
        ),
        "trigger_audit_low_frequency": (
            float(threshold_50.get("trigger_rate_per_run", 99.0)) <= 1.1
        ),
        "active_streams_10": "'ARC3_MAX_ACTIVE_STREAMS': 10"
        in all_source,
        "no_dprime_override": "replace the slot priority" not in all_source,
        "no_rejected_stagnation_patch": (
            "stagnation_batch_guard.patch" not in all_source
        ),
        "probe_source_hash_matches": manifest.get("files", {})
        .get("hypothesis_probe_module", {})
        .get("sha256")
        == sha256(PROBE_MODULE),
        "state_evidence_source_hash_matches": manifest.get("files", {})
        .get("state_evidence_module", {})
        .get("sha256")
        == sha256(EVIDENCE_MODULE),
        "priority_module_hash_matches": manifest.get("files", {})
        .get("scheduler_module", {})
        .get("sha256")
        == sha256(PRIORITY_MODULE),
        "early_fork_audit_hash_matches": manifest.get("files", {})
        .get("early_fork_audit", {})
        .get("sha256")
        == sha256(EARLY_FORK_AUDIT),
        "notebook_hash_matches": manifest.get("files", {})
        .get("notebook", {})
        .get("sha256")
        == sha256(notebook_path),
        "metadata_hash_matches": manifest.get("files", {})
        .get("metadata", {})
        .get("sha256")
        == sha256(metadata_path),
        "source_audit_recorded": manifest.get("source_audit")
        == "research/ARC3_MIXED_ROUTE_MODALITY_AUDIT.md",
        "evidence_audit_recorded": manifest.get("evidence_audit")
        == "research/ARC3_STATE_EVIDENCE_AUDIT_20261024.md",
        "no_credentials": not re.search(
            r"(?:KAGGLE_KEY|KAGGLE_API_TOKEN|api[_-]?key)"
            r"\s*[:=]\s*['\"][^'\"]+['\"]",
            all_source,
            re.IGNORECASE,
        ),
    }
    failed = [name for name, passed in checks.items() if not passed]
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(candidate),
        "mechanism": manifest.get("mechanism"),
        "control_switch": manifest.get("control_switch"),
        "candidate_switch": manifest.get("candidate_switch"),
        "files": {
            "notebook": {
                "path": str(notebook_path),
                "sha256": sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path),
                "sha256": sha256(metadata_path),
            },
            "hypothesis_probe_module": {
                "path": str(PROBE_MODULE),
                "sha256": sha256(PROBE_MODULE),
            },
            "state_evidence_module": {
                "path": str(EVIDENCE_MODULE),
                "sha256": sha256(EVIDENCE_MODULE),
            },
            "priority_module": {
                "path": str(PRIORITY_MODULE),
                "sha256": sha256(PRIORITY_MODULE),
            },
            "trigger_audit": {
                "path": str(TRIGGER_AUDIT),
                "sha256": sha256(TRIGGER_AUDIT),
            },
            "state_evidence_audit": {
                "path": str(EVIDENCE_AUDIT),
                "sha256": sha256(EVIDENCE_AUDIT),
            },
            "early_fork_audit": {
                "path": str(EARLY_FORK_AUDIT),
                "sha256": sha256(EARLY_FORK_AUDIT),
            },
            "mixed_route_audit": {
                "path": str(MIXED_ROUTE_AUDIT),
                "sha256": sha256(MIXED_ROUTE_AUDIT),
            },
            "skyfall_v2_audit": {
                "path": str(SKYFALL_V2_AUDIT),
                "sha256": sha256(SKYFALL_V2_AUDIT),
            },
        },
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_local_ab": not failed,
        "ready_for_remote_dev": False,
        "remote_dev_blocker": (
            "The exact production model pair and enough matched public-game "
            "passes have not been run."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, default=DEFAULT_CANDIDATE)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = validate(args.candidate)
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
