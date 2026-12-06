"""Build the deterministic-only lean variant of the epistemic candidate."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc3_frontier_epistemic_candidate import (
    build_metadata as build_full_metadata,
    build_notebook as build_full_notebook,
)


OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_memory_fork_retry_frontier_epistemic_lean"
)
NOTEBOOK_NAME = "candidate_duck_memory_fork_retry_frontier_epistemic.ipynb"
EPISTEMIC_MODULE = ROOT / "src" / "arc3_epistemic_controller.py"
EFFECT_MODEL = (
    ROOT / "models" / "arc3_counterfactual_effect_logistic_v1.json"
)
CLICK_MODEL = ROOT / "models" / "arc3_click_effect_extratrees_v1.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


def lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def build_notebook() -> dict:
    notebook = build_full_notebook()
    cells = copy.deepcopy(notebook["cells"])
    titles = [
        cell
        for cell in cells
        if source(cell).startswith(
            "# ARC3 Franzen Goal-First Epistemic Frontier"
        )
    ]
    if len(titles) != 1:
        raise RuntimeError(
            "full epistemic title must occur exactly once"
        )
    titles[0]["source"] = lines(
        "# ARC3 Franzen Deterministic Epistemic Lean Arm\n\n"
        "This candidate preserves the frozen Franzen/Duck/Qwen serving stack, "
        "solved-level memory, level-1 fork/retry, evidence ledger, sandbox "
        "process cleanup, prediction checks, and reversible runtime guards.\n\n"
        "It keeps deterministic functional roles, competing goal hypotheses, "
        "hierarchical lookup/routing, bounded candidate generation, the "
        "five-phase advisory supervisor, and the observed-world-model replay "
        "verifier. The learned control-effect and click-target priors are still "
        "embedded for controlled ablation, but default to off because their "
        "complete-engine policies failed.\n\n"
        "No helper can execute or reset an action. No remote dev or submission "
        "is performed by the notebook.\n"
    )
    activations = [
        cell
        for cell in cells
        if source(cell).startswith(
            "# Install advisory goal-first tools after the "
            "evidence/runtime controller."
        )
        and "ARC3_EPISTEMIC_EFFECT_MODEL" in source(cell)
        and "install(" in source(cell)
    ]
    if len(activations) != 1:
        raise RuntimeError(
            "epistemic activation cell must occur exactly once"
        )
    text = source(activations[0])
    replacements = (
        (
            '_epistemic_os.environ.setdefault("ARC3_EPISTEMIC_EFFECT_MODEL", "1")',
            '_epistemic_os.environ.setdefault("ARC3_EPISTEMIC_EFFECT_MODEL", "0")',
        ),
        (
            '_epistemic_os.environ.setdefault("ARC3_EPISTEMIC_CLICK_MODEL", "1")',
            '_epistemic_os.environ.setdefault("ARC3_EPISTEMIC_CLICK_MODEL", "0")',
        ),
    )
    for before, after in replacements:
        if text.count(before) != 1:
            raise RuntimeError(
                f"expected exactly one activation switch: {before}"
            )
        text = text.replace(before, after, 1)
    activations[0]["source"] = lines(text)
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict:
    metadata = build_full_metadata()
    metadata["id"] = (
        "intoxicatinglips/"
        "arc3-franzen-deterministic-epistemic-lean"
    )
    metadata["title"] = "ARC3 Franzen Deterministic Epistemic Lean"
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
            "candidate_duck_memory_fork_retry_frontier_epistemic"
        ),
        "base_score": 30.23,
        "mechanism": [
            "all deterministic frontier evidence and runtime layers",
            "functional object roles",
            "competing evidence-linked goal hypotheses",
            "hierarchical effect lookup and scene routing",
            "bounded candidate generation",
            "advisory five-phase supervisor",
            "observed-history world-model replay verifier",
            "learned effect and click priors embedded but disabled by default",
        ],
        "switches": {
            "epistemic_controller": "ARC3_EPISTEMIC_CONTROLLER",
            "object_roles": "ARC3_EPISTEMIC_ROLES",
            "goal_hypotheses": "ARC3_EPISTEMIC_GOALS",
            "hierarchical_lookup": "ARC3_EPISTEMIC_ROUTING",
            "supervisor": "ARC3_EPISTEMIC_SUPERVISOR",
            "candidate_generation": "ARC3_EPISTEMIC_CANDIDATES",
            "world_model_verifier": "ARC3_EPISTEMIC_WORLD_MODEL",
            "counterfactual_effect_model": (
                "ARC3_EPISTEMIC_EFFECT_MODEL"
            ),
            "counterfactual_click_model": "ARC3_EPISTEMIC_CLICK_MODEL",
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
