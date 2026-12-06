"""Static and wrapper validation for the AGI Boys plus tree candidate."""

from __future__ import annotations

import hashlib
import ast
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / "kaggle_kernels" / "arc3_agi_boys_tree_advisor"
CONTROL = ROOT / "kaggle_kernels" / "arc3_agi_boys_public_control"
NOTEBOOK = CANDIDATE / "arc3_agi_boys_tree_advisor.ipynb"
CONTROL_NOTEBOOK = CONTROL / "arc3_agi_boys_public_control.ipynb"
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
MODULE = ROOT / "src" / "arc3_tree_direction_advisor_modality.py"
MODEL = ROOT / "models" / "arc3_counterfactual_direction_effect_trees_v4.json"
INSERTION_INDEX = 39
OUTPUT = ROOT / "research" / "ARC3_AGI_BOYS_TREE_ADVISOR_VALIDATION.json"


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def function_args(tree: ast.AST, *, function_name: str) -> tuple[
    list[str], list[str]
]:
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == function_name:
            return (
                [arg.arg for arg in node.args.args],
                [arg.arg for arg in node.args.kwonlyargs],
            )
    raise RuntimeError(f"missing function {function_name}")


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
    host_tree = ast.parse(
        (
            CONTROL
            / ".."
            / ".."
            / "research"
            / "work"
            / "the_agi_boys_patched"
            / "ARC3-Inference"
            / "inference"
            / "agent"
            / "tool_agent.py"
        ).resolve().read_text(encoding="utf-8")
    )
    module_tree = ast.parse(module_text := MODULE.read_text(encoding="utf-8"))
    host_prompt = function_args(
        host_tree,
        function_name="_build_user_prompt",
    )
    host_session = function_args(
        host_tree,
        function_name="_ensure_session",
    )
    advisor_prompt = function_args(
        module_tree,
        function_name="prompt_with_advisor",
    )
    advisor_session = function_args(
        module_tree,
        function_name="ensure_session",
    )
    activation = "\n".join(
        source(cell)
        for cell in notebook["cells"]
        if "ARC3_TREE_DIRECTION_ADVISOR_STATUS" in source(cell)
    )
    all_source = "\n".join(source(cell) for cell in notebook["cells"])
    completed = subprocess.run(
        [sys.executable, "-m", "src.audit_arc3_tree_direction_advisor_runtime"],
        cwd=ROOT,
        env={
            **os.environ,
            "ARC3_TREE_ADVISOR_MODULE_PATH": str(MODULE),
        },
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    runtime = (
        json.loads(completed.stdout)
        if completed.returncode == 0
        else {"ok": False, "stderr": completed.stderr[-1000:]}
    )
    host_completed = subprocess.run(
        [sys.executable, "-m", "src.audit_arc3_agi_boys_tree_host_runtime"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    host_runtime = (
        json.loads(host_completed.stdout)
        if host_completed.returncode == 0
        else {"ok": False, "stderr": host_completed.stderr[-1000:]}
    )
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
            and manifest.get("single_treatment", {}).get(
                "skip_mouse_repeat"
            )
            is True
        ),
        "non_space_reorder_enabled": (
            "prefer_non_space_second=True" in activation
            and manifest.get("single_treatment", {}).get(
                "prefer_non_space_second"
            )
            is True
        ),
        "bounded_calls": (
            "max_calls_per_game=6" in activation
            and "max_calls_per_level=2" in activation
        ),
        "pure_numpy": all(
            token not in module_text
            for token in ("import torch", "import transformers", "import sklearn")
        ),
        "internet_disabled": metadata.get("enable_internet") is False,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "private_kernel": metadata.get("is_private") is True,
        "competition_attached": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "public_models_attached": all(
            source_name in (metadata.get("model_sources") or [])
            for source_name in (
                "dfranzen/intel-qwen3.8-flash-next-w4a16-autoround/Transformers/default/1",
                "dfranzen/albucino-qwen3-8-flash-next-drafter/Transformers/default/1",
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
        "runtime_audit": runtime.get("ok") is True,
        "runtime_top2": runtime.get("checks", {}).get("top2_exact") is True,
        "runtime_fail_open": runtime.get("checks", {}).get("fail_open") is True,
        "agi_boys_host_runtime_audit": host_runtime.get("ok") is True,
        "agi_boys_host_runtime_triggered": (
            host_runtime.get("checks", {}).get("triggered_injection") is True
        ),
        "host_tool_agent_prompt_signature_matches": (
            host_prompt == (["self", "action_num"], [
                "valid_actions",
                "current_frame",
                "history_entries",
                "previous_step_summary",
            ])
        ),
        "host_tool_agent_session_signature_matches": (
            host_session == (["self", "state_path"], [])
        ),
        "advisor_wrapper_signatures_match_host": (
            advisor_prompt == host_prompt
            and advisor_session == host_session
        ),
        "advisor_wraps_real_tool_agent_hooks": (
            "agent.ToolAgent._build_user_prompt" in module_text
            and "agent.ToolAgent._ensure_session" in module_text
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
        "runtime_audit": runtime,
        "host_runtime_audit": host_runtime,
        "claim_boundary": (
            "Local static and ToolAgent wrapper evidence only. The AGI Boys "
            "v83 public score is source evidence, not a score claim for this "
            "treatment. Remote dev is not authorized."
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
