"""Fail-closed validation for the stable image-restore treatment."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
from typing import Any

import nbformat

from src.build_arc3_adaptive_floor_stable_restore_candidate import (
    CONTROL_NOTEBOOK,
    CONTROL_NOTEBOOK_SHA256,
    KERNEL_ID,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    STABLE_RESTORE_MODULE,
    _stable_activation_source,
    build_notebook,
)
from src.build_arc3_composite_candidate import sha256, source
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT
    / "research"
    / "ARC3_ADAPTIVE_FLOOR_STABLE_RESTORE_VALIDATION.json"
)
BASE_ADAPTIVE_MODULE_SHA256 = (
    "9f1650d3be90d6cab4feead078e2480267a89a139ee99ab73b757aa8b043bb23"
)


def _writefile_source(text: str, target: str) -> str:
    marker = f"%%writefile {target}\n"
    if not text.startswith(marker):
        raise ValueError(f"cell does not write {target}")
    return text[len(marker) :]


def _compile_payload(text: str) -> str | None:
    if text.startswith("%%writefile"):
        first_line, _, payload = text.partition("\n")
        target = first_line.removeprefix("%%writefile").strip()
        if not target.endswith(".py"):
            return None
        text = payload
    if any(
        line.lstrip().startswith(("!", "%"))
        for line in text.splitlines()
        if line.strip()
    ):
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
    wrapper_matches = [
        index
        for index, text in enumerate(candidate_sources)
        if text.startswith(
            "%%writefile /kaggle/arc3_adaptive_stable_restore.py\n"
        )
    ]
    activation_matches = [
        index
        for index, text in enumerate(candidate_sources)
        if text == _stable_activation_source() + "\n"
    ]
    wrapper_index = wrapper_matches[0] if len(wrapper_matches) == 1 else -1
    activation_index = (
        activation_matches[0] if len(activation_matches) == 1 else -1
    )
    wrapper_source = (
        _writefile_source(
            candidate_sources[wrapper_index],
            "/kaggle/arc3_adaptive_stable_restore.py",
        )
        if wrapper_index >= 0
        else ""
    )
    base_adaptive_matches = [
        text
        for text in candidate_sources
        if text.startswith(
            "%%writefile /kaggle/arc3_adaptive_context_budget.py\n"
        )
    ]
    base_adaptive_source = (
        _writefile_source(
            base_adaptive_matches[0],
            "/kaggle/arc3_adaptive_context_budget.py",
        )
        if len(base_adaptive_matches) == 1
        else ""
    )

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

    activation = (
        candidate_sources[activation_index]
        if activation_index >= 0
        else ""
    )
    checks = {
        "v1_control_hash_unchanged": (
            sha256(CONTROL_NOTEBOOK) == CONTROL_NOTEBOOK_SHA256
        ),
        "candidate_matches_deterministic_builder": notebook == expected,
        "exactly_one_cell_added": (
            len(candidate_sources) == len(control_sources) + 1
        ),
        "wrapper_cell_unique": len(wrapper_matches) == 1,
        "activation_cell_unique": len(activation_matches) == 1,
        "wrapper_precedes_activation": (
            wrapper_index >= 0
            and activation_index == wrapper_index + 1
        ),
        "stable_module_byte_exact": wrapper_source
        == STABLE_RESTORE_MODULE.read_text(encoding="utf-8"),
        "base_adaptive_module_unique": len(base_adaptive_matches) == 1,
        "base_adaptive_module_byte_exact": hashlib.sha256(
            base_adaptive_source.encode("utf-8")
        ).hexdigest()
        == BASE_ADAPTIVE_MODULE_SHA256,
        "stable_install_present_once": activation.count(
            "_floor_stable_restore.install()"
        )
        == 1,
        "stable_install_precedes_adaptive_install": (
            activation.index("_floor_stable_restore.install()")
            < activation.index("_floor_budget.install(")
        ),
        "breaker_install_follows_adaptive_install": (
            activation.index("_floor_budget.install(")
            < activation.index("_floor_breaker.install(")
        ),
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
        "image_floor_remains_four": (
            '"ARC3_ADAPTIVE_IMAGE_MIN_SCALE": "4"' in activation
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
        "manifest_module_hash": manifest["single_treatment"][
            "module_sha256"
        ]
        == sha256(STABLE_RESTORE_MODULE),
        "manifest_churn_evidence": (
            manifest["single_treatment"]["observed_progress_restores"] == 22
            and manifest["single_treatment"]["reversed_within_5_turns"] == 18
            and manifest["single_treatment"]["reversed_within_10_turns"] == 21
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
        "wrapper_cell_index": wrapper_index,
        "activation_cell_index": activation_index,
        "compile_errors": compile_errors,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_dev_request": not failed,
        "confirmed_delta_vs_adaptive_floor_v1": 0.0,
        "claim_boundary": (
            "Static and fixed-trace evidence only. No remote dev or score "
            "exists for the stable-restore candidate."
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
