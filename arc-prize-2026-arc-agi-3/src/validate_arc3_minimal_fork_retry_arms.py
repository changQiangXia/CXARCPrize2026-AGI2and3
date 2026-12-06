"""Validate the local five-arm matrix for the minimal fork/retry candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.arc3_level1_retry_probe import ProbeConfig


ARMS_DIR = ROOT / "kaggle_kernels" / "arc3_minimal_fork_retry_arms"
BASE_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_memory_fork_retry_minimal"
)
BASE_NOTEBOOK = (
    BASE_DIR / "candidate_duck_memory_fork_retry_minimal.ipynb"
)
BASE_METADATA = BASE_DIR / "kernel-metadata.json"
BASE_MANIFEST = BASE_DIR / "candidate_manifest.json"
PROBE_MODULE = ROOT / "src" / "arc3_level1_retry_probe.py"
PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "minimal_fork_retry_stage1_to_stage3.json"
)
LEDGER = (
    ROOT
    / "research"
    / "experiments"
    / "MINIMAL_FORK_RETRY_ARMS_LEDGER.json"
)
POWER_AUDIT = ROOT / "research" / "ARC3_MATCHED_ARM_POWER_AUDIT.json"
EARLY_FORK_AUDIT = ROOT / "research" / "ARC3_EARLY_FORK_OPERATOR_AUDIT.json"
STATE_ALIGNMENT_AUDIT = (
    ROOT / "research" / "ARC3_STATE_ALIGNMENT_AUDIT.json"
)
EXACT_CONDITIONAL_AUDIT = (
    ROOT / "research" / "ARC3_EXACT_CONDITIONAL_RETRY_AUDIT.json"
)
HUMAN_REPLAY_AUDIT = ROOT / "research" / "ARC3_GT_REPLAY_AUDIT.json"
ACTION_EFFECT_AUDIT = ROOT / "research" / "ARC3_GT_ACTION_EFFECT_AUDIT.json"
DIRECT_ENV_PATTERN = re.compile(
    r'^os\.environ\["([^"]+)"\] = "([^"]+)"$'
)
STAGE_SWITCHES = (
    "ARC3_HYPOTHESIS_PROBE",
    "EXPOSE_RESET",
    "ARC3_HP_EARLY_FORK",
    "ARC3_HP_LEVEL1_RETRY",
)
EXPECTED_ARMS = {
    "memory_control",
    "probe_reset_control",
    "fork_only",
    "retry_only",
    "combined_stack",
}
EXPECTED_STAGE1 = {
    "memory_control",
    "probe_reset_control",
    "retry_only",
}
EXPECTED_STAGE2 = {
    "probe_reset_control",
    "fork_only",
    "retry_only",
    "combined_stack",
}
EXPECTED_STAGE3 = {
    "probe_reset_control",
    "retry_only",
    "combined_stack",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _find_single_cell(
    notebook: dict[str, Any],
    predicate: Any,
    description: str,
) -> int:
    matches = [
        index
        for index, cell in enumerate(notebook["cells"])
        if predicate(cell)
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one {description} cell, found {matches}"
        )
    return matches[0]


def _direct_assignments(activation: str) -> dict[str, str]:
    assignments = {}
    for line in activation.splitlines():
        match = DIRECT_ENV_PATTERN.fullmatch(line)
        if match:
            assignments[match.group(1)] = match.group(2)
    return assignments


def validate(
    arms_dir: Path = ARMS_DIR,
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    arms_dir = arms_dir.resolve()
    matrix_path = arms_dir / "matrix_manifest.json"
    matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
    base_notebook = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    base_metadata = json.loads(BASE_METADATA.read_text(encoding="utf-8"))
    base_manifest = json.loads(BASE_MANIFEST.read_text(encoding="utf-8"))
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    power_audit = json.loads(POWER_AUDIT.read_text(encoding="utf-8"))
    early_fork_audit = json.loads(
        EARLY_FORK_AUDIT.read_text(encoding="utf-8")
    )
    state_alignment_audit = json.loads(
        STATE_ALIGNMENT_AUDIT.read_text(encoding="utf-8")
    )
    exact_conditional_audit = json.loads(
        EXACT_CONDITIONAL_AUDIT.read_text(encoding="utf-8")
    )
    human_replay_audit = json.loads(
        HUMAN_REPLAY_AUDIT.read_text(encoding="utf-8")
    )
    action_effect_audit = json.loads(
        ACTION_EFFECT_AUDIT.read_text(encoding="utf-8")
    )
    shared_switches = {
        str(key): str(value)
        for key, value in base_manifest["default_switches"].items()
    }
    title_index = _find_single_cell(
        base_notebook,
        lambda cell: cell.get("cell_type") == "markdown"
        and source(cell).startswith(
            "# ARC3 Franzen Minimal Level-1 Fork + Retry"
        ),
        "minimal title",
    )
    activation_index = _find_single_cell(
        base_notebook,
        lambda cell: "HYPOTHESIS_PROBE_STATUS" in source(cell)
        and "install_hypothesis_probe(" in source(cell),
        "probe activation",
    )
    arm_reports = {}
    kernel_ids = set()
    for key, record in matrix.get("arms", {}).items():
        arm_dir = arms_dir / key
        notebook_name = record["notebook"]
        notebook_path = arm_dir / notebook_name
        metadata_path = arm_dir / "kernel-metadata.json"
        manifest_path = arm_dir / "candidate_manifest.json"
        notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        arm_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        activation = source(notebook["cells"][activation_index])
        direct = _direct_assignments(activation)
        expected_switches = dict(shared_switches)
        expected_switches.update(record["switches"])
        for switch in STAGE_SWITCHES:
            expected_switches[switch] = record["switches"][switch]
        expected_metadata = dict(base_metadata)
        expected_metadata.update(
            {
                "id": f"intoxicatinglips/{record['slug']}",
                "title": record["title"],
                "code_file": notebook_name,
            }
        )
        diff_indices = [
            index
            for index, (left, right) in enumerate(
                zip(
                    base_notebook["cells"],
                    notebook["cells"],
                    strict=True,
                )
            )
            if left != right
        ]
        module_marker = "%%writefile /kaggle/arc3_hypothesis_probe.py\n"
        module_cells = [
            cell
            for cell in notebook["cells"]
            if source(cell).startswith(module_marker)
        ]
        module_source = (
            source(module_cells[0])[len(module_marker) :]
            if len(module_cells) == 1
            else ""
        )
        config = ProbeConfig.from_env(direct)
        notebook_text = "\n".join(
            source(cell) for cell in notebook["cells"]
        )
        activation_compile_error = None
        try:
            compile(activation, "<matched-arm-activation>", "exec")
            activation_compiles = True
        except SyntaxError as exc:
            activation_compiles = False
            activation_compile_error = str(exc)
        checks = {
            "notebook_exists": notebook_path.is_file(),
            "metadata_exists": metadata_path.is_file(),
            "manifest_exists": manifest_path.is_file(),
            "matrix_notebook_hash_matches": record["notebook_sha256"]
            == sha256(notebook_path),
            "matrix_metadata_hash_matches": record["metadata_sha256"]
            == sha256(metadata_path),
            "manifest_notebook_hash_matches": arm_manifest["files"][
                "notebook"
            ]["sha256"]
            == sha256(notebook_path),
            "manifest_metadata_hash_matches": arm_manifest["files"][
                "metadata"
            ]["sha256"]
            == sha256(metadata_path),
            "base_hashes_match": matrix["base_artifacts"]
            == {
                "notebook_sha256": sha256(BASE_NOTEBOOK),
                "metadata_sha256": sha256(BASE_METADATA),
                "manifest_sha256": sha256(BASE_MANIFEST),
                "probe_module_sha256": sha256(PROBE_MODULE),
            },
            "notebook_top_level_metadata_matches": notebook.get("metadata")
            == base_notebook.get("metadata"),
            "notebook_shape_matches": (
                notebook.get("nbformat") == base_notebook.get("nbformat")
                and notebook.get("nbformat_minor")
                == base_notebook.get("nbformat_minor")
                and len(notebook["cells"]) == len(base_notebook["cells"])
            ),
            "only_title_and_activation_cells_differ": diff_indices
            == [title_index, activation_index],
            "title_is_arm_specific": record["title"]
            in source(notebook["cells"][title_index]),
            "activation_once": (
                "HYPOTHESIS_PROBE_STATUS" in activation
                and "install_hypothesis_probe(" in activation
            ),
            "activation_compiles": activation_compiles,
            "activation_uses_direct_assignments": (
                "os.environ.setdefault(" not in activation
            ),
            "activation_exposes_all_base_switches": set(direct)
            == set(shared_switches),
            "activation_values_match_matrix": direct
            == expected_switches,
            "arm_manifest_switches_match": arm_manifest["switches"]
            == expected_switches,
            "only_staged_switches_vary_from_base": all(
                expected_switches[switch]
                == record["switches"][switch]
                for switch in STAGE_SWITCHES
            )
            and all(
                expected_switches[switch] == value
                for switch, value in shared_switches.items()
                if switch not in STAGE_SWITCHES
            ),
            "probe_config_enabled_matches": config.enabled
            == (record["switches"]["ARC3_HYPOTHESIS_PROBE"] == "1"),
            "probe_config_fork_matches": config.early_fork_enabled
            == (record["switches"]["ARC3_HP_EARLY_FORK"] == "1"),
            "probe_config_retry_matches": config.level1_retry_enabled
            == (record["switches"]["ARC3_HP_LEVEL1_RETRY"] == "1"),
            "fork_threshold_is_eight": config.early_fork_actions == 8,
            "retry_threshold_is_140": config.level1_retry_actions == 140,
            "unwanted_branches_disabled": (
                not config.context_drain_enabled
                and not config.new_level_enabled
                and not config.evidence_enabled
                and not config.repeat_guard_enabled
                and not config.cycle_trigger_enabled
                and not config.action_effects_enabled
                and config.no_progress_actions == 1_000_000_000
                and config.repeat_actions == 0
            ),
            "probe_module_embedded_exactly": module_source
            == PROBE_MODULE.read_text(encoding="utf-8"),
            "metadata_matches_expected_surface": metadata
            == expected_metadata,
            "correct_competition": metadata.get("competition_sources")
            == ["arc-prize-2026-arc-agi-3"],
            "private_kernel": bool(metadata.get("is_private")),
            "gpu_enabled": bool(metadata.get("enable_gpu")),
            "internet_disabled": not bool(metadata.get("enable_internet")),
            "rtx_pro_6000": metadata.get("machine_shape")
            == "NvidiaRtxPro6000",
            "no_submission_call": "competition_submit" not in notebook_text,
            "no_credentials": not any(
                marker in notebook_text
                for marker in ("KAGGLE_KEY", "KAGGLE_API_TOKEN", "kaggle.json")
            ),
        }
        failed = [name for name, ok in checks.items() if not ok]
        kernel_ids.add(str(metadata.get("id")))
        arm_reports[key] = {
            "checks": checks,
            "failed": failed,
            "ok": not failed,
            "diff_cell_indices": diff_indices,
            "expected_diff_cell_indices": [
                title_index,
                activation_index,
            ],
            "activation_compile_error": activation_compile_error,
            "config": {
                "enabled": config.enabled,
                "early_fork_enabled": config.early_fork_enabled,
                "early_fork_actions": config.early_fork_actions,
                "level1_retry_enabled": config.level1_retry_enabled,
                "level1_retry_actions": config.level1_retry_actions,
            },
        }
    stage1 = set(matrix.get("stages", {}).get("stage1", {}).get("arms", []))
    stage2 = set(matrix.get("stages", {}).get("stage2", {}).get("arms", []))
    stage3 = set(matrix.get("stages", {}).get("stage3", {}).get("arms", []))
    stage2_arms = matrix.get("stages", {}).get("stage2", {}).get("arms", [])
    matrix_checks = {
        "expected_arm_set": set(matrix.get("arms", {})) == EXPECTED_ARMS,
        "all_arms_pass": all(row["ok"] for row in arm_reports.values()),
        "unique_kernel_ids": len(kernel_ids) == len(EXPECTED_ARMS),
        "stage1_arm_set": stage1 == EXPECTED_STAGE1,
        "stage2_arm_set": stage2 == EXPECTED_STAGE2,
        "stage3_arm_set": stage3 == EXPECTED_STAGE3,
        "stage2_fixes_probe_and_reset": all(
            matrix["arms"][key]["switches"]["ARC3_HYPOTHESIS_PROBE"] == "1"
            and matrix["arms"][key]["switches"]["EXPOSE_RESET"] == "1"
            for key in stage2_arms
        ),
        "memory_control_is_full_off": all(
            matrix["arms"]["memory_control"]["switches"][switch] == "0"
            for switch in STAGE_SWITCHES
        ),
        "stage1_has_three_comparisons": len(
            matrix["stages"]["stage1"]["comparisons"]
        )
        == 3,
        "stage2_has_five_comparisons": len(
            matrix["stages"]["stage2"]["comparisons"]
        )
        == 5,
        "stage3_targets_eight_passes": matrix["stages"]["stage3"].get(
            "target_passes_per_arm"
        )
        == 8,
        "stage3_has_two_comparisons": len(
            matrix["stages"]["stage3"]["comparisons"]
        )
        == 2,
        "promotion_gate_present": matrix.get("promotion_gate", {}).get(
            "mean_rhea_delta"
        )
        == 1.0,
        "promotion_requires_score_gate": bool(
            matrix["promotion_gate"].get("score_gate_required")
        )
        and bool(
            matrix["promotion_gate"].get(
                "completed_levels_cannot_bypass_score_gate"
            )
        ),
        "plan_stage1_matches": set(
            plan["stages"]["stage1"]["arms"]
        )
        == EXPECTED_STAGE1,
        "plan_stage2_matches": set(
            plan["stages"]["stage2"]["arms"]
        )
        == EXPECTED_STAGE2,
        "plan_stage3_matches": set(
            plan["stages"]["stage3"]["arms"]
        )
        == EXPECTED_STAGE3,
        "plan_stage3_targets_eight_passes": plan["stages"][
            "stage3"
        ].get("target_passes_per_arm")
        == 8,
        "plan_matrix_path_matches": plan["shared"]["matrix"]
        == "kaggle_kernels/arc3_minimal_fork_retry_arms",
        "plan_requires_remote_authorization": bool(
            plan.get("remote_authorization_required")
        ),
        "plan_remote_not_started": plan.get("status")
        == "local_ready_remote_not_started",
        "plan_promotion_margin_is_one": plan["stages"]["stage1"][
            "promotion_margin"
        ]["mean_rhae_delta_min"]
        == 1.0,
        "plan_labels_one_as_not_80pct_mde": bool(
            plan["stages"]["stage1"]["promotion_margin"][
                "not_an_80pct_power_mde"
            ]
        ),
        "plan_requires_score_gate": bool(
            plan["stages"]["stage1"]["promotion_margin"][
                "score_gate_required"
            ]
        )
        and bool(
            plan["stages"]["stage1"]["promotion_margin"][
                "completed_levels_cannot_bypass_score_gate"
            ]
        ),
        "plan_false_positive_matches_power_audit": plan["stages"][
            "stage1"
        ]["promotion_margin"][
            "estimated_same_code_false_positive_stable_screen_4p"
        ]
        == power_audit["headline"][
            "stable_screen_4p_false_positive"
        ],
        "plan_plus_one_power_matches_power_audit": plan["stages"][
            "stage1"
        ]["promotion_margin"][
            "estimated_power_at_true_plus_1_stable_screen_4p"
        ]
        == power_audit["headline"][
            "stable_screen_4p_power_at_plus_1"
        ],
        "plan_plus_two_power_matches_power_audit": plan["stages"][
            "stage1"
        ]["promotion_margin"][
            "estimated_power_at_true_plus_2_stable_screen_4p"
        ]
        == power_audit["headline"][
            "stable_screen_4p_power_at_plus_2"
        ],
        "plan_level_false_positive_matches_power_audit": plan["stages"][
            "stage1"
        ]["promotion_margin"][
            "estimated_level_gate_false_positive_stable_screen_4p"
        ]
        == power_audit["headline"][
            "stable_screen_4p_level_gate_false_positive"
        ],
        "plan_or_false_positive_matches_power_audit": plan["stages"][
            "stage1"
        ]["promotion_margin"][
            "estimated_score_or_level_false_positive_stable_screen_4p"
        ]
        == power_audit["headline"][
            "stable_screen_4p_score_or_level_false_positive"
        ],
        "plan_near_miss_policy_present": bool(
            plan.get("near_miss_policy")
        ),
        "plan_early_fork_audit_path_matches": plan["shared"][
            "early_fork_audit"
        ]
        == "research/ARC3_EARLY_FORK_OPERATOR_AUDIT.md",
        "plan_early_fork_mcnemar_matches": plan["stages"]["stage1"][
            "early_fork_precheck"
        ]["level1_exact_checkpoint_mcnemar_p"]
        == early_fork_audit["summary"][
            "offset_8_level1_mcnemar_exact_two_sided_p"
        ],
        "plan_early_fork_completion_association_matches": plan[
            "stages"
        ]["stage1"]["early_fork_precheck"][
            "pass0_completion_risk_difference"
        ]
        == early_fork_audit["summary"][
            "offset_8_pass0_completion_risk_difference"
        ],
        "plan_state_alignment_path_matches": plan["shared"][
            "state_alignment_audit"
        ]
        == "research/ARC3_STATE_ALIGNMENT_AUDIT_20261025.md",
        "state_alignment_replay_valid": bool(
            state_alignment_audit.get("replay_valid")
        ),
        "plan_state_alignment_within8_matches": plan["stages"][
            "stage1"
        ]["early_fork_precheck"][
            "success_failure_divergence_within_8_rate"
        ]
        == state_alignment_audit["aggregate"][
            "within_8_actions_micro_rate"
        ],
        "plan_state_alignment_later_type_matches": plan["stages"][
            "stage1"
        ]["early_fork_precheck"][
            "failure_later_tries_winning_action_type_rate"
        ]
        == state_alignment_audit["aggregate"][
            "failure_later_tries_winning_type_micro_rate"
        ],
        "plan_state_alignment_unanimity_matches": plan["stages"][
            "stage1"
        ]["early_fork_precheck"][
            "exact_state_winner_action_unanimous_macro_rate"
        ]
        == state_alignment_audit["aggregate"][
            "unique_state_winner_unanimous_macro_mean"
        ],
        "plan_context4_unanimity_matches": plan["stages"]["stage1"][
            "early_fork_precheck"
        ]["context4_pair_winner_action_unanimous_macro_rate"]
        == state_alignment_audit["aggregate"]["context_support"]["4"][
            "pair_context_winner_unanimous_macro_mean"
        ],
        "plan_context4_ambiguity_matches": plan["stages"]["stage1"][
            "early_fork_precheck"
        ]["context4_pair_failure_action_also_winning_macro_rate"]
        == state_alignment_audit["aggregate"]["context_support"]["4"][
            "pair_context_failure_action_also_winning_macro_mean"
        ],
        "plan_strict_context4_pairs_match": plan["stages"]["stage1"][
            "early_fork_precheck"
        ]["strict_context4_preference_pairs"]
        == state_alignment_audit["aggregate"][
            "high_confidence_context4_pairs"
        ],
        "plan_blocks_preference_finetuning": not plan["stages"][
            "stage1"
        ]["early_fork_precheck"][
            "permission_to_start_preference_finetuning"
        ],
        "plan_blocks_more_early_forks": not plan["stages"]["stage1"][
            "early_fork_precheck"
        ]["permission_to_add_more_early_forks"],
        "plan_exact_conditional_path_matches": plan["shared"][
            "exact_conditional_retry_audit"
        ]
        == "research/ARC3_EXACT_CONDITIONAL_RETRY_AUDIT_20261025.md",
        "plan_result_gate_present": plan["shared"]["result_gate"]
        == "src/arc3_minimal_arm_gate.py"
        and (ROOT / plan["shared"]["result_gate"]).is_file(),
        "plan_exact_retry_metrics_match": plan["stages"]["stage1"][
            "retry_precheck"
        ]["triggerable_runs"]
        == exact_conditional_audit["results"]["unconditional"][
            "trigger_count"
        ]
        and plan["stages"]["stage1"]["retry_precheck"][
            "score_proxy_delta"
        ]
        == exact_conditional_audit["results"]["unconditional"]["delta"]
        and plan["stages"]["stage1"]["retry_precheck"][
            "score_proxy_lower"
        ]
        == exact_conditional_audit["results"]["unconditional"][
            "bootstrap_lower"
        ],
        "plan_keeps_conditional_gate_disabled": not plan["stages"][
            "stage1"
        ]["retry_precheck"]["conditional_gate_enabled"],
        "plan_human_replay_path_matches": plan["shared"][
            "human_replay_audit"
        ]
        == "research/ARC3_GT_REPLAY_AUDIT_20261025.md",
        "plan_human_reset_metrics_match": plan["stages"]["stage1"][
            "human_replay_precheck"
        ]["zero_level_resets_before_140"]
        == human_replay_audit["aggregate"][
            "zero_level_resets_before_140"
        ]
        and plan["stages"]["stage1"]["human_replay_precheck"][
            "zero_level_reset_action_median"
        ]
        == human_replay_audit["aggregate"][
            "zero_level_reset_actions"
        ]["median"]
        and plan["stages"]["stage1"]["human_replay_precheck"][
            "attempts"
        ]
        == human_replay_audit["aggregate"]["attempts"]
        and plan["stages"]["stage1"]["human_replay_precheck"][
            "resets"
        ]
        == human_replay_audit["aggregate"]["resets"],
        "plan_human_noop_metrics_match": plan["stages"]["stage1"][
            "human_replay_precheck"
        ]["noop_hud_opportunities"]
        == human_replay_audit["aggregate"]["noop_hud_response"][
            "opportunities"
        ]
        and plan["stages"]["stage1"]["human_replay_precheck"][
            "exact_repeat_next_effective_rate"
        ]
        == human_replay_audit["aggregate"]["noop_hud_response"][
            "exact_repeat_next_effective_rate"
        ],
        "plan_blocks_human_policy_training": not plan["stages"][
            "stage1"
        ]["human_replay_precheck"]["use_for_policy_training"],
        "plan_action_effect_path_matches": plan["shared"][
            "gt_action_effect_audit"
        ]
        == "research/ARC3_GT_ACTION_EFFECT_AUDIT_20261025.md",
        "plan_action_effect_metrics_match": plan["stages"]["stage1"][
            "action_effect_precheck"
        ]["roc_auc"]
        == action_effect_audit["overall"]["roc_auc"]
        and plan["stages"]["stage1"]["action_effect_precheck"][
            "average_precision"
        ]
        == action_effect_audit["overall"]["average_precision"],
        "plan_blocks_action_effect_ranker": not plan["stages"][
            "stage1"
        ]["action_effect_precheck"]["use_as_progress_ranker"],
        "ledger_status_matches": ledger.get("status")
        == "local_ready_remote_not_started",
        "ledger_remote_counts_are_zero": all(
            ledger["remote_status"][key] in {0, False}
            for key in (
                "competition_submissions",
                "dev_runs",
                "polling",
                "pushes",
            )
        ),
        "ledger_power_metrics_match": ledger["local_evidence"][
            "sample_size_calibration"
        ]["same_code_gate_false_positive"]
        == power_audit["headline"][
            "stable_screen_4p_false_positive"
        ]
        and ledger["local_evidence"]["sample_size_calibration"][
            "power_at_true_plus_1"
        ]
        == power_audit["headline"][
            "stable_screen_4p_power_at_plus_1"
        ]
        and ledger["local_evidence"]["sample_size_calibration"][
            "level_gate_false_positive"
        ]
        == power_audit["headline"][
            "stable_screen_4p_level_gate_false_positive"
        ],
        "ledger_early_fork_significance_matches": ledger[
            "local_evidence"
        ]["fork"]["exact_checkpoint_mcnemar_p"]
        == early_fork_audit["summary"][
            "offset_8_level1_mcnemar_exact_two_sided_p"
        ],
        "ledger_state_alignment_matches": ledger["local_evidence"][
            "state_alignment"
        ]["within_8_actions_rate"]
        == state_alignment_audit["aggregate"][
            "within_8_actions_micro_rate"
        ]
        and ledger["local_evidence"]["state_alignment"][
            "failure_later_tries_winning_action_type_rate"
        ]
        == state_alignment_audit["aggregate"][
            "failure_later_tries_winning_type_micro_rate"
        ],
        "ledger_context4_metrics_match": ledger["local_evidence"][
            "state_alignment"
        ]["context4_pair_winner_action_unanimous_macro_rate"]
        == state_alignment_audit["aggregate"]["context_support"]["4"][
            "pair_context_winner_unanimous_macro_mean"
        ],
        "ledger_strict_context4_pairs_match": ledger[
            "local_evidence"
        ]["state_alignment"]["strict_context4_preference_pairs"]
        == state_alignment_audit["aggregate"][
            "high_confidence_context4_pairs"
        ],
        "ledger_exact_retry_metrics_match": ledger["local_evidence"][
            "retry_exact_conditional_audit"
        ]["triggerable_runs"]
        == exact_conditional_audit["results"]["unconditional"][
            "trigger_count"
        ]
        and ledger["local_evidence"]["retry_exact_conditional_audit"][
            "score_proxy_delta"
        ]
        == exact_conditional_audit["results"]["unconditional"]["delta"],
        "ledger_human_replay_metrics_match": ledger["local_evidence"][
            "human_replay_audit"
        ]["zero_level_resets_before_140"]
        == human_replay_audit["aggregate"][
            "zero_level_resets_before_140"
        ],
        "ledger_human_noop_metrics_match": ledger["local_evidence"][
            "human_replay_audit"
        ]["noop_hud_opportunities"]
        == human_replay_audit["aggregate"]["noop_hud_response"][
            "opportunities"
        ],
        "ledger_action_effect_metrics_match": ledger["local_evidence"][
            "gt_action_effect_audit"
        ]["roc_auc"]
        == action_effect_audit["overall"]["roc_auc"],
        "ledger_result_gate_present": ledger["artifacts"][
            "result_gate"
        ]
        == "src/arc3_minimal_arm_gate.py"
        and (ROOT / ledger["artifacts"]["result_gate"]).is_file(),
    }
    failed = [
        key
        for key, row in arm_reports.items()
        if not row["ok"]
    ]
    failed.extend(
        name for name, ok in matrix_checks.items() if not ok
    )
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "arms_dir": str(arms_dir),
        "base_artifacts": {
            "notebook_sha256": sha256(BASE_NOTEBOOK),
            "metadata_sha256": sha256(BASE_METADATA),
            "manifest_sha256": sha256(BASE_MANIFEST),
            "probe_module_sha256": sha256(PROBE_MODULE),
        },
        "arm_reports": arm_reports,
        "matrix_checks": matrix_checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_local_ab": not failed,
        "ready_for_remote_dev": False,
        "remote_dev_blocker": (
            "Explicit user approval is required for every remote dev run."
        ),
        "claim_boundary": (
            "Matched local packaging and static/runtime configuration checks "
            "only. No arm has an online result or confirmed score gain."
        ),
    }
    target = (
        output
        or ROOT
        / "research"
        / "ARC3_MINIMAL_FORK_RETRY_ARMS_READINESS.json"
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--arms", type=Path, default=ARMS_DIR)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = validate(args.arms, output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
