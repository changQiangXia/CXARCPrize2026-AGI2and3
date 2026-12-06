"""Validate the fail-open, risk-reduced ARC3 composite candidate."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import (
    NOTEBOOK_NAME,
    embedded_file_source,
    sha256,
    source,
)
from src.build_arc3_nonregressive_candidate import (
    CIRCUIT_MODULE,
    OUTPUT_DIR,
    TOOL_RISK_MODULE,
    beta_patched_runtime_source,
    calibrated_tool_limits,
    posterior_patched_memory_source,
)
from src.validate_arc3_composite_candidate import (
    validate as validate_composite,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CANDIDATE = OUTPUT_DIR
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_NONREGRESSIVE_CANDIDATE_READINESS.json"
)
BASE_OUTPUT = (
    ROOT
    / "research"
    / "ARC3_NONREGRESSIVE_BASE_COMPOSITE_VALIDATION.json"
)


def _cell_sources(notebook: dict[str, Any]) -> list[str]:
    return [source(cell) for cell in notebook.get("cells", [])]


def validate(
    candidate_dir: Path = DEFAULT_CANDIDATE,
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    notebook_path = candidate_dir / NOTEBOOK_NAME
    manifest_path = candidate_dir / "candidate_manifest.json"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    sources = _cell_sources(notebook)
    notebook_text = "\n".join(sources)
    memory_source, memory_source_count = embedded_file_source(
        notebook,
        "/kaggle/arc3_solved_level_memory.py",
    )
    retry_source, retry_source_count = embedded_file_source(
        notebook,
        "/kaggle/arc3_hypothesis_probe.py",
    )

    profile_cells = [
        text for text in sources if "ARC3_COMPOSITE_PROFILE_STATUS" in text
    ]
    profile_text = profile_cells[0] if len(profile_cells) == 1 else ""
    hypothesis_cells = [
        text for text in sources if "HYPOTHESIS_PROBE_STATUS" in text
    ]
    hypothesis_text = (
        hypothesis_cells[0] if len(hypothesis_cells) == 1 else ""
    )
    frontier_cells = [
        text
        for text in sources
        if "ARC3_FRONTIER_CONTROLLER_STATUS" in text
    ]
    frontier_text = frontier_cells[0] if len(frontier_cells) == 1 else ""
    epistemic_cells = [
        text
        for text in sources
        if "ARC3_EPISTEMIC_CONTROLLER_STATUS" in text
    ]
    epistemic_text = (
        epistemic_cells[0] if len(epistemic_cells) == 1 else ""
    )
    goal_cells = [
        text
        for text in sources
        if "GOAL_PREDICATE_VERIFIER_STATUS" in text
    ]
    goal_text = goal_cells[0] if len(goal_cells) == 1 else ""
    circuit_marker = "%%writefile /kaggle/arc3_composite_circuit_breaker.py\n"
    circuit_cells = [
        text for text in sources if text.startswith(circuit_marker)
    ]
    circuit_source = (
        circuit_cells[0][len(circuit_marker) :]
        if len(circuit_cells) == 1
        else ""
    )
    capture_cells = [
        (index, text)
        for index, text in enumerate(sources)
        if "_CB_BASE_METHODS = _cb.capture_methods(" in text
    ]
    breaker_cells = [
        (index, text)
        for index, text in enumerate(sources)
        if "ARC3_COMPOSITE_CIRCUIT_BREAKER_STATUS" in text
    ]
    capture_index = capture_cells[0][0] if len(capture_cells) == 1 else -1
    breaker_index = breaker_cells[0][0] if len(breaker_cells) == 1 else -1
    breaker_text = breaker_cells[0][1] if len(breaker_cells) == 1 else ""
    hypothesis_index = next(
        (
            index
            for index, text in enumerate(sources)
            if "HYPOTHESIS_PROBE_STATUS" in text
        ),
        -1,
    )
    goal_index = next(
        (
            index
            for index, text in enumerate(sources)
            if "GOAL_PREDICATE_VERIFIER_STATUS" in text
        ),
        -1,
    )
    tool_risk_source, tool_risk_count = embedded_file_source(
        notebook,
        "/kaggle/arc3_tool_risk_control.py",
    )
    tool_risk_activation_cells = [
        (index, text)
        for index, text in enumerate(sources)
        if "ARC3_TOOL_RISK_CONTROL_STATUS" in text
    ]
    tool_risk_activation_index = (
        tool_risk_activation_cells[0][0]
        if len(tool_risk_activation_cells) == 1
        else -1
    )
    tool_risk_activation = (
        tool_risk_activation_cells[0][1]
        if len(tool_risk_activation_cells) == 1
        else ""
    )
    stage0_plan = json.loads(
        (
            ROOT
            / "research"
            / "experiments"
            / "plans"
            / "composite_safe_noprog_stage0.json"
        ).read_text(encoding="utf-8")
    )

    checks = {
        "profile_activation_once": len(profile_cells) == 1,
        "default_profile_is_safe": (
            'environ.get("ARC3_COMPOSITE_PROFILE", "safe")'
            in profile_text
        ),
        "profiles_are_bounded": (
            '_PROFILE not in {"v3", "safe", "merged", "full"}'
            in profile_text
        ),
        "v3_profile_disables_top3": (
            '"ARC3_SLM_ACTION_PRIOR": "0"' in profile_text
        ),
        "v3_profile_disables_probe": (
            '"ARC3_HYPOTHESIS_PROBE": "0"' in profile_text
        ),
        "safe_profile_disables_early_fork": (
            '"ARC3_HP_EARLY_FORK": "0"' in profile_text
        ),
        "safe_profile_disables_prediction_gate": (
            '"ARC3_PREDICTION_GATE": "0"' in profile_text
        ),
        "safe_profile_disables_epistemic": (
            '"ARC3_EPISTEMIC_CONTROLLER": "0"' in profile_text
        ),
        "safe_profile_disables_goal_verifier": (
            '"ARC3_GOAL_PREDICATE_VERIFIER": "0"' in profile_text
        ),
        "safe_profile_disables_episodic_memory": (
            '"ARC3_EPISODIC_MEMORY": "0"' in profile_text
        ),
        "safe_profile_disables_context_checkpoints": (
            '"ARC3_HP_CONTEXT_DRAIN": "0"' in profile_text
        ),
        "safe_profile_disables_generic_no_progress_probe": (
            '"ARC3_HP_NO_PROGRESS_ACTIONS": "1000000000"'
            in profile_text
            and '"ARC3_HP_REPEAT_ACTIONS": "0"' in profile_text
        ),
        "safe_profile_uses_rule_only_memory": (
            '"ARC3_SLM_MAX_ACTIONS": "0"' in profile_text
            and '"ARC3_SLM_REASONING_CHARS": "0"' in profile_text
        ),
        "safe_profile_retains_retry": (
            '"ARC3_HP_LEVEL1_RETRY": "1"' in profile_text
        ),
        "safe_profile_uses_retry_170": (
            '"ARC3_HP_LEVEL1_RETRY_ACTIONS": "170"' in profile_text
        ),
        "safe_profile_enables_staged_retry": (
            '"ARC3_HP_LEVEL1_RETRY_STAGED": "1"' in profile_text
            and '"ARC3_HP_LEVEL1_RETRY_EARLY_ACTIONS": "120"'
            in profile_text
            and '"ARC3_HP_LEVEL1_RETRY_STAGNATION_THRESHOLD": "0.25"'
            in profile_text
            and '"ARC3_HP_LEVEL1_RETRY_STAGNATION_WINDOW": "20"'
            in profile_text
        ),
        "full_and_v3_disable_staged_retry": (
            profile_text.count(
                '"ARC3_HP_LEVEL1_RETRY_STAGED": "0"'
            )
            == 2
        ),
        "full_profile_keeps_retry_140": (
            '"ARC3_HP_LEVEL1_RETRY_ACTIONS": "140"' in profile_text
        ),
        "safe_profile_retains_phase_guard": (
            '"ARC3_PHASE_FAILURE_GUARD": "1"' in profile_text
        ),
        "safe_profile_uses_posterior_gate": (
            '"ARC3_SLM_ACTION_PRIOR_MIN_TOP3_MASS": "0.8"'
            in profile_text
        ),
        "safe_profile_uses_success_ucb": (
            '"ARC3_SLM_ACTION_PRIOR_RANKER": "bayesian_ucb"'
            in profile_text
        ),
        "merged_profile_is_explicit_opt_in": (
            'elif _PROFILE == "merged":' in profile_text
            and '"ARC3_HP_EARLY_FORK": "1"' in profile_text
            and '"ARC3_PREDICTION_GATE": "1"' in profile_text
            and '"ARC3_EPISTEMIC_CONTROLLER": "1"' in profile_text
            and '"ARC3_GOAL_PREDICATE_VERIFIER": "1"' in profile_text
            and '"ARC3_EPISTEMIC_EFFECT_MODEL": "0"' in profile_text
            and '"ARC3_EPISTEMIC_CLICK_MODEL": "0"' in profile_text
        ),
        "full_and_v3_preserve_frequency_ranker": (
            profile_text.count(
                '"ARC3_SLM_ACTION_PRIOR_RANKER": "frequency"'
            )
            == 2
        ),
        "success_ucb_evidence_is_captured": (
            memory_source_count == 1
            and "def level_action_effects(" in memory_source
            and '"prior_action_effects"' in memory_source
            and "0.5 * math.sqrt(variance)" in memory_source
        ),
        "success_ucb_manifest_audit_matches": (
            manifest["posterior_gate"].get("ranker_audit")
            == "research/ARC3_TOP3_SUCCESS_UCB_AUDIT.json"
            and manifest["files"]["top3_success_ucb_audit"]["sha256"]
            == sha256(
                ROOT / "research" / "ARC3_TOP3_SUCCESS_UCB_AUDIT.json"
            )
        ),
        "full_and_v3_disable_posterior_gate": (
            profile_text.count(
                '"ARC3_SLM_ACTION_PRIOR_MIN_TOP3_MASS": "0.0"'
            )
            == 2
        ),
        "safe_profile_requires_two_failures": (
            '"ARC3_PHASE_FAILURE_MIN_SUPPORT": "2"' in profile_text
        ),
        "safe_profile_uses_beta_success_bound": (
            '"ARC3_PHASE_FAILURE_MAX_SUCCESS_PROBABILITY": "0.2"'
            in profile_text
        ),
        "full_and_v3_disable_beta_gate": (
            profile_text.count(
                '"ARC3_PHASE_FAILURE_MIN_SUPPORT": "1"'
            )
            == 2
            and profile_text.count(
                '"ARC3_PHASE_FAILURE_MAX_SUCCESS_PROBABILITY": "1.0"'
            )
            == 2
        ),
        "v3_profile_disables_tool_risk_control": (
            '"ARC3_TOOL_RISK_CONTROL": "0"' in profile_text
        ),
        "safe_merged_full_enable_tool_risk_control": (
            profile_text.count('"ARC3_TOOL_RISK_CONTROL": "1"') == 3
        ),
        "profile_declares_drift_monitor": (
            profile_text.count(
                '"ARC3_TOOL_RISK_DRIFT_FRACTION": "0.8"'
            )
            == 4
            and profile_text.count(
                '"ARC3_TOOL_RISK_DRIFT_MIN_CALLS": "5"'
            )
            == 4
        ),
        "profile_declares_bounded_drift_recovery": (
            profile_text.count(
                '"ARC3_TOOL_RISK_DRIFT_COOLDOWN_SECONDS": "120"'
            )
            == 4
            and profile_text.count(
                '"ARC3_TOOL_RISK_DRIFT_MAX_COOLDOWN_SECONDS": "600"'
            )
            == 4
        ),
        "profile_status_artifact": (
            "composite_profile_status.json" in profile_text
        ),
        "hypothesis_activation_once": len(hypothesis_cells) == 1,
        "hypothesis_fail_open": (
            "strict=False" in hypothesis_text
            and "hypothesis probe inactive; continuing" in hypothesis_text
            and "raise RuntimeError" not in hypothesis_text
        ),
        "frontier_activation_once": len(frontier_cells) == 1,
        "frontier_fail_open": (
            frontier_text.count("strict=False") == 2
            and "prediction gate inactive; continuing" in frontier_text
            and "episodic controller inactive; continuing" in frontier_text
            and "runtime postprocess inactive; continuing" in frontier_text
            and "raise RuntimeError" not in frontier_text
        ),
        "prediction_metrics_are_per_game": (
            'metrics_dir=_FrontierPath("/kaggle/working/'
            'prediction_gate_metrics"),' in frontier_text
            and "/kaggle/working/prediction_gate_metrics.json"
            not in frontier_text
        ),
        "epistemic_activation_once": len(epistemic_cells) == 1,
        "epistemic_fail_open": (
            "strict=False" in epistemic_text
            and "epistemic controller inactive; continuing" in epistemic_text
            and "raise RuntimeError" not in epistemic_text
        ),
        "goal_activation_once": len(goal_cells) == 1,
        "goal_fail_open": (
            "strict=False" in goal_text
            and "goal predicate verifier inactive; continuing" in goal_text
            and "raise RuntimeError" not in goal_text
            and "\n    raise\n" not in goal_text
        ),
        "circuit_module_once": len(circuit_cells) == 1,
        "circuit_module_exact": (
            circuit_source == CIRCUIT_MODULE.read_text(encoding="utf-8")
        ),
        "circuit_module_hash_matches": (
            manifest["files"]["circuit_breaker_module"]["sha256"]
            == sha256(CIRCUIT_MODULE)
        ),
        "circuit_capture_once": len(capture_cells) == 1,
        "circuit_install_once": len(breaker_cells) == 1,
        "circuit_capture_before_optional_layers": (
            capture_index >= 0
            and hypothesis_index > capture_index
        ),
        "circuit_installs_after_goal": (
            breaker_index >= 0
            and goal_index > 0
            and breaker_index > goal_index
        ),
        "circuit_status_artifact": (
            "composite_circuit_breaker_status.json" in breaker_text
        ),
        "circuit_fallback_present": (
            "fallback_to_memory_v3" in circuit_source
            and "_arc3_composite_circuit_breaker_active" in circuit_source
        ),
        "circuit_guards_optional_hooks": (
            "GUARDED_OPTIONAL_METHODS" in circuit_source
            and '"_normalize_python_actions"' in circuit_source
            and '"_trim_messages_for_context"' in circuit_source
            and 'exc.__class__.__name__ == "ProbeConstraintError"'
            in circuit_source
        ),
        "runtime_beta_guard_present": (
            "phase_failure_min_support" in beta_patched_runtime_source()
            and "posterior_success" in beta_patched_runtime_source()
            and "phase_failure_posterior_abstentions"
            in beta_patched_runtime_source()
        ),
        "staged_retry_runtime_is_observable": (
            retry_source_count == 1
            and "level1_retry_stage_evaluated" in retry_source
            and "level1_retry_stage_early_triggers" in retry_source
            and "level1_retry_stage_last_rate" in retry_source
            and "recent_effects" in retry_source
        ),
        "staged_retry_manifest_audit_matches": (
            manifest["retry_policy"].get("audit")
            == "research/ARC3_STAGED_RETRY_AUDIT.json"
            and manifest["files"]["staged_retry_audit"]["sha256"]
            == sha256(ROOT / "research" / "ARC3_STAGED_RETRY_AUDIT.json")
        ),
        "noninferiority_protocol_is_embedded": (
            manifest["noninferiority_protocol"]["stage0_gate"]
            == "src/arc3_nonregressive_stage0_gate.py"
            and manifest["noninferiority_protocol"]["control_kernel"]
            == "intoxicatinglips/arc3-nonregressive-v3-control"
            and manifest["noninferiority_protocol"][
                "noninferiority_passed"
            ]
            is None
        ),
        "stage0_plan_uses_runnable_panel": (
            stage0_plan.get("panel") == "dev_default_10"
            and len(stage0_plan.get("panel_games") or []) == 10
            and stage0_plan.get("status")
            in {
                "ready_waiting_for_dev_approval",
                "dev_running",
                "dev_complete",
                "rejected",
                "scoring_submitted_pending_user_observation",
            }
        ),
        "noninferiority_artifact_hashes_match": (
            manifest["files"]["stage0_gate"]["sha256"]
            == sha256(ROOT / "src" / "arc3_nonregressive_stage0_gate.py")
            and manifest["files"]["stage0_plan"]["sha256"]
            == sha256(
                ROOT
                / "research"
                / "experiments"
                / "plans"
                / "composite_safe_noprog_stage0.json"
            )
            and manifest["files"]["full_gate_plan"]["sha256"]
            == sha256(
                ROOT
                / "research"
                / "experiments"
                / "plans"
                / "composite_nonregression_8p.json"
            )
            and manifest["files"]["v3_control_readiness"]["sha256"]
            == sha256(
                ROOT
                / "research"
                / "ARC3_NONREGRESSIVE_V3_CONTROL_READINESS.json"
            )
        ),
        "tool_risk_module_once": tool_risk_count == 1,
        "tool_risk_module_exact": (
            tool_risk_source
            == TOOL_RISK_MODULE.read_text(encoding="utf-8")
        ),
        "tool_risk_module_hash_matches": (
            manifest["files"]["tool_risk_module"]["sha256"]
            == sha256(TOOL_RISK_MODULE)
        ),
        "tool_risk_activation_once": (
            len(tool_risk_activation_cells) == 1
        ),
        "tool_risk_installs_after_goal": (
            tool_risk_activation_index > goal_index >= 0
        ),
        "tool_risk_installs_before_circuit_breaker": (
            tool_risk_activation_index >= 0
            and breaker_index > tool_risk_activation_index
        ),
        "tool_risk_status_artifact": (
            "tool_risk_control_status.json" in tool_risk_activation
        ),
        "tool_risk_wilson_budget": (
            "wilson_lower_bound" in tool_risk_source
            and "failure_budget" in tool_risk_source
            and "tool_risk_abstained" in tool_risk_source
        ),
        "tool_risk_drift_monitor": (
            "drift_detected" in tool_risk_source
            and "drift_window" in tool_risk_activation
            and "drift_fraction" in tool_risk_activation
        ),
        "tool_risk_bounded_drift_reset": (
            "drift_cooldown_seconds" in tool_risk_source
            and "drift_max_cooldown_seconds" in tool_risk_source
            and "drift_cooldown_seconds" in tool_risk_activation
        ),
        "tool_risk_latency_limits": (
            repr(calibrated_tool_limits()) in tool_risk_activation
        ),
        "manifest_default_safe": manifest.get("default_profile") == "safe",
        "manifest_kernel_identity": (
            manifest.get("kernel_id")
            == "intoxicatinglips/arc3-nonregressive-memory-composite"
            and manifest.get("kernel_title")
            == "ARC3 Nonregressive Memory Composite"
        ),
        "manifest_authorization_closed": (
            isinstance(manifest.get("authorization"), dict)
            and not any(manifest["authorization"].values())
        ),
        "manifest_v3_control": (
            manifest.get("control_reference")
            == "arc3-memory-attribution-on version 6"
        ),
        "manifest_fail_open": (
            manifest.get("gates", {}).get(
                "optional_activation_is_fail_open"
            )
            is True
        ),
        "notebook_below_upload_limit": (
            notebook_path.stat().st_size < 1_000_000
        ),
        "manifest_upload_size_matches": (
            manifest.get("upload", {}).get("notebook_bytes")
            == notebook_path.stat().st_size
        ),
        "no_submission_call": "competition_submit" not in notebook_text,
    }

    base_report = validate_composite(
        candidate_dir,
        output=BASE_OUTPUT,
        expected_memory_source=posterior_patched_memory_source(),
        expected_runtime_source=beta_patched_runtime_source(),
    )
    checks["base_composite_validation"] = bool(base_report.get("ok"))
    checks["local_evaluation_not_claimed"] = (
        manifest.get("local_evaluation_status", {}).get(
            "local_panel_evaluation_performed"
        )
        is False
    )
    failed = [name for name, ok in checks.items() if not ok]
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(candidate_dir),
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "static_ready": not failed,
        "local_panel_evaluation_performed": False,
        "noninferiority_evaluated": False,
        "noninferiority_passed": None,
        "ready_for_nonregression_run": not failed,
        "ready_for_remote_dev": False,
        "confirmed_delta_vs_30_23": 0.0,
        "claim_boundary": (
            "Fail-open engineering readiness only. Score non-inferiority "
            "requires a separately approved matched multi-pass comparison."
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
    parser.add_argument("--candidate", type=Path, default=DEFAULT_CANDIDATE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(args.candidate, output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
