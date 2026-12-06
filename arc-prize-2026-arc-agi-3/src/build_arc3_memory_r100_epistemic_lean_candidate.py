"""Build the epistemic lean candidate with 100-char reasoning memory tails."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from src.build_arc3_frontier_epistemic_lean_candidate import (
    build_metadata as build_lean_metadata,
    build_notebook as build_lean_notebook,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_memory_r100_fork_retry_frontier_epistemic_lean"
)
NOTEBOOK_NAME = "candidate_duck_memory_fork_retry_frontier_epistemic.ipynb"
MEMORY_ACTIVATION_MARKER = (
    'os.environ.setdefault("ARC3_SOLVED_LEVEL_MEMORY", "1")'
)
REASONING_LIMIT = "100"
EPISTEMIC_MODULE = ROOT / "src" / "arc3_epistemic_controller.py"
MEMORY_MODULE = ROOT / "src" / "solved_level_memory.py"
EFFECT_MODEL = (
    ROOT / "models" / "arc3_counterfactual_effect_logistic_v1.json"
)
CLICK_MODEL = ROOT / "models" / "arc3_click_effect_extratrees_v1.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def build_notebook() -> dict:
    notebook = build_lean_notebook()
    cells = copy.deepcopy(notebook["cells"])
    titles = [
        cell
        for cell in cells
        if source(cell).startswith(
            "# ARC3 Franzen Deterministic Epistemic Lean Arm"
        )
    ]
    if len(titles) != 1:
        raise RuntimeError("lean title cell must occur exactly once")
    titles[0]["source"] = lines(
        "# ARC3 Franzen Deterministic Epistemic Lean + R100 Memory\n\n"
        "This candidate changes one memory setting relative to the standalone "
        "deterministic epistemic lean arm: each solved-level reasoning tail is "
        "limited to its final 100 characters. The structured rule and winning "
        "action tail remain unchanged.\n\n"
        "The public prompt audit measured a 34.5% mean reduction of the solved-"
        "memory block and a 14.6% reduction of its maximum under this policy. "
        "This is a resource hypothesis, not evidence of a hidden-score gain.\n\n"
        "The frozen model, serving stack, memory lifecycle, early fork, level-1 "
        "retry, frontier controller, deterministic epistemic tools, prediction "
        "gate, and runtime guards are otherwise unchanged. Learned effect/click "
        "priors remain disabled. No remote dev or submission is performed.\n"
    )

    activations = [
        cell
        for cell in cells
        if MEMORY_ACTIVATION_MARKER in source(cell)
        and "install_solved_level_memory(" in source(cell)
    ]
    if len(activations) != 1:
        raise RuntimeError(
            "solved-memory activation cell must occur exactly once"
        )
    text = source(activations[0])
    if text.count(MEMORY_ACTIVATION_MARKER) != 1:
        raise RuntimeError(
            "solved-memory activation marker must occur exactly once"
        )
    replacement = (
        MEMORY_ACTIVATION_MARKER
        + "\n"
        + 'os.environ.setdefault("ARC3_SLM_REASONING_CHARS", "100")'
    )
    activations[0]["source"] = lines(
        text.replace(MEMORY_ACTIVATION_MARKER, replacement, 1)
    )
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict:
    metadata = build_lean_metadata()
    metadata["id"] = (
        "intoxicatinglips/"
        "arc3-memory-r100-epistemic-lean"
    )
    metadata["title"] = "ARC3 Memory R100 Epistemic Lean"
    metadata["code_file"] = NOTEBOOK_NAME
    return metadata


def build(output_dir: Path = OUTPUT_DIR, *, force: bool = False) -> dict:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    manifest_path = output_dir / "candidate_manifest.json"
    if not force and any(
        path.exists()
        for path in (notebook_path, metadata_path, manifest_path)
    ):
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    notebook = build_notebook()
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "base_candidate": (
            "candidate_duck_memory_fork_retry_frontier_epistemic_lean"
        ),
        "base_score": 30.23,
        "mechanism": [
            "all deterministic frontier evidence and runtime layers",
            "functional object roles and competing goal hypotheses",
            "hierarchical effect lookup and deterministic scene routing",
            "bounded candidate generation and advisory supervisor",
            "observed-history world-model replay verifier",
            "learned effect and click priors embedded but disabled",
            "100-character final reasoning tails with rule and action memory kept",
        ],
        "memory_variant": {
            "name": "R100_reasoning_suffix",
            "reasoning_chars": int(REASONING_LIMIT),
            "max_actions": 30,
            "rule_chars": 600,
            "full_levels": 3,
            "public_audit_mean_block_chars": 3022.4,
            "public_audit_mean_reduction_vs_original": 0.3451,
            "claim_boundary": (
                "Prompt-character simulation only; no hidden-score gain is "
                "established."
            ),
        },
        "default_switches": {
            "ARC3_EPISTEMIC_CONTROLLER": "1",
            "ARC3_EPISTEMIC_ROLES": "1",
            "ARC3_EPISTEMIC_GOALS": "1",
            "ARC3_EPISTEMIC_ROUTING": "1",
            "ARC3_EPISTEMIC_SUPERVISOR": "1",
            "ARC3_EPISTEMIC_CANDIDATES": "1",
            "ARC3_EPISTEMIC_WORLD_MODEL": "1",
            "ARC3_EPISTEMIC_EFFECT_MODEL": "0",
            "ARC3_EPISTEMIC_CLICK_MODEL": "0",
            "ARC3_SOLVED_LEVEL_MEMORY": "1",
            "ARC3_SLM_REASONING_CHARS": REASONING_LIMIT,
        },
        "gates": {
            "learned_priors_not_default": True,
            "advisory_tools_cannot_execute_actions": True,
            "prediction_queue_remains_authoritative": True,
            "world_model_requires_exact_observed_replay": True,
            "no_kaggle_polling": True,
            "no_remote_dev_or_submission": True,
        },
        "files": {
            "notebook": {
                "path": str(notebook_path),
                "sha256": sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path),
                "sha256": sha256(metadata_path),
            },
            "epistemic_module": {
                "path": str(EPISTEMIC_MODULE),
                "sha256": sha256(EPISTEMIC_MODULE),
            },
            "memory_module": {
                "path": str(MEMORY_MODULE),
                "sha256": sha256(MEMORY_MODULE),
            },
            "effect_model": {
                "path": str(EFFECT_MODEL),
                "sha256": sha256(EFFECT_MODEL),
            },
            "click_model": {
                "path": str(CLICK_MODEL),
                "sha256": sha256(CLICK_MODEL),
            },
        },
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build(args.output, force=args.force),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
