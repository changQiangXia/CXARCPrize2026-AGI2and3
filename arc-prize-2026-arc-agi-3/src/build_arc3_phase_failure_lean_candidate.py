"""Build deterministic lean candidate with phase-aware failure memory."""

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
    / "candidate_duck_memory_fork_retry_frontier_epistemic_lean_phasefail"
)
NOTEBOOK_NAME = "candidate_duck_memory_fork_retry_frontier_epistemic.ipynb"
ANCHOR = 'os.environ.setdefault("ARC3_GUARDS_FROM_LEVEL", "2")'
EPISTEMIC_MODULE = ROOT / "src" / "arc3_epistemic_controller.py"
MEMORY_MODULE = ROOT / "src" / "solved_level_memory.py"
RUNTIME_MODULE = ROOT / "src" / "arc3_runtime_postprocess.py"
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
        "# ARC3 Franzen Lean + Phase-Aware Failure Memory\n\n"
        "This candidate changes one runtime mechanism relative to the "
        "deterministic epistemic lean arm: reversible failure memory keyed by "
        "the level, two-cell-inset frame, action, and previous three observable "
        "`(action, effect)` transitions.\n\n"
        "The public pass-0 audit found 62 repeated no-op/HUD groups across 17 "
        "games and 303 potential redundant actions. A phase-free key later "
        "succeeded in 99 of 213 groups, so the guard is phase-aware and always "
        "allows one explicit override. It clears on level change, RESET, or a "
        "contradicting gameplay success and stores at most 128 keys. An exact-"
        "engine recovery-hint audit underperformed random legal-action control, "
        "so hints stay implemented behind a default-off switch.\n\n"
        "This is a local resource/control hypothesis, not evidence of a hidden-"
        "score gain. Model, serving, memory, fork/retry, frontier, deterministic "
        "epistemic tools, and the learned-prior-off policy are unchanged.\n"
    )
    activations = [
        cell
        for cell in cells
        if ANCHOR in source(cell)
        and "ARC3_FRONTIER_CONTROLLER_STATUS" in source(cell)
    ]
    if len(activations) != 1:
        raise RuntimeError(
            "frontier activation cell must occur exactly once"
        )
    text = source(activations[0])
    if text.count(ANCHOR) != 1:
        raise RuntimeError("frontier activation anchor must occur once")
    replacement = (
        ANCHOR
        + "\n"
        + 'os.environ.setdefault("ARC3_PHASE_FAILURE_GUARD", "1")\n'
        + 'os.environ.setdefault("ARC3_PHASE_FAILURE_HINTS", "0")\n'
        + 'os.environ.setdefault("ARC3_PHASE_FAILURE_HISTORY", "3")\n'
        + 'os.environ.setdefault("ARC3_PHASE_FAILURE_MAX_KEYS", "128")\n'
        + 'os.environ.setdefault("ARC3_PHASE_FAILURE_HINT_LIMIT", "2")'
    )
    activations[0]["source"] = lines(
        text.replace(ANCHOR, replacement, 1)
    )
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict:
    metadata = build_lean_metadata()
    metadata["id"] = (
        "intoxicatinglips/"
        "arc3-lean-phase-failure-memory"
    )
    metadata["title"] = "ARC3 Lean Phase Failure Memory"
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
            "phase-aware reversible repeated-failure memory",
        ],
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
            "ARC3_PHASE_FAILURE_GUARD": "1",
            "ARC3_PHASE_FAILURE_HINTS": "0",
            "ARC3_PHASE_FAILURE_HISTORY": "3",
            "ARC3_PHASE_FAILURE_MAX_KEYS": "128",
            "ARC3_PHASE_FAILURE_HINT_LIMIT": "2",
        },
        "failure_memory": {
            "key": (
                "level + two-cell-inset frame + action signature + previous "
                "three observable (action,effect) transitions"
            ),
            "override": "one explicit immediate reissue",
            "invalidate_on": [
                "contradicting gameplay success",
                "level transition",
                "RESET",
            ],
            "max_keys": 128,
            "hint_policy": (
                "disabled by default after exact-engine hint ranking lost to "
                "random legal-action expectation"
            ),
            "public_audit": {
                "repeated_failure_groups": 62,
                "games": 17,
                "potential_redundant_actions": 303,
                "groups_with_later_success": 0,
            },
            "claim_boundary": (
                "Potential savings are not accepted actions saved in a live "
                "policy and do not estimate hidden RHAE."
            ),
        },
        "gates": {
            "learned_priors_not_default": True,
            "advisory_tools_cannot_execute_actions": True,
            "prediction_queue_remains_authoritative": True,
            "world_model_requires_exact_observed_replay": True,
            "phase_failure_guard_is_reversible": True,
            "phase_failure_memory_is_bounded": True,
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
            "runtime_module": {
                "path": str(RUNTIME_MODULE),
                "sha256": sha256(RUNTIME_MODULE),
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
