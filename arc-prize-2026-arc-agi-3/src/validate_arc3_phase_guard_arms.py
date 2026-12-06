"""Validate the minimal phase-guard matched-arm matrix."""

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
from src.arc3_runtime_postprocess import (
    RuntimeConfig,
    RuntimeController,
    phase_failure_key,
)


ARMS_DIR = ROOT / "kaggle_kernels" / "arc3_phase_guard_arms"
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
RUNTIME_MODULE = ROOT / "src" / "arc3_runtime_postprocess.py"
PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "phase_guard_factorial_4p.json"
)
LEDGER = ROOT / "research" / "experiments" / "PHASE_GUARD_ARMS_LEDGER.json"
HINT_AUDIT = ROOT / "research" / "ARC3_PHASE_HINT_COUNTERFACTUAL.json"
DIRECT_ENV_PATTERN = re.compile(
    r'^os\.environ\["([^"]+)"\] = "([^"]+)"$'
)
EXPECTED_ARMS = {
    "probe_guard_off",
    "probe_guard_on",
    "retry_guard_off",
    "retry_guard_on",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def direct_assignments(text: str) -> dict[str, str]:
    output = {}
    for line in text.splitlines():
        match = DIRECT_ENV_PATTERN.fullmatch(line)
        if match:
            output[match.group(1)] = match.group(2)
    return output


def phase_guard_behavior(config: RuntimeConfig) -> dict[str, Any]:
    """Exercise the guard transition used by each generated arm."""

    grid = [[0] * 8 for _ in range(8)]
    controller = RuntimeController(config)
    controller.phase_failures[phase_failure_key(grid, 1, "UP", ())] = 1
    first_blocked, first_detail = controller.check_phase_failure(
        grid,
        "UP",
        ["ACTION1", "ACTION2"],
    )
    second_blocked, second_detail = controller.check_phase_failure(
        grid,
        "UP",
        ["ACTION1", "ACTION2"],
    )
    return {
        "first_blocked": first_blocked,
        "first_detail_has_no_hint": (
            "Observed alternatives" not in first_detail
            and "Low-recent legal actions" not in first_detail
        ),
        "second_blocked": second_blocked,
        "second_detail": second_detail,
        "phase_failure_blocks": controller.metrics.phase_failure_blocks,
        "phase_failure_overrides": controller.metrics.phase_failure_overrides,
        "phase_failure_witness_hints": (
            controller.metrics.phase_failure_witness_hints
        ),
        "phase_failure_fallback_hints": (
            controller.metrics.phase_failure_fallback_hints
        ),
        "phase_failure_guard": config.phase_failure_guard,
        "phase_failure_hints": config.phase_failure_hints,
        "immediate_repeat_latch": config.immediate_repeat_latch,
        "first_action_guard": config.first_action_guard,
        "phase_failure_key_mode": config.phase_failure_key_mode,
        "phase_failure_phase_period": config.phase_failure_phase_period,
        "phase_failure_history": config.phase_failure_history,
        "phase_failure_max_keys": config.phase_failure_max_keys,
    }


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


def validate(
    arms_dir: Path = ARMS_DIR,
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    arms_dir = arms_dir.resolve()
    matrix = json.loads(
        (arms_dir / "matrix_manifest.json").read_text(encoding="utf-8")
    )
    base_notebook = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    base_metadata = json.loads(BASE_METADATA.read_text(encoding="utf-8"))
    base_manifest = json.loads(BASE_MANIFEST.read_text(encoding="utf-8"))
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    hint_audit = json.loads(HINT_AUDIT.read_text(encoding="utf-8"))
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
        "hypothesis activation",
    )
    arm_reports = {}
    kernel_ids = set()
    for key, record in matrix.get("arms", {}).items():
        arm_dir = arms_dir / key
        notebook_name = f"{key}.ipynb"
        notebook_path = arm_dir / notebook_name
        metadata_path = arm_dir / "kernel-metadata.json"
        manifest_path = arm_dir / "candidate_manifest.json"
        notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        runtime_cells = [
            cell
            for cell in notebook["cells"]
            if source(cell).startswith(
                "%%writefile /kaggle/arc3_runtime_postprocess.py\n"
            )
        ]
        phase_cells = [
            cell
            for cell in notebook["cells"]
            if "ARC3_PHASE_GUARD_STATUS" in source(cell)
            and "phase.install(" in source(cell)
        ]
        runtime_source = (
            source(runtime_cells[0])[
                len("%%writefile /kaggle/arc3_runtime_postprocess.py\n") :
            ]
            if len(runtime_cells) == 1
            else ""
        )
        phase_source = source(phase_cells[0]) if len(phase_cells) == 1 else ""
        without_runtime = [
            cell
            for cell in notebook["cells"]
            if not source(cell).startswith(
                "%%writefile /kaggle/arc3_runtime_postprocess.py\n"
            )
            and not (
                "ARC3_PHASE_GUARD_STATUS" in source(cell)
                and "phase.install(" in source(cell)
            )
        ]
        diff_indices = [
            index
            for index, (left, right) in enumerate(
                zip(base_notebook["cells"], without_runtime, strict=True)
            )
            if left != right
        ]
        probe_activation = source(without_runtime[activation_index])
        probe_env = direct_assignments(probe_activation)
        phase_env = direct_assignments(phase_source)
        probe_config = ProbeConfig.from_env(probe_env)
        runtime_config = RuntimeConfig.from_env(phase_env)
        behavior = phase_guard_behavior(runtime_config)
        guard_enabled = record["phase_guard"] == "1"
        expected_probe_env = {
            str(name): str(value)
            for name, value in base_manifest["default_switches"].items()
        }
        expected_probe_env.update(
            {
                "ARC3_HYPOTHESIS_PROBE": "1",
                "EXPOSE_RESET": "1",
                "ARC3_HP_EARLY_FORK": "0",
                "ARC3_HP_LEVEL1_RETRY": record["retry"],
            }
        )
        expected_phase_env = {
            "ARC3_RUNTIME_POSTPROCESS": "1",
            "ARC3_IMMEDIATE_REPEAT_LATCH": "0",
            "ARC3_FIRST_ACTION_GUARD": "0",
            "ARC3_MAX_NO_ACTION_TURNS": "2",
            "ARC3_PHASE_FAILURE_GUARD": record["phase_guard"],
            "ARC3_PHASE_FAILURE_HINTS": "0",
            "ARC3_PHASE_FAILURE_HISTORY": "3",
            "ARC3_PHASE_FAILURE_MAX_KEYS": "128",
            "ARC3_PHASE_FAILURE_HINT_LIMIT": "2",
        }
        expected_metadata = dict(base_metadata)
        expected_metadata.update(
            {
                "id": f"intoxicatinglips/{record['slug']}",
                "title": record["title"],
                "code_file": notebook_name,
            }
        )
        phase_compile_error = None
        try:
            compile(phase_source, "<phase-guard-activation>", "exec")
            phase_compiles = True
        except SyntaxError as exc:
            phase_compiles = False
            phase_compile_error = str(exc)
        notebook_text = "\n".join(
            source(cell) for cell in notebook["cells"]
        )
        checks = {
            "runtime_module_once": len(runtime_cells) == 1,
            "runtime_module_exact": runtime_source
            == RUNTIME_MODULE.read_text(encoding="utf-8"),
            "phase_activation_once": len(phase_cells) == 1,
            "phase_activation_compiles": phase_compiles,
            "probe_activation_direct": set(probe_env)
            == set(base_manifest["default_switches"])
            and "os.environ.setdefault(" not in probe_activation,
            "probe_env_matches": probe_env == expected_probe_env,
            "phase_env_matches": phase_env == expected_phase_env,
            "probe_config_matches_arm": (
                probe_config.enabled
                and not probe_config.early_fork_enabled
                and probe_config.level1_retry_enabled
                == (record["retry"] == "1")
            ),
            "runtime_config_matches_arm": (
                runtime_config.enabled
                and not runtime_config.immediate_repeat_latch
                and not runtime_config.first_action_guard
                and not runtime_config.phase_failure_hints
                and runtime_config.phase_failure_key_mode == "context"
                and runtime_config.phase_failure_guard
                == (record["phase_guard"] == "1")
                and runtime_config.phase_failure_history == 3
                and runtime_config.phase_failure_max_keys == 128
            ),
            "behavior_matches_guard_arm": (
                behavior["first_blocked"] is guard_enabled
                and behavior["second_blocked"] is False
                and behavior["phase_failure_blocks"]
                == (1 if guard_enabled else 0)
                and behavior["phase_failure_overrides"]
                == (1 if guard_enabled else 0)
            ),
            "behavior_hints_and_fallbacks_inactive": (
                behavior["first_detail_has_no_hint"]
                and behavior["phase_failure_witness_hints"] == 0
                and behavior["phase_failure_fallback_hints"] == 0
            ),
            "behavior_unrelated_guards_inactive": (
                not behavior["phase_failure_hints"]
                and not behavior["immediate_repeat_latch"]
                and not behavior["first_action_guard"]
                and behavior["phase_failure_key_mode"] == "context"
                and behavior["phase_failure_phase_period"] == 4
                and behavior["phase_failure_history"] == 3
                and behavior["phase_failure_max_keys"] == 128
            ),
            "only_title_and_probe_activation_differ": diff_indices
            == [title_index, activation_index],
            "metadata_matches": metadata == expected_metadata,
            "matrix_notebook_hash": record["notebook_sha256"]
            == sha256(notebook_path),
            "matrix_metadata_hash": record["metadata_sha256"]
            == sha256(metadata_path),
            "manifest_notebook_hash": manifest["files"][
                "notebook_sha256"
            ]
            == sha256(notebook_path),
            "manifest_metadata_hash": manifest["files"][
                "metadata_sha256"
            ]
            == sha256(metadata_path),
            "manifest_runtime_hash": manifest["files"][
                "runtime_module_sha256"
            ]
            == sha256(RUNTIME_MODULE),
            "private_kernel": bool(metadata.get("is_private")),
            "gpu_enabled": bool(metadata.get("enable_gpu")),
            "internet_disabled": not bool(metadata.get("enable_internet")),
            "correct_competition": metadata.get("competition_sources")
            == ["arc-prize-2026-arc-agi-3"],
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
            "phase_compile_error": phase_compile_error,
            "behavior": behavior,
        }
    matrix_checks = {
        "expected_arms": set(matrix.get("arms", {})) == EXPECTED_ARMS,
        "all_arm_checks": all(row["ok"] for row in arm_reports.values()),
        "unique_kernel_ids": len(kernel_ids) == len(EXPECTED_ARMS),
        "base_hashes_match": matrix["base_artifacts"]
        == {
            "notebook_sha256": sha256(BASE_NOTEBOOK),
            "metadata_sha256": sha256(BASE_METADATA),
            "runtime_module_sha256": sha256(RUNTIME_MODULE),
        },
        "factorial_four_arms": (
            {
                (matrix["arms"][key]["retry"], matrix["arms"][key]["phase_guard"])
                for key in EXPECTED_ARMS
            }
            == {("0", "0"), ("0", "1"), ("1", "0"), ("1", "1")}
        ),
        "target_passes_is_four": matrix["experiment"].get(
            "target_passes_per_arm"
        )
        == 4,
        "fork_fixed_off": matrix["experiment"]["fixed"].get(
            "ARC3_HP_EARLY_FORK"
        )
        == "0",
        "hints_fixed_off": matrix["experiment"]["fixed"].get(
            "ARC3_PHASE_FAILURE_HINTS"
        )
        == "0",
        "plan_arms_match_matrix": {
            key: {
                "retry": row["retry"],
                "phase_guard": row["phase_guard"],
            }
            for key, row in matrix["arms"].items()
        }
        == plan["arms"],
        "plan_matrix_path_matches": plan["shared"]["matrix"]
        == "kaggle_kernels/arc3_phase_guard_arms",
        "plan_remote_not_started": plan.get("status")
        == "local_ready_remote_not_started",
        "plan_fixes_unrelated_guards_off": all(
            plan["fixed"][name] == "0"
            for name in (
                "ARC3_HP_EARLY_FORK",
                "ARC3_PHASE_FAILURE_HINTS",
                "ARC3_IMMEDIATE_REPEAT_LATCH",
                "ARC3_FIRST_ACTION_GUARD",
            )
        ),
        "plan_result_gate_present": plan["shared"]["result_gate"]
        == "src/arc3_phase_guard_gate.py"
        and (ROOT / plan["shared"]["result_gate"]).is_file(),
        "plan_hint_audit_path_matches": plan["shared"][
            "exact_hint_counterfactual"
        ]
        == "research/ARC3_PHASE_HINT_COUNTERFACTUAL.json",
        "plan_hint_metrics_match": plan["recovery_hint_precheck"][
            "checkpoints"
        ]
        == hint_audit["summary"]["checkpoints"]
        and plan["recovery_hint_precheck"][
            "random_legal_effect_rate"
        ]
        == hint_audit["summary"]["random_effect_rate"],
        "plan_no_hint_policy_beats_random": plan[
            "recovery_hint_precheck"
        ]["policies_beating_random"]
        == [],
        "ledger_status_matches": ledger.get("status")
        == "local_ready_remote_not_started",
        "ledger_remote_counts_zero": all(
            ledger["remote_status"][name] in {0, False}
            for name in (
                "competition_submissions",
                "dev_runs",
                "polling",
                "pushes",
            )
        ),
        "ledger_hint_audit_matches": ledger["evidence"][
            "random_legal_effect_rate"
        ]
        == hint_audit["summary"]["random_effect_rate"],
        "ledger_result_gate_present": ledger["artifacts"][
            "result_gate"
        ]
        == "src/arc3_phase_guard_gate.py"
        and (ROOT / ledger["artifacts"]["result_gate"]).is_file(),
    }
    failed = [key for key, row in arm_reports.items() if not row["ok"]]
    failed.extend(name for name, ok in matrix_checks.items() if not ok)
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "arms_dir": str(arms_dir),
        "arm_reports": arm_reports,
        "matrix_checks": matrix_checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_local_ab": not failed,
        "ready_for_remote_dev": False,
        "remote_dev_blocker": (
            "Matched complete-game evaluation and explicit user approval are required."
        ),
    }
    target = (
        output
        or ROOT / "research" / "ARC3_PHASE_GUARD_ARMS_READINESS.json"
    )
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
