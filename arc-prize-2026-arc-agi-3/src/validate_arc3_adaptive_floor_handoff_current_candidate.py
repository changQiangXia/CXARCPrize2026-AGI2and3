"""Fail-closed validation for H64 deterministic CURRENT repair."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import nbformat

from src.arc3_summary_current_normalizer import (
    normalize_current_line as module_normalize_current_line,
)
from src.build_arc3_adaptive_floor_handoff_current_candidate import (
    CONTROL_NOTEBOOK,
    CONTROL_NOTEBOOK_SHA256,
    KERNEL_ID,
    MESSAGE_ANCHOR,
    NORMALIZER_SOURCE,
    OUTPUT_DIR,
    NOTEBOOK_NAME,
    TOOL_AGENT_ANCHOR,
    _patch_cell_source,
    build_notebook,
)
from src.build_arc3_adaptive_floor_structured_summary_candidate import (
    HANDOFF_SUMMARY_PROMPT_PREFIX,
)
from src.build_arc3_composite_candidate import sha256, source
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)
from src.validate_arc3_adaptive_floor_stable_restore_candidate import (
    _compile_payload,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT
    / "research"
    / "ARC3_ADAPTIVE_FLOOR_HANDOFF_CURRENT_VALIDATION.json"
)
TOOL_AGENT_SOURCE = (
    ROOT
    / "research/work/dprime-patched/ARC3-Inference/inference/agent/tool_agent.py"
)


def _patched_tool_agent_text() -> str:
    original = TOOL_AGENT_SOURCE.read_text(encoding="utf-8")
    after_message = NORMALIZER_SOURCE + "\n\n\n" + MESSAGE_ANCHOR
    after_text = (
        '        text = _normalize_message_content('
        'message.get("content", "")).strip()\n'
        "        text = _arc3_normalize_summary_current(\n"
        "            text, self._last_step_summary\n"
        "        )\n"
        '        if message.get("tool_calls"):\n'
    )
    patched = original.replace(MESSAGE_ANCHOR, after_message, 1)
    return patched.replace(TOOL_AGENT_ANCHOR, after_text, 1)


def _normalizer_runtime_checks() -> dict[str, bool]:
    namespace: dict[str, Any] = {"re": re, "Any": Any}
    exec(NORMALIZER_SOURCE, namespace)
    normalize = namespace["_arc3_normalize_summary_current"]
    status = namespace["_arc3_summary_status"]
    same_summary = {
        "level": 8,
        "end_action_num": 142,
        "executed_count": 1,
        "executed_actions": ["LEFT"],
    }
    same = normalize(
        (
            "CURRENT: Level 8, progress completed; red gate is open.\n"
            "VERIFIED: key opened the gate."
        ),
        same_summary,
    )
    advanced = normalize(
        "CURRENT: still on the same level.\nVERIFIED: none.",
        {
            "level": 4,
            "end_action_num": 52,
            "executed_count": 1,
            "level_transition": True,
            "executed_actions": ["SPACE"],
        },
    )
    missing = normalize(
        "VERIFIED: no current line.",
        {
            "level": 2,
            "end_action_num": 10,
            "executed_count": 1,
            "executed_actions": ["DOWN"],
        },
    )
    return {
        "same_level_status": "status=SAME_LEVEL" in same,
        "same_level_repairs_progress": "progress completed"
        not in same.lower(),
        "same_level_preserves_fact": "red gate is open" in same,
        "packaged_matches_module": (
            same
            == module_normalize_current_line(
                (
                    "CURRENT: Level 8, progress completed; red gate is open.\n"
                    "VERIFIED: key opened the gate."
                ),
                same_summary,
            )
        ),
        "advanced_status": "status=LEVEL_ADVANCED" in advanced,
        "advanced_repairs_negation": "still on the same level"
        not in advanced.lower(),
        "missing_current_prepended": missing.startswith(
            "CURRENT: level 2, step 10, status=SAME_LEVEL"
        ),
        "stale_is_ignored": status({"stale": True}) is None,
    }


def validate(
    candidate_dir: Path = OUTPUT_DIR,
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    notebook_path = candidate_dir / NOTEBOOK_NAME
    metadata_path = candidate_dir / "kernel-metadata.json"
    manifest_path = candidate_dir / "candidate_manifest.json"
    readme_path = candidate_dir / "README.md"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    expected = build_notebook()
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    candidate_sources = [source(cell) for cell in notebook["cells"]]
    control_sources = [source(cell) for cell in control["cells"]]
    patch_matches = [
        index
        for index, text in enumerate(candidate_sources)
        if "ARC3_SUMMARY_CURRENT_NORMALIZER_APPLIED" in text
    ]
    patch_index = patch_matches[0] if len(patch_matches) == 1 else -1
    control_summary_patch = next(
        index
        for index, text in enumerate(control_sources)
        if "ARC3_STRUCTURED_SUMMARY_PATCH_APPLIED" in text
    )
    activation_matches = [
        index
        for index, text in enumerate(candidate_sources)
        if "ARC3_HANDOFF_SUMMARY_STATUS" in text
    ]
    activation_index = (
        activation_matches[0] if len(activation_matches) == 1 else -1
    )
    activation = (
        candidate_sources[activation_index] if activation_index >= 0 else ""
    )
    original_tool_agent = TOOL_AGENT_SOURCE.read_text(encoding="utf-8")
    patched_tool_agent = _patched_tool_agent_text()
    try:
        compile(patched_tool_agent, str(TOOL_AGENT_SOURCE), "exec")
        patched_source_compiles = True
    except SyntaxError:
        patched_source_compiles = False
    compile_errors = []
    for index, (cell, text) in enumerate(
        zip(notebook["cells"], candidate_sources)
    ):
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
    runtime_checks = _normalizer_runtime_checks()
    simulation = manifest.get("single_treatment", {}).get(
        "local_simulation",
        {},
    )
    checks = {
        "h63_control_hash_unchanged": (
            sha256(CONTROL_NOTEBOOK) == CONTROL_NOTEBOOK_SHA256
        ),
        "candidate_matches_deterministic_builder": notebook == expected,
        "exactly_one_cell_added": (
            len(candidate_sources) == len(control_sources) + 1
        ),
        "patch_cell_unique": len(patch_matches) == 1,
        "patch_cell_after_summary_patch": patch_index
        == control_summary_patch + 1,
        "patch_cell_byte_exact": (
            patch_index >= 0
            and candidate_sources[patch_index] == _patch_cell_source()
        ),
        "only_title_and_new_cell_changed": (
            [
                text
                for index, text in enumerate(candidate_sources)
                if index not in {0, patch_index}
            ]
            == [
                text
                for index, text in enumerate(control_sources)
                if index != 0
            ]
        ),
        "message_anchor_unique": original_tool_agent.count(MESSAGE_ANCHOR)
        == 1,
        "summary_text_anchor_unique": original_tool_agent.count(
            TOOL_AGENT_ANCHOR
        )
        == 1,
        "patched_harness_source_compiles": patched_source_compiles,
        "normalizer_runtime_checks": all(runtime_checks.values()),
        "handoff_prompt_preserved": (
            repr(HANDOFF_SUMMARY_PROMPT_PREFIX) in activation
        ),
        "h60_replacement_policy_preserved": activation.count(
            '"ARC3_SUMMARY_REPLACES_HISTORY": "1"'
        )
        == 1,
        "summary_thinking_disabled": activation.count(
            '"ARC3_SUMMARY_ENABLE_THINKING": "0"'
        )
        == 1,
        "summary_cap_preserved": activation.count(
            '"ARC3_SUMMARY_MAX_GEN": "12288"'
        )
        == 1,
        "solved_memory_byte_exact": (
            _memory_source(notebook) == _memory_source(control)
        ),
        "harness_patch_byte_exact": (
            _extract_uncompressed_writefile_hash(
                notebook,
                "/kaggle/harness-changes.patch",
            )
            == _extract_uncompressed_writefile_hash(
                control,
                "/kaggle/harness-changes.patch",
            )
        ),
        "gameplay_policy_env_exact": (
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
            "competitions submit"
            not in "\n".join(candidate_sources)
            and "competition_submit("
            not in "\n".join(candidate_sources)
        ),
        "manifest_control_hash": manifest["control"]["notebook_sha256"]
        == CONTROL_NOTEBOOK_SHA256,
        "dev_fact_gate": (
            simulation.get("dev", {}).get("fact_recall_delta", 0) > 0
            and simulation.get("dev", {}).get(
                "fact_recall_bootstrap_95",
                [-1, -1],
            )[0]
            > 0
        ),
        "holdout_fact_gate": (
            simulation.get("holdout", {}).get("fact_recall_delta", 0) > 0
            and simulation.get("holdout", {}).get(
                "fact_recall_bootstrap_95",
                [-1, -1],
            )[0]
            > 0
        ),
        "dev_length_gate": (
            simulation.get("dev", {}).get("summary_chars_delta", 999) < 60
        ),
        "holdout_length_gate": (
            simulation.get("holdout", {}).get(
                "summary_chars_delta",
                999,
            )
            < 60
        ),
        "dev_runtime_consistency": (
            simulation.get("dev", {})
            .get("runtime_consistency", {})
            .get("status_contradictions_after")
            == []
            and simulation.get("dev", {})
            .get("runtime_consistency", {})
            .get("contract_missing_after")
            == []
        ),
        "holdout_runtime_consistency": (
            simulation.get("holdout", {})
            .get("runtime_consistency", {})
            .get("status_contradictions_after")
            == []
            and simulation.get("holdout", {})
            .get("runtime_consistency", {})
            .get("contract_missing_after")
            == []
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
    }
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "candidate_dir": str(candidate_dir),
        "control_notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        "candidate_notebook_sha256": sha256(notebook_path),
        "candidate_notebook_bytes": notebook_path.stat().st_size,
        "patch_cell_index": patch_index,
        "activation_cell_index": activation_index,
        "runtime_checks": runtime_checks,
        "compile_errors": compile_errors,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_dev_request": not failed,
        "confirmed_delta_vs_handoff_summary": 0.0,
        "claim_boundary": (
            "Static/runtime-helper validation plus deterministic simulation "
            "on recorded summaries. No H64 remote dev or score exists."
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
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(args.candidate_dir, output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
