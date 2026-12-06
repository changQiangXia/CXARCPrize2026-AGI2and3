"""Validate the exact memory-v3 vs adaptive-floor matched dev treatment."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
from pathlib import Path
from typing import Any

import nbformat

from src.build_arc3_composite_candidate import sha256, source
from src.build_arc3_memory_v3_adaptive_floor_candidate import (
    ADAPTIVE_MODULE,
    CIRCUIT_MODULE,
    CONTROL_NOTEBOOK,
    CONTROL_NOTEBOOK_SHA256,
    KERNEL_ID,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    _adaptive_activation_source,
    build_notebook,
)
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_MEMORY_V3_ADAPTIVE_FLOOR_VALIDATION.json"
)
CONTROL_INSERTION_INDEX = 21
EXPECTED_ENV = {
    "ARC3_ADAPTIVE_CONTEXT_BUDGET": "1",
    "ARC3_ADAPTIVE_CONTEXT_MIN_TOKENS": "65536",
    "ARC3_ADAPTIVE_CONTEXT_MAX_TOKENS": "118272",
    "ARC3_ADAPTIVE_CONTEXT_INITIAL_TOKENS": "106496",
    "ARC3_ADAPTIVE_CONTEXT_STEP_TOKENS": "8192",
    "ARC3_ADAPTIVE_DRAIN_MIN_TOKENS": "24576",
    "ARC3_ADAPTIVE_DRAIN_MAX_TOKENS": "58368",
    "ARC3_ADAPTIVE_DRAIN_RATIO": "0.49",
    "ARC3_ADAPTIVE_CONTEXT_ADJUST_TURNS": "2",
    "ARC3_ADAPTIVE_CACHE_HIT_LOW": "0.50",
    "ARC3_ADAPTIVE_CACHE_HIT_HEALTHY": "0.70",
    "ARC3_ADAPTIVE_CONTEXT_PROGRESS_TOKEN_HORIZON": "220000",
    "ARC3_ADAPTIVE_CONTEXT_PROGRESS_TURN_HORIZON": "8",
    "ARC3_ADAPTIVE_IMAGE_MIN_SCALE": "4",
    "ARC3_ADAPTIVE_IMAGE_MAX_SCALE": "10",
    "ARC3_ADAPTIVE_IMAGE_INITIAL_SCALE": "10",
    "ARC3_ADAPTIVE_IMAGE_SHARE_HIGH": "0.17",
    "ARC3_ADAPTIVE_IMAGE_SHARE_LOW": "0.10",
    "ARC3_ADAPTIVE_IMAGE_HIGH_SHARE_TURNS": "2",
    "ARC3_ADAPTIVE_IMAGE_DOWNGRADES_PER_LEVEL": "2",
    "ARC3_ADAPTIVE_IMAGE_RESTORE_COOLDOWN_TURNS": "4",
    "ARC3_ADAPTIVE_MAX_BUDGET_CHANGES_PER_LEVEL": "8",
    "ARC3_CALIBRATE_TEXT_TOKENS": "1",
    "ARC3_IMAGE_TOKEN_ESTIMATE": "1",
}


def _code_payload(text: str) -> str | None:
    if text.startswith("%%writefile"):
        text = "\n".join(text.splitlines()[1:])
    if any(
        line.lstrip().startswith(("!", "%"))
        for line in text.splitlines()
        if line.strip()
    ):
        return None
    return text


def _compile_cell_payload(text: str) -> str | None:
    text = _code_payload(text)
    if text is None:
        return None
    try:
        compile(
            text,
            "<notebook-cell>",
            "exec",
            flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT,
        )
    except SyntaxError as exc:
        return str(exc)
    return None


def _env_update(text: str) -> dict[str, str]:
    tree = ast.parse(text)
    matches: list[dict[str, str]] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "update"
            and node.args
            and isinstance(node.args[0], ast.Dict)
        ):
            values: dict[str, str] = {}
            for key, value in zip(node.args[0].keys, node.args[0].values):
                if not isinstance(key, ast.Constant) or not isinstance(
                    value,
                    ast.Constant,
                ):
                    continue
                values[str(key.value)] = str(value.value)
            matches.append(values)
    if len(matches) != 1:
        raise ValueError(f"expected one environment update, found {len(matches)}")
    return matches[0]


def _arc3_imports(text: str) -> set[str]:
    tree = ast.parse(text)
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("arc3_"):
                    modules.add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module.startswith("arc3_"):
                modules.add(node.module)
    return modules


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
    expected_sources = [source(cell) for cell in expected["cells"]]
    insertions = candidate_sources[
        CONTROL_INSERTION_INDEX : CONTROL_INSERTION_INDEX + 4
    ]
    inserted_text = "\n".join(insertions)
    all_text = "\n".join(candidate_sources)
    activation = insertions[3]

    try:
        activation_env = _env_update(activation)
    except (SyntaxError, ValueError):
        activation_env = {}
    inserted_arc3_imports: set[str] = set()
    for cell_text in insertions:
        payload = _code_payload(cell_text)
        if payload is None:
            continue
        inserted_arc3_imports.update(_arc3_imports(payload))

    compile_errors = []
    for offset, cell_text in enumerate(insertions):
        error = _compile_cell_payload(cell_text)
        if error:
            compile_errors.append(
                f"inserted cell {offset}: {error}"
            )
    try:
        nbformat.validate(nbformat.from_dict(notebook))
        nbformat_valid = True
    except Exception:
        nbformat_valid = False

    memory_equal = _memory_source(notebook) == _memory_source(control)
    patch_equal = _extract_uncompressed_writefile_hash(
        notebook,
        "/kaggle/harness-changes.patch",
    ) == _extract_uncompressed_writefile_hash(
        control,
        "/kaggle/harness-changes.patch",
    )
    policy_equal = _policy_spans(notebook) == _policy_spans(control)
    forbidden_active = sorted(
        key
        for key in activation_env
        if any(
            token in key
            for token in (
                "TOP3",
                "EVIDENCE",
                "EPISODIC",
                "RETRY",
                "NOOP",
                "PHASE",
                "PREDICTION",
                "EPISTEMIC",
                "GOAL",
                "TOOL_RISK",
                "SLM_ACTION",
            )
        )
    )

    checks = {
        "control_notebook_hash_unchanged": (
            sha256(CONTROL_NOTEBOOK) == CONTROL_NOTEBOOK_SHA256
        ),
        "candidate_matches_deterministic_builder": (
            notebook == expected and candidate_sources == expected_sources
        ),
        "exactly_four_cells_added": (
            len(candidate_sources) == len(control_sources) + 4
        ),
        "control_cells_before_insertion_exact": (
            candidate_sources[1:CONTROL_INSERTION_INDEX]
            == control_sources[1:CONTROL_INSERTION_INDEX]
        ),
        "control_cells_after_insertion_exact": (
            candidate_sources[CONTROL_INSERTION_INDEX + 4 :]
            == control_sources[CONTROL_INSERTION_INDEX:]
        ),
        "only_title_and_four_install_cells_changed": (
            candidate_sources[0] != control_sources[0]
            and len(insertions) == 4
        ),
        "breaker_module_byte_exact": (
            insertions[0]
            == "%%writefile /kaggle/arc3_composite_circuit_breaker.py\n"
            + CIRCUIT_MODULE.read_text(encoding="utf-8")
        ),
        "adaptive_module_byte_exact": (
            insertions[2]
            == "%%writefile /kaggle/arc3_adaptive_context_budget.py\n"
            + ADAPTIVE_MODULE.read_text(encoding="utf-8")
        ),
        "capture_precedes_adaptive_install": (
            "capture_methods(" in insertions[1]
            and "_CB_BASE_METHODS" in insertions[1]
            and insertions[1].index("capture_methods(")
            < activation.index("_floor_budget.install(")
        ),
        "breaker_install_follows_adaptive_install": (
            activation.index("_floor_budget.install(")
            < activation.index("_floor_breaker.install(")
        ),
        "activation_byte_exact": (
            activation == _adaptive_activation_source() + "\n"
        ),
        "activation_environment_exact": activation_env == EXPECTED_ENV,
        "no_forbidden_mechanism_environment": not forbidden_active,
        "only_breaker_and_adaptive_arc3_imports": (
            inserted_arc3_imports
            == {
                "arc3_composite_circuit_breaker",
                "arc3_adaptive_context_budget",
            }
        ),
        "inserted_cells_compile": not compile_errors,
        "solved_memory_byte_exact": memory_equal,
        "harness_patch_byte_exact": patch_equal,
        "gameplay_policy_env_exact": policy_equal,
        "no_learned_or_finetuning_code": not any(
            token in inserted_text
            for token in (
                ".backward(",
                "optimizer.step",
                "torch.optim",
                "peft.",
                "LoraConfig",
            )
        ),
        "no_competition_submit_call": (
            "competitions submit" not in all_text
            and "competition_submit(" not in all_text
        ),
        "nbformat_valid": nbformat_valid,
        "notebook_under_limit": notebook_path.stat().st_size < 1_000_000,
        "metadata_kernel_id_exact": metadata.get("id") == KERNEL_ID,
        "metadata_private": metadata.get("is_private") is True,
        "metadata_offline": metadata.get("enable_internet") is False,
        "metadata_gpu_enabled": metadata.get("enable_gpu") is True,
        "metadata_tpu_disabled": metadata.get("enable_tpu") is False,
        "metadata_rtx": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "metadata_byod_digest_pinned": str(
            metadata.get("docker_image", "")
        ).startswith("gcr.io/kaggle-private-byod/python@sha256:"),
        "metadata_competition_exact": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "manifest_control_hash": manifest["control"]["notebook_sha256"]
        == CONTROL_NOTEBOOK_SHA256,
        "manifest_memory_hash": manifest["base"]["memory_module_sha256"]
        == hashlib.sha256(
            _memory_source(notebook).encode("utf-8")
        ).hexdigest(),
        "manifest_patch_hash": manifest["base"]["harness_patch_sha256"]
        == _extract_uncompressed_writefile_hash(
            notebook,
            "/kaggle/harness-changes.patch",
        ),
        "manifest_treatment_budgets": (
            manifest["single_treatment"]["budget_tokens"]
            == [65_536, 118_272]
            and manifest["single_treatment"]["initial_budget_tokens"]
            == 106_496
            and manifest["single_treatment"]["image_scale"] == [4, 10]
            and manifest["single_treatment"]["drain_tokens"]
            == [24_576, 58_368]
        ),
        "manifest_no_hard_stops": (
            manifest["single_treatment"]["hard_action_stop"] is False
            and manifest["single_treatment"]["hard_token_stop"] is False
        ),
        "manifest_preservation_flags": all(
            manifest["preserved"].values()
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
        "inserted_cell_indices": list(
            range(CONTROL_INSERTION_INDEX, CONTROL_INSERTION_INDEX + 4)
        ),
        "activation_environment": activation_env,
        "forbidden_active_mechanisms": forbidden_active,
        "inserted_arc3_imports": sorted(inserted_arc3_imports),
        "compile_errors": compile_errors,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_matched_dev": not failed,
        "confirmed_delta_vs_30_23": 0.0,
        "claim_boundary": (
            "Exact startup-hardened memory-v3 control plus one bounded "
            "adaptive context/image allocation treatment. No remote score "
            "or competition submission is implied by this validation."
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
