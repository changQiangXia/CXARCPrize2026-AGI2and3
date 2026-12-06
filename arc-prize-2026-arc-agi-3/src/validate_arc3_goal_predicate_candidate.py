"""Static readiness checks for the observed-goal predicate candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_memory_goalpred_fork_retry_frontier_epistemic_lean"
)
NOTEBOOK = (
    CANDIDATE_DIR
    / "candidate_duck_memory_fork_retry_frontier_epistemic.ipynb"
)
METADATA = CANDIDATE_DIR / "kernel-metadata.json"
MANIFEST = CANDIDATE_DIR / "candidate_manifest.json"
GOAL_MODULE = ROOT / "src" / "arc3_goal_predicate_verifier.py"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def one_cell_source(notebook: dict[str, Any], marker: str) -> str:
    matches = [
        source(cell)
        for cell in notebook.get("cells", [])
        if source(cell).startswith(marker)
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"expected exactly one cell starting with {marker!r}"
        )
    return matches[0][len(marker) :]


def validate(
    candidate_dir: Path = CANDIDATE_DIR,
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    notebook_path = candidate_dir / NOTEBOOK.name
    metadata_path = candidate_dir / METADATA.name
    manifest_path = candidate_dir / MANIFEST.name
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    notebook_text = "\n".join(source(cell) for cell in notebook["cells"])
    module_source = one_cell_source(
        notebook,
        "%%writefile /kaggle/arc3_goal_predicate_verifier.py\n",
    )
    activation_matches = [
        source(cell)
        for cell in notebook["cells"]
        if "GOAL_PREDICATE_VERIFIER_STATUS" in source(cell)
        and "goal_predicate_verifier_status.json" in source(cell)
    ]
    activation = activation_matches[0] if len(activation_matches) == 1 else ""
    harness_patch = one_cell_source(
        notebook,
        "%%writefile /kaggle/harness-changes.patch\n",
    )
    checks: dict[str, bool] = {}

    checks["correct_competition"] = (
        metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"]
    )
    checks["correct_code_file"] = metadata.get("code_file") == notebook_path.name
    checks["private_kernel"] = bool(metadata.get("is_private"))
    checks["gpu_enabled"] = bool(metadata.get("enable_gpu"))
    checks["internet_disabled"] = not bool(metadata.get("enable_internet"))
    checks["rtx_pro_6000"] = metadata.get("machine_shape") == "NvidiaRtxPro6000"
    checks["notebook_hash_matches"] = (
        manifest["files"]["notebook"]["sha256"] == sha256(notebook_path)
    )
    checks["metadata_hash_matches"] = (
        manifest["files"]["metadata"]["sha256"] == sha256(metadata_path)
    )
    checks["goal_module_hash_matches"] = (
        manifest["files"]["goal_module"]["sha256"] == sha256(GOAL_MODULE)
    )
    checks["goal_module_embedded_exactly"] = (
        module_source == GOAL_MODULE.read_text(encoding="utf-8")
    )
    checks["goal_activation_once"] = len(activation_matches) == 1
    checks["single_variable_flag"] = manifest.get("single_variable") is True
    checks["base_candidate_is_lean"] = manifest.get("base_candidate") == (
        "candidate_duck_memory_fork_retry_frontier_epistemic_lean"
    )
    checks["goal_switch_default_on"] = (
        'setdefault("ARC3_GOAL_PREDICATE_VERIFIER", "1")' in activation
    )
    checks["prompt_cache_stable_no_duplicate"] = (
        'isinstance(current, str) and PROMPT in current' in module_source
    )
    checks["matched_control_declared"] = (
        manifest.get("gates", {}).get("matched_control")
        == "ARC3_GOAL_PREDICATE_VERIFIER=0"
    )
    checks["learned_priors_disabled"] = (
        '"ARC3_EPISTEMIC_EFFECT_MODEL": "0"' in json.dumps(manifest)
        and '"ARC3_EPISTEMIC_CLICK_MODEL": "0"' in json.dumps(manifest)
    )
    checks["goal_prompt_explicit"] = (
        "OBSERVED GOAL PREDICATE VERIFIER" in module_source
        and "validate_goal_predicate" in module_source
    )
    checks["earliest_counterexample"] = (
        "first_counterexample" in module_source
        and 'key=lambda item: item["transition_index"]' in module_source
    )
    checks["boundary_and_negative_counts"] = (
        "boundary_observations" in module_source
        and "negative_observations" in module_source
        and "insufficient_boundary_support" in module_source
        and "insufficient_negative_support" in module_source
    )
    checks["two_boundary_default"] = (
        "min_boundaries=2" in module_source
        and "max(2, min(32, int(min_boundaries)))" in module_source
        and "one-boundary or low-negative" in module_source
    )
    checks["ten_negative_default"] = (
        "min_negatives=10" in module_source
        and "max(10, min(256, int(min_negatives)))" in module_source
    )
    checks["blocking_reasons_reported"] = (
        '"blocking_reasons": blocking_reasons' in module_source
        and '"ready_for_goal_planning": not blocking_reasons' in module_source
    )
    checks["current_frame_checked"] = (
        "current_satisfied" in module_source
        and "_episodic_grid_at()" in module_source
    )
    checks["planning_scope_is_cross_level"] = (
        '"game_history_cross_level"' in module_source
        and '"single_level_diagnostic"' in module_source
        and '"single_level_diagnostic_only"' in module_source
    )
    checks["history_window_is_level_scoped"] = (
        "actual_level != history_level" in module_source
        and "history.clear()" in module_source
        and 'int(item.get("level_before") or 1) != current_level'
        in module_source
    )
    checks["stale_level_cannot_be_ready"] = (
        "current_scope_matches" in module_source
        and "stale_level_scope" in module_source
    )
    checks["predicate_action_blocked"] = (
        'runtime_globals["action"] = forbidden_action' in module_source
        and "goal_fn must not execute environment actions" in module_source
    )
    checks["large_bootstrap_uses_script"] = (
        "_sandbox_bootstrap.py" in harness_patch
        and '"-I", "-S", bootstrap_path' in harness_patch
    )
    checks["status_artifact_declared"] = (
        "/kaggle/working/goal_predicate_verifier_status.json" in activation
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
    compile_error: str | None = None
    activation_compile_error: str | None = None
    try:
        compile(module_source, "<embedded-goal-verifier>", "exec")
        checks["goal_module_compiles"] = True
    except SyntaxError as exc:
        checks["goal_module_compiles"] = False
        compile_error = str(exc)
    try:
        compile(activation, "<goal-activation>", "exec")
        checks["goal_activation_compiles"] = True
    except SyntaxError as exc:
        checks["goal_activation_compiles"] = False
        activation_compile_error = str(exc)

    failed = [name for name, ok in checks.items() if not ok]
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(candidate_dir),
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_local_ab": not failed,
        "ready_for_remote_dev": False,
        "remote_dev_blocker": (
            "No matched public-game goal-predicate passes exist; explicit user "
            "approval is required before any kernel push."
        ),
        "goal_module_compile_error": compile_error,
        "goal_activation_compile_error": activation_compile_error,
    }
    target = (
        output
        or ROOT / "research" / "ARC3_GOAL_PREDICATE_CANDIDATE_READINESS.json"
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, default=CANDIDATE_DIR)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = validate(args.candidate, output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
