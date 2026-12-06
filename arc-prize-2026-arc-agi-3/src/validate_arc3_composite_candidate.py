"""Validate the score-first deterministic ARC3 composite candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import (
    CLICK_MODEL,
    EFFECT_MODEL,
    EPISTEMIC_MODULE,
    GOAL_MODULE,
    HARNESS_PATCH,
    MEMORY_MODULE,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    RUNTIME_MODULE,
    embedded_file_source,
    patched_memory_source,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CANDIDATE = OUTPUT_DIR
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_COMPOSITE_CANDIDATE_READINESS.json"
MEMORY_TARGET = "/kaggle/arc3_solved_level_memory.py"
GOAL_TARGET = "/kaggle/arc3_goal_predicate_verifier.py"
EPISTEMIC_TARGET = "/kaggle/arc3_epistemic_controller.py"
RUNTIME_TARGET = "/kaggle/arc3_runtime_postprocess.py"
HARNESS_TARGET = "/kaggle/harness-changes.patch"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def validate(
    candidate_dir: Path = DEFAULT_CANDIDATE,
    *,
    output: Path | None = None,
    expected_memory_source: str | None = None,
    expected_runtime_source: str | None = None,
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    notebook_path = candidate_dir / NOTEBOOK_NAME
    metadata_path = candidate_dir / "kernel-metadata.json"
    manifest_path = candidate_dir / "candidate_manifest.json"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    cells = notebook.get("cells", [])
    notebook_text = "\n".join(source(cell) for cell in cells)
    memory_source, memory_count = embedded_file_source(
        notebook,
        MEMORY_TARGET,
    )
    goal_source, goal_count = embedded_file_source(
        notebook,
        GOAL_TARGET,
    )
    epistemic_source, epistemic_count = embedded_file_source(
        notebook,
        EPISTEMIC_TARGET,
    )
    runtime_source, runtime_count = embedded_file_source(
        notebook,
        RUNTIME_TARGET,
    )
    harness_source, harness_count = embedded_file_source(
        notebook,
        HARNESS_TARGET,
    )
    goal_activations = [
        source(cell)
        for cell in cells
        if "GOAL_PREDICATE_VERIFIER_STATUS" in source(cell)
        and "goal_predicate_verifier_status.json" in source(cell)
    ]
    goal_activation = (
        goal_activations[0] if len(goal_activations) == 1 else ""
    )
    frontier_activations = [
        source(cell)
        for cell in cells
        if "ARC3_FRONTIER_CONTROLLER_STATUS" in source(cell)
    ]
    frontier_activation = (
        frontier_activations[0] if len(frontier_activations) == 1 else ""
    )
    setup_sources = [
        source(cell)
        for cell in cells
        if "_resolve_arc3_input" in source(cell)
        and "ORIG_BUNDLE_DIR" in source(cell)
    ]
    setup_source = setup_sources[0] if len(setup_sources) == 1 else ""
    expected_memory = expected_memory_source or patched_memory_source()
    expected_runtime = (
        expected_runtime_source
        or RUNTIME_MODULE.read_text(encoding="utf-8")
    )
    checks: dict[str, bool] = {}

    checks["correct_competition"] = metadata.get("competition_sources") == [
        "arc-prize-2026-arc-agi-3"
    ]
    checks["correct_code_file"] = metadata.get("code_file") == NOTEBOOK_NAME
    checks["private_kernel"] = bool(metadata.get("is_private"))
    checks["gpu_enabled"] = bool(metadata.get("enable_gpu"))
    checks["internet_disabled"] = not bool(metadata.get("enable_internet"))
    checks["rtx_pro_6000"] = (
        metadata.get("machine_shape") == "NvidiaRtxPro6000"
    )
    checks["notebook_hash_matches"] = (
        manifest["files"]["notebook"]["sha256"] == sha256(notebook_path)
    )
    checks["notebook_below_upload_limit"] = (
        notebook_path.stat().st_size < 1_000_000
    )
    checks["manifest_upload_size_matches"] = (
        manifest.get("upload", {}).get("notebook_bytes")
        == notebook_path.stat().st_size
    )
    checks["metadata_hash_matches"] = (
        manifest["files"]["metadata"]["sha256"] == sha256(metadata_path)
    )
    for key, path in (
        ("goal_module", GOAL_MODULE),
        ("epistemic_module", EPISTEMIC_MODULE),
        ("memory_module", MEMORY_MODULE),
        ("runtime_module", RUNTIME_MODULE),
        ("harness_patch", HARNESS_PATCH),
        ("effect_model", EFFECT_MODEL),
        ("click_model", CLICK_MODEL),
    ):
        checks[f"{key}_hash_matches"] = (
            manifest["files"][key]["sha256"] == sha256(path)
        )
    checks["patched_memory_hash_matches"] = (
        manifest["files"]["patched_memory_source_sha256"]
        == hashlib.sha256(expected_memory.encode("utf-8")).hexdigest()
    )
    checks["patched_runtime_hash_matches"] = (
        manifest["files"].get("patched_runtime_source_sha256")
        == hashlib.sha256(expected_runtime.encode("utf-8")).hexdigest()
    ) if expected_runtime_source is not None else True
    checks["manifest_is_stacked"] = (
        manifest.get("stacked_mechanisms") is True
        and manifest.get("single_variable") is False
    )
    checks["memory_module_once"] = memory_count == 1
    checks["memory_module_exact"] = memory_source == expected_memory
    checks["goal_module_once"] = goal_count == 1
    checks["goal_module_exact"] = (
        goal_source == GOAL_MODULE.read_text(encoding="utf-8")
    )
    checks["epistemic_module_once"] = epistemic_count == 1
    checks["epistemic_module_exact"] = (
        epistemic_source == EPISTEMIC_MODULE.read_text(encoding="utf-8")
    )
    checks["runtime_module_once"] = runtime_count == 1
    checks["runtime_module_exact"] = (
        runtime_source == expected_runtime
    )
    checks["harness_patch_once"] = harness_count == 1

    required_setdefaults = {
        "ARC3_SLM_ACTION_PRIOR": "1",
        "ARC3_SLM_ACTION_PRIOR_LIMIT": "3",
        "ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS": "30",
        "ARC3_EPISTEMIC_EFFECT_MODEL": "0",
        "ARC3_EPISTEMIC_CLICK_MODEL": "0",
        "ARC3_PHASE_FAILURE_GUARD": "1",
        "ARC3_PHASE_FAILURE_HINTS": "0",
        "ARC3_PHASE_FAILURE_HISTORY": "3",
        "ARC3_PHASE_FAILURE_MAX_KEYS": "128",
        "ARC3_PHASE_FAILURE_HINT_LIMIT": "2",
    }
    for name, value in required_setdefaults.items():
        marker = f'os.environ.setdefault("{name}", "{value}")'
        checks[f"{name.lower()}_once"] = notebook_text.count(marker) == 1
    checks["goal_verifier_default_on_once"] = (
        notebook_text.count(
            'setdefault("ARC3_GOAL_PREDICATE_VERIFIER", "1")'
        )
        == 1
    )
    checks["no_mod4_activation"] = (
        'setdefault("ARC3_PHASE_FAILURE_KEY_MODE"'
        not in notebook_text
    )
    checks["goal_activation_once"] = len(goal_activations) == 1
    checks["frontier_activation_once"] = len(frontier_activations) == 1
    checks["input_path_resolver_once"] = len(setup_sources) == 1
    checks["wheelhouse_marker_resolution"] = (
        '"requirements.lock"' in setup_source
    )
    checks["target_model_marker_resolution"] = (
        '"model.safetensors.index.json"' in setup_source
        and '"intel-qwen3.8-flash-next-w4a16-autoround"'
        in setup_source
    )
    checks["draft_model_marker_resolution"] = (
        '"albucino-qwen3-8-flash-next-drafter"' in setup_source
    )
    checks["source_bundle_marker_resolution"] = (
        '"benchmark_initial.pkl"' in setup_source
    )
    checks["input_resolution_fails_closed"] = (
        "Cannot unique-resolve ARC3 input" in setup_source
        and "/kaggle/input={available}" in setup_source
    )
    checks["competition_wheels_resolver_present"] = (
        "ARC_WHEELS_DIR = _resolve_arc3_named_dir(" in notebook_text
        and '"arc3-competition-wheels"' in notebook_text
        and '"--find-links",\n        str(ARC_WHEELS_DIR)' in notebook_text
    )
    checks["competition_environment_uses_resolved_mount"] = (
        'Path(ARC_WHEELS_DIR).parent / "environment_files"' in notebook_text
    )
    checks["phase_flags_in_frontier_activation"] = (
        'setdefault("ARC3_PHASE_FAILURE_GUARD", "1")'
        in frontier_activation
        and 'setdefault("ARC3_PHASE_FAILURE_HINTS", "0")'
        in frontier_activation
    )
    checks["goal_switch_in_goal_activation"] = (
        'setdefault("ARC3_GOAL_PREDICATE_VERIFIER", "1")'
        in goal_activation
    )
    checks["goal_status_artifact_declared"] = (
        "/kaggle/working/goal_predicate_verifier_status.json"
        in goal_activation
    )
    checks["top3_is_evidence_not_command"] = (
        "evidence, not command" in memory_source
        and "Next-level control candidate prior" in memory_source
    )
    checks["phase_guard_is_reversible"] = (
        "repeat it once more to override" in runtime_source
        or "one explicit immediate reissue" in notebook_text
    )
    checks["goal_predicate_action_blocked"] = (
        'runtime_globals["action"] = forbidden_action' in goal_source
        and "goal_fn must not execute environment actions" in goal_source
    )
    checks["world_model_exact_replay"] = (
        "validate_world_model" in epistemic_source
        and "exact" in epistemic_source.lower()
    )
    checks["no_submission_call"] = "competition_submit" not in notebook_text
    checks["no_kernel_push"] = not re.search(
        r"\bkaggle\s+kernels\s+push\b",
        notebook_text,
        re.IGNORECASE,
    )
    checks["no_polling_loop"] = not re.search(
        r"\bwhile\b[^\n]{0,120}\bkaggle\b",
        notebook_text,
        re.IGNORECASE,
    )

    errors: dict[str, str] = {}
    for label, text in (
        ("memory", memory_source),
        ("goal", goal_source),
        ("epistemic", epistemic_source),
        ("runtime", runtime_source),
    ):
        try:
            compile(text, f"<embedded-{label}>", "exec")
            checks[f"{label}_module_compiles"] = True
        except SyntaxError as exc:
            checks[f"{label}_module_compiles"] = False
            errors[label] = str(exc)
    for label, text in (
        ("goal_activation", goal_activation),
        ("frontier_activation", frontier_activation),
    ):
        try:
            compile(text, f"<{label}>", "exec")
            checks[f"{label}_compiles"] = True
        except SyntaxError as exc:
            checks[f"{label}_compiles"] = False
            errors[label] = str(exc)

    runtime_error = None
    prior: list[str] = []
    try:
        memory_namespace: dict[str, Any] = {}
        exec(compile(memory_source, "<composite-memory>", "exec"), memory_namespace)
        prior = memory_namespace["action_prior"](
            [
                {
                    "actions": [
                        "RIGHT",
                        "SPACE",
                        "RIGHT",
                        "MOUSE(ROW=1, COL=2)",
                    ]
                }
            ],
            3,
        )
        runtime_namespace: dict[str, Any] = {}
        exec(
            compile(runtime_source, "<composite-runtime>", "exec"),
            runtime_namespace,
        )
        config = runtime_namespace["RuntimeConfig"].from_env(
            {
                "ARC3_PHASE_FAILURE_GUARD": "1",
                "ARC3_PHASE_FAILURE_HINTS": "0",
                "ARC3_PHASE_FAILURE_HISTORY": "3",
                "ARC3_PHASE_FAILURE_MAX_KEYS": "128",
            }
        )
        checks["runtime_config_resolves_composite"] = (
            config.phase_failure_guard is True
            and config.phase_failure_hints is False
            and config.phase_failure_history == 3
            and config.phase_failure_max_keys == 128
            and config.phase_failure_key_mode == "context"
        )
        checks["top3_prior_runtime_ok"] = prior == ["RIGHT", "INTERACT"]
    except Exception as exc:
        runtime_error = repr(exc)
        checks["runtime_config_resolves_composite"] = False
        checks["top3_prior_runtime_ok"] = False

    failed = [name for name, ok in checks.items() if not ok]
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(candidate_dir),
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "runtime_error": runtime_error,
        "compile_errors": errors,
        "top3_prior_smoke": prior,
        "ready_to_schedule_local_screen": not failed,
        "local_panel_evaluation_performed": False,
        "local_screen_passed": False,
        "local_panel_evaluation_blocker": (
            "No matched candidate run exists on public_full, stable_screen, "
            "hard_tail, parametric_25, or Skyfall, and the exact production "
            "serving stack cannot be deployed in the local 32 GiB vGPU."
        ),
        "ready_for_remote_dev": False,
        "remote_dev_blocker": (
            "The composite has no matched complete-engine or remote score; "
            "explicit user approval is required before any kernel push."
        ),
        "confirmed_delta_vs_30_23": 0.0,
        "claim_boundary": (
            "Static and component runtime integration only. This does not "
            "establish complete-game or hidden-score improvement."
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
