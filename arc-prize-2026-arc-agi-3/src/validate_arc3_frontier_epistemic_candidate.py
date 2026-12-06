"""Static readiness checks for the ARC3 goal-first epistemic candidate."""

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


CANDIDATE_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_memory_fork_retry_frontier_epistemic"
)
NOTEBOOK = (
    CANDIDATE_DIR
    / "candidate_duck_memory_fork_retry_frontier_epistemic.ipynb"
)
METADATA = CANDIDATE_DIR / "kernel-metadata.json"
MANIFEST = CANDIDATE_DIR / "candidate_manifest.json"
MODULE = ROOT / "src" / "arc3_epistemic_controller.py"
EFFECT_MODEL = (
    ROOT / "models" / "arc3_counterfactual_effect_logistic_v1.json"
)
CLICK_MODEL = ROOT / "models" / "arc3_click_effect_extratrees_v1.json"

TOOLS = (
    "object_roles",
    "goal_hypotheses",
    "hierarchical_lookup",
    "route_table",
    "retrieve_similar_objects",
    "forecast_effect",
    "candidate_actions",
    "supervisor_status",
    "validate_world_model",
    "counterfactual_effect_scores",
    "counterfactual_click_scores",
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _module_source(notebook: dict[str, Any]) -> str:
    marker = "%%writefile /kaggle/arc3_epistemic_controller.py\n"
    matching = [
        source(cell)
        for cell in notebook.get("cells", [])
        if source(cell).startswith(marker)
    ]
    if len(matching) != 1:
        raise RuntimeError(
            f"expected one epistemic module cell, found {len(matching)}"
        )
    return matching[0][len(marker) :]


def _activation_source(notebook: dict[str, Any]) -> str:
    matching = [
        source(cell)
        for cell in notebook.get("cells", [])
        if "ARC3_EPISTEMIC_CONTROLLER_STATUS" in source(cell)
        and "epistemic_controller_install.json" in source(cell)
    ]
    if len(matching) != 1:
        raise RuntimeError(
            f"expected one epistemic activation cell, found {len(matching)}"
        )
    return matching[0]


def _click_model_payload() -> dict[str, Any]:
    raw = json.loads(CLICK_MODEL.read_text(encoding="utf-8"))
    return {
        key: raw[key]
        for key in (
            "schema_version",
            "created_at",
            "model",
            "training_records",
            "feature_names",
            "trees",
            "training_policy",
            "claim_boundary",
        )
    }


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
    module_source = _module_source(notebook)
    activation = _activation_source(notebook)
    local_module = MODULE.read_text(encoding="utf-8")
    notebook_text = "\n".join(source(cell) for cell in notebook["cells"])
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
    checks["epistemic_hash_matches"] = (
        manifest["files"]["epistemic_module"]["sha256"] == sha256(MODULE)
    )
    checks["effect_model_hash_matches"] = (
        manifest["files"]["effect_model"]["sha256"] == sha256(EFFECT_MODEL)
    )
    marker = "%%writefile /kaggle/arc3_click_effect_model.json\n"
    model_cells = [
        source(cell)
        for cell in notebook.get("cells", [])
        if source(cell).startswith(marker)
    ]
    checks["click_model_cell_present"] = len(model_cells) == 1
    checks["click_model_embedded_exactly"] = (
        len(model_cells) == 1
        and json.loads(model_cells[0][len(marker) :])
        == _click_model_payload()
    )
    checks["click_model_hash_matches"] = (
        manifest["files"]["click_model"]["sha256"] == sha256(CLICK_MODEL)
    )
    checks["epistemic_module_embedded_exactly"] = module_source == local_module
    checks["base_frontier_present"] = (
        "ARC3_FRONTIER_CONTROLLER_STATUS" in notebook_text
        and "candidate_duck_memory_fork_retry_frontier" in str(manifest)
    )
    checks["all_epistemic_tools_installed"] = all(
        f'runtime_globals["{tool}"]' in module_source for tool in TOOLS
    )
    checks["goal_first_hypotheses_present"] = (
        "competing goal hypotheses" in notebook_text
        and "Keep at least one alternative" in module_source
    )
    checks["functional_roles_from_relative_motion"] = (
        "object-relative motion" in notebook_text
        and "_epistemic_movement" in module_source
    )
    checks["hierarchical_backoff_present"] = all(
        level in module_source
        for level in (
            "K4_full_phase_action",
            "K3_interior_phase_action",
            "K2_interior_action",
            "K1_object_signature_action",
            "K0_recent_effect_action",
            "Kminus1_action",
        )
    )
    checks["candidate_generation_is_advisory"] = (
        "Candidate generation is advisory" in module_source
    )
    checks["supervisor_is_advisory"] = (
        "Advisory only. Do not reset or stop" in module_source
    )
    checks["world_model_replay_gate_present"] = (
        "ready_for_planning" in module_source
        and "exact replay" in module_source
    )
    checks["counterfactual_effect_model_advisory"] = (
        "official_public_counterfactual_logistic_v1" in module_source
        and "never an autonomous policy" in module_source
    )
    checks["counterfactual_click_model_advisory"] = (
        "official_public_click_extratrees_v1" in module_source
        and "autonomous" in module_source
        and "click policy" in module_source
    )
    checks["phase_machine_present"] = all(
        phase in module_source
        for phase in ("BOOTSTRAP", "EXPLORE", "EXPLOIT", "RECOVER", "FINALIZE")
    )
    checks["prediction_queue_authority_explicit"] = (
        "Prediction-checked action queues remain authoritative" in module_source
    )
    checks["no_autonomous_action_call"] = not re.search(
        r"\bruntime_globals\[[\"']action[\"']\]\s*=",
        module_source,
    )
    checks["no_training_stack"] = not any(
        item in module_source
        for item in ("import torch", "from torch", "optimizer.", "backward()")
    )
    checks["no_credentials"] = not any(
        item in notebook_text
        for item in ("KAGGLE_KEY", "KAGGLE_API_TOKEN", "kaggle.json")
    )
    checks["no_submission_call"] = "competition_submit" not in notebook_text
    checks["all_switches_explicit"] = all(
        switch in activation
        for switch in (
            "ARC3_EPISTEMIC_CONTROLLER",
            "ARC3_EPISTEMIC_ROLES",
            "ARC3_EPISTEMIC_GOALS",
            "ARC3_EPISTEMIC_ROUTING",
            "ARC3_EPISTEMIC_SUPERVISOR",
            "ARC3_EPISTEMIC_CANDIDATES",
            "ARC3_EPISTEMIC_WORLD_MODEL",
            "ARC3_EPISTEMIC_EFFECT_MODEL",
            "ARC3_EPISTEMIC_CLICK_MODEL",
        )
    )
    checks["status_artifacts_declared"] = (
        "/kaggle/working/epistemic_controller_install.json"
        in activation
        and "/kaggle/working/epistemic_controller_status.json" in activation
    )
    module_compile_error: str | None = None
    try:
        compile(module_source, "<embedded-epistemic-module>", "exec")
        compile(local_module, str(MODULE), "exec")
        checks["embedded_module_compiles"] = True
    except SyntaxError as exc:
        checks["embedded_module_compiles"] = False
        module_compile_error = str(exc)
    activation_compile_error: str | None = None
    try:
        compile(activation, "<epistemic-activation>", "exec")
        checks["activation_compiles"] = True
    except SyntaxError as exc:
        checks["activation_compiles"] = False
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
            "No matched public-game passes exist for this epistemic stack; "
            "explicit user approval is required before any kernel push."
        ),
        "module_compile_error": module_compile_error,
        "activation_compile_error": activation_compile_error,
    }
    target = output or (ROOT / "research" / "ARC3_EPISTEMIC_CANDIDATE_READINESS.json")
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
