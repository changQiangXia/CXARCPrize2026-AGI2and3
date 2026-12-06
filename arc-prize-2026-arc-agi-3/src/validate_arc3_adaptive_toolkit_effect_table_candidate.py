"""Fail-closed validation for H85 effect-table candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

import nbformat

from src.build_arc3_adaptive_toolkit_candidate import _public_sources
from src.build_arc3_adaptive_toolkit_effect_table_candidate import (
    CONTROL_NOTEBOOK,
    CONTROL_NOTEBOOK_SHA256,
    KERNEL_ID,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    _activation_source,
    build_notebook,
    effect_table_source,
    extended_runtime_sha256,
    extended_runtime_source,
    extended_tools_sha256,
    extended_tools_source,
)
from src.build_arc3_composite_candidate import sha256, source
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    ORIGINAL_CANDIDATE,
    ORIGINAL_NOTEBOOK_SHA256,
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)
from src.validate_arc3_adaptive_floor_stable_restore_candidate import (
    _compile_payload,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_ADAPTIVE_TOOLKIT_EFFECT_TABLE_VALIDATION.json"
)
DEFAULT_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_click_guard_vs_effect_table_dev_1p.json"
)
RUNTIME_CHECK = ROOT / "research" / "ARC3_EFFECT_TABLE_RUNTIME_20261030.json"


def validate(
    candidate_dir: Path = OUTPUT_DIR,
    *,
    plan_path: Path = DEFAULT_PLAN,
    output: Path | None = None,
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    notebook_path = candidate_dir / NOTEBOOK_NAME
    metadata_path = candidate_dir / "kernel-metadata.json"
    manifest_path = candidate_dir / "candidate_manifest.json"
    readme_path = candidate_dir / "README.md"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    original = json.loads(ORIGINAL_CANDIDATE.read_text(encoding="utf-8"))
    expected = build_notebook()
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    runtime_check = json.loads(RUNTIME_CHECK.read_text(encoding="utf-8"))
    sources = [source(cell) for cell in notebook["cells"]]
    control_sources = [source(cell) for cell in control["cells"]]
    all_source = "\n".join(sources)
    changed = [
        index
        for index, (left, right) in enumerate(zip(control_sources, sources))
        if left != right
    ]
    activation = sources[24] if len(sources) > 24 else ""
    tool_source, _ = _public_sources()
    tools_source = extended_tools_source()
    runtime_source = extended_runtime_source()
    compile_errors = []
    for index, (cell, text) in enumerate(zip(notebook["cells"], sources)):
        if cell.get("cell_type") != "code":
            continue
        error = _compile_payload(text)
        if error:
            compile_errors.append(f"cell {index}: {error}")
    try:
        nbformat.validate(nbformat.from_dict(notebook))
        nbformat_valid = True
    except Exception:
        nbformat_valid = False
    control_arm = plan["arms"]["control"]
    treatment_arm = plan["arms"]["treatment"]
    checks = {
        "h84_control_hash_unchanged": (
            sha256(CONTROL_NOTEBOOK) == CONTROL_NOTEBOOK_SHA256
        ),
        "original_scored_notebook_hash_unchanged": (
            sha256(ORIGINAL_CANDIDATE) == ORIGINAL_NOTEBOOK_SHA256
        ),
        "candidate_matches_deterministic_builder": notebook == expected,
        "same_cell_count": len(sources) == len(control_sources),
        "only_title_tools_runtime_activation_changed": changed == [0, 22, 23, 24],
        "activation_byte_exact": activation == _activation_source(),
        "tools_are_exact_extension": (
            sources[22]
            == "%%writefile /kaggle/arc3_adaptive_tools.py\n" + tools_source
        ),
        "runtime_is_exact_extension": (
            sources[23]
            == "%%writefile /kaggle/arc3_adaptive_runtime.py\n"
            + runtime_source
        ),
        "public_tools_prefix_preserved": (
            tools_source == tool_source.rstrip() + "\n" + effect_table_source()
        ),
        "tools_source_hash_exact": (
            hashlib.sha256(tools_source.encode("utf-8")).hexdigest()
            == extended_tools_sha256()
        ),
        "runtime_source_hash_exact": (
            hashlib.sha256(runtime_source.encode("utf-8")).hexdigest()
            == extended_runtime_sha256()
        ),
        "effect_table_custom_guidance": (
            "EFFECT_TABLE_GUIDANCE" in runtime_source
            and "call effect_table()" in runtime_source
        ),
        "effect_table_bound_in_runtime": (
            'runtime_globals["effect_table"] = _bound_effect_table'
            in runtime_source
        ),
        "effect_table_read_only": (
            re.search(
                r"(?<![A-Za-z0-9_])action\s*\(",
                effect_table_source(),
            )
            is None
            and "runtime_globals" not in effect_table_source()
        ),
        "click_guard_preserved": all_source.count(
            'ARC3_CLICK_COORDINATE_CAP"] ='
        )
        == 1,
        "repeat_guard_preserved": all_source.count(
            'ARC3_REPEAT_STATE_GUARD"] = "1"'
        )
        == 1,
        "level1_noop_guard_preserved": all_source.count(
            'ARC3_NOOP_REPEAT_GUARD"] = "1"'
        )
        == 1,
        "scoring_prompt_preserved_once": all_source.count(
            'ARC3_SYSTEM_PROMPT_PREFIX"] ='
        )
        == 1,
        "toolkit_install_once": all_source.count(
            "_adaptive_runtime.install("
        )
        == 1,
        "runtime_behavior_check_ok": runtime_check.get("ok") is True,
        "runtime_repeat_exact": runtime_check.get("checks", {}).get(
            "repeat_action_effect_exact"
        )
        is True,
        "runtime_novel_exact": runtime_check.get("checks", {}).get(
            "novel_detected"
        )
        is True,
        "runtime_no_action_helper": runtime_check.get("checks", {}).get(
            "no_runtime_error"
        )
        is True,
        "scored_memory_byte_exact": (
            _memory_source(notebook) == _memory_source(original)
        ),
        "control_memory_byte_exact": (
            _memory_source(notebook) == _memory_source(control)
        ),
        "scored_harness_patch_byte_exact": (
            _extract_uncompressed_writefile_hash(
                notebook,
                "/kaggle/harness-changes.patch",
            )
            == _extract_uncompressed_writefile_hash(
                original,
                "/kaggle/harness-changes.patch",
            )
        ),
        "control_harness_patch_byte_exact": (
            _extract_uncompressed_writefile_hash(
                notebook,
                "/kaggle/harness-changes.patch",
            )
            == _extract_uncompressed_writefile_hash(
                control,
                "/kaggle/harness-changes.patch",
            )
        ),
        "scored_gameplay_policy_exact": (
            _policy_spans(notebook) == _policy_spans(original)
        ),
        "control_gameplay_policy_exact": (
            _policy_spans(notebook) == _policy_spans(control)
        ),
        "code_cells_compile": not compile_errors,
        "nbformat_valid": nbformat_valid,
        "notebook_under_limit": notebook_path.stat().st_size < 1_000_000,
        "metadata_kernel_id_exact": metadata.get("id") == KERNEL_ID,
        "metadata_private": metadata.get("is_private") is True,
        "metadata_offline": metadata.get("enable_internet") is False,
        "metadata_rtx": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "metadata_byod_digest_pinned": str(
            metadata.get("docker_image", "")
        ).startswith("gcr.io/kaggle-private-byod/python@sha256:"),
        "no_competition_submit_call": (
            "competitions submit" not in all_source
            and "competition_submit(" not in all_source
        ),
        "manifest_control_hash": manifest["control"]["notebook_sha256"]
        == CONTROL_NOTEBOOK_SHA256,
        "manifest_source_hashes": (
            manifest["single_treatment"]["tools_source_sha256"]
            == extended_tools_sha256()
            and manifest["single_treatment"]["runtime_source_sha256"]
            == extended_runtime_sha256()
        ),
        "manifest_notebook_hash": manifest["files"]["notebook"]["sha256"]
        == sha256(notebook_path),
        "manifest_metadata_hash": manifest["files"]["metadata"]["sha256"]
        == sha256(metadata_path),
        "manifest_readme_hash": manifest["files"]["readme"]["sha256"]
        == sha256(readme_path),
        "artifact_does_not_grant_remote_actions": all(
            value is False
            for value in manifest["authorization"].values()
        ),
        "plan_control_is_h84": (
            control_arm["kernel"]
            == "intoxicatinglips/arc3-adaptive-toolkit-click-guard"
            and control_arm["notebook_sha256"] == CONTROL_NOTEBOOK_SHA256
        ),
        "plan_treatment_is_h85": (
            treatment_arm["kernel"] == KERNEL_ID
            and treatment_arm["notebook_sha256"] == sha256(notebook_path)
        ),
        "plan_is_one_pass": (
            plan["panel"] == "dev_default_10"
            and plan["target_passes"] == 1
            and plan["seeds"] == [0]
        ),
        "plan_does_not_authorize_remote_actions": all(
            value is False
            for value in plan["authorization"].values()
        ),
    }
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "candidate_dir": str(candidate_dir),
        "control_notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        "candidate_notebook_sha256": sha256(notebook_path),
        "candidate_notebook_bytes": notebook_path.stat().st_size,
        "changed_cell_indices": changed,
        "tools_source_sha256": extended_tools_sha256(),
        "runtime_source_sha256": extended_runtime_sha256(),
        "compile_errors": compile_errors,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_dev_request": not failed,
        "confirmed_delta_vs_h84": 0.0,
        "claim_boundary": (
            "Composite package and deterministic read-only helper behavior "
            "only. No remote dev or score exists."
        ),
    }
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--plan", type=Path, default=DEFAULT_PLAN)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(
        args.candidate_dir,
        plan_path=args.plan,
        output=args.output,
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
