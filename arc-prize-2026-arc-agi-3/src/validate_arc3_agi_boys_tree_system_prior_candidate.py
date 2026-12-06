"""Validate the AGI Boys tree system-prior candidate."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_agi_boys_tree_system_prior_candidate import (
    CONTROL_NOTEBOOK,
    INSERTION_INDEX,
    OUTPUT_DIR,
    SYSTEM_BRIDGE_SOURCE,
)
from src.audit_arc3_agi_boys_tree_system_prior_runtime import (
    run_checks as host_runtime_checks,
)


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = OUTPUT_DIR
NOTEBOOK = CANDIDATE / "arc3_agi_boys_tree_system_prior.ipynb"
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
MODULE = ROOT / "src" / "arc3_tree_direction_advisor_modality.py"
MODEL = ROOT / "models" / "arc3_counterfactual_direction_effect_trees_v4.json"
OUTPUT = (
    ROOT
    / "research"
    / "ARC3_AGI_BOYS_TREE_SYSTEM_PRIOR_VALIDATION.json"
)


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    module_cells = [
        source(cell)
        for cell in notebook["cells"]
        if source(cell).startswith(
            "%%writefile /kaggle/arc3_tree_direction_advisor.py"
        )
    ]
    embedded = module_cells[0].split("\n", 1)[1] if module_cells else ""
    activation = "\n".join(
        source(cell)
        for cell in notebook["cells"]
        if "ARC3_TREE_DIRECTION_ADVISOR_STATUS" in source(cell)
    )
    all_source = "\n".join(source(cell) for cell in notebook["cells"])
    try:
        compile(activation, "<candidate-activation>", "exec")
        activation_compiles = True
    except SyntaxError:
        activation_compiles = False
    host_runtime = host_runtime_checks()
    checks = {
        "notebook_json": isinstance(notebook.get("cells"), list),
        "notebook_under_1mb": NOTEBOOK.stat().st_size < 1_000_000,
        "exact_cell_count": (
            len(notebook["cells"]) == len(control["cells"]) + 3
        ),
        "control_head_exact": all(
            source(notebook["cells"][index])
            == source(control["cells"][index])
            for index in range(1, INSERTION_INDEX)
        ),
        "control_tail_exact": all(
            source(notebook["cells"][INSERTION_INDEX + 3 + offset])
            == source(control["cells"][index])
            for offset, index in enumerate(
                range(INSERTION_INDEX, len(control["cells"]))
            )
        ),
        "inserted_markdown_first": (
            notebook["cells"][INSERTION_INDEX]["cell_type"] == "markdown"
        ),
        "exactly_one_module_cell": len(module_cells) == 1,
        "embedded_module_hash_exact": (
            hashlib.sha256(embedded.encode("utf-8")).hexdigest()
            == sha256(MODULE)
        ),
        "exactly_one_activation": (
            sum(
                "ARC3_TREE_DIRECTION_ADVISOR_STATUS" in source(cell)
                for cell in notebook["cells"]
            )
            == 1
        ),
        "activation_compiles": activation_compiles,
        "system_bridge_present": (
            "_SYSTEM_PRIOR_USER_RE" in activation
            and "_SYSTEM_PRIOR_ORDER_RE" in activation
            and "A private runtime prior ranks" in activation
        ),
        "system_bridge_hash_exact": (
            manifest.get("single_treatment", {}).get("bridge_sha256")
            == hashlib.sha256(
                SYSTEM_BRIDGE_SOURCE.encode("utf-8")
            ).hexdigest()
        ),
        "system_channel_declared": (
            manifest.get("single_treatment", {}).get("prompt_channel")
            == "system"
            and '_TREE_ADVISOR_STATUS["prompt_channel"] = "system"'
            in activation
        ),
        "bridge_fail_open": (
            "_tree_advisor_instance.min_margin = 2.0" in activation
            and '_TREE_ADVISOR_STATUS["prompt_channel"] = "fail_open"'
            in activation
        ),
        "tree_dataset_attached": (
            "intoxicatinglips/arc3-counterfactual-direction-trees-v1"
            in metadata.get("dataset_sources", [])
        ),
        "public_source_bundle_attached": (
            "dfranzen/taaf-kaggle-source-bundle-copy"
            in metadata.get("dataset_sources", [])
        ),
        "tree_model_mounted_by_name": (
            "arc3_counterfactual_direction_effect_trees_v4.json"
            in activation
        ),
        "model_file_present": MODEL.is_file(),
        "tree_margin_gate": "min_margin=0.04" in activation,
        "mouse_repeat_gate_enabled": (
            "skip_mouse_repeat=True" in activation
        ),
        "non_space_reorder_enabled": (
            "prefer_non_space_second=True" in activation
        ),
        "bounded_calls": (
            "max_calls_per_game=6" in activation
            and "max_calls_per_level=2" in activation
        ),
        "pure_numpy_module": all(
            token not in embedded
            for token in (
                "import torch",
                "import transformers",
                "import sklearn",
            )
        ),
        "internet_disabled": metadata.get("enable_internet") is False,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "private_kernel": metadata.get("is_private") is True,
        "competition_attached": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "public_models_attached": all(
            source_name in (metadata.get("model_sources") or [])
            for source_name in (
                "dfranzen/intel-qwen3.8-flash-next-w4a16-autoround/"
                "Transformers/default/1",
                "dfranzen/albucino-qwen3-8-flash-next-drafter/"
                "Transformers/default/1",
            )
        ),
        "rtx_pro_6000": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "local_authorization_closed": all(
            value is False
            for value in manifest.get("authorization", {}).values()
        ),
        "no_submission_call": all(
            token not in all_source
            for token in (
                "kaggle competitions submit",
                "competition_submit(",
                "/api/v1/competitions/submissions",
            )
        ),
        "no_credentials_embedded": all(
            token not in all_source
            for token in (
                "KAGGLE_API_TOKEN=",
                "KAGGLE_KEY=",
                "BEGIN RSA PRIVATE KEY",
                "BEGIN OPENSSH PRIVATE KEY",
            )
        ),
        "host_runtime_audit": host_runtime.get("ok") is True,
        "host_user_prior_absent": (
            host_runtime.get("checks", {}).get("user_prior_absent")
            is True
        ),
        "host_system_injection": (
            host_runtime.get("checks", {}).get(
                "triggered_system_injection"
            )
            is True
        ),
        "host_prior_removed": (
            host_runtime.get("checks", {}).get("novel_removes_prior")
            is True
        ),
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(CANDIDATE),
        "notebook_sha256": sha256(NOTEBOOK),
        "module_sha256": sha256(MODULE),
        "model_sha256": sha256(MODEL),
        "model_bytes": MODEL.stat().st_size,
        "checks": checks,
        "ok": all(checks.values()),
        "host_runtime_audit": host_runtime,
        "claim_boundary": (
            "Local static and actual-host mocked-probability validation only. "
            "The AGI Boys v83 score is source evidence, not a treatment score. "
            "Remote dev is not authorized."
        ),
    }
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
