"""Build matched ARC3 arms for the goal-first epistemic controller."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc3_frontier_epistemic_candidate import (
    build_notebook as build_epistemic_notebook,
)


OUTPUT_ROOT = ROOT / "kaggle_kernels" / "epistemic_factorial"
EFFECT_MODEL = (
    ROOT / "models" / "arc3_counterfactual_effect_logistic_v1.json"
)
CLICK_MODEL = ROOT / "models" / "arc3_click_effect_extratrees_v1.json"
ARMS = {
    "control": {
        "title": "Control",
        "switches": {
            "ARC3_EPISTEMIC_CONTROLLER": "0",
            "ARC3_EPISTEMIC_ROLES": "0",
            "ARC3_EPISTEMIC_GOALS": "0",
            "ARC3_EPISTEMIC_ROUTING": "0",
            "ARC3_EPISTEMIC_SUPERVISOR": "0",
            "ARC3_EPISTEMIC_CANDIDATES": "0",
            "ARC3_EPISTEMIC_WORLD_MODEL": "0",
            "ARC3_EPISTEMIC_EFFECT_MODEL": "0",
            "ARC3_EPISTEMIC_CLICK_MODEL": "0",
        },
    },
    "role_goal": {
        "title": "Role Goal",
        "switches": {
            "ARC3_EPISTEMIC_CONTROLLER": "1",
            "ARC3_EPISTEMIC_ROLES": "1",
            "ARC3_EPISTEMIC_GOALS": "1",
            "ARC3_EPISTEMIC_ROUTING": "0",
            "ARC3_EPISTEMIC_SUPERVISOR": "0",
            "ARC3_EPISTEMIC_CANDIDATES": "1",
            "ARC3_EPISTEMIC_WORLD_MODEL": "0",
            "ARC3_EPISTEMIC_EFFECT_MODEL": "0",
            "ARC3_EPISTEMIC_CLICK_MODEL": "0",
        },
    },
    "routing_supervisor": {
        "title": "Routing Supervisor",
        "switches": {
            "ARC3_EPISTEMIC_CONTROLLER": "1",
            "ARC3_EPISTEMIC_ROLES": "0",
            "ARC3_EPISTEMIC_GOALS": "0",
            "ARC3_EPISTEMIC_ROUTING": "1",
            "ARC3_EPISTEMIC_SUPERVISOR": "1",
            "ARC3_EPISTEMIC_CANDIDATES": "0",
            "ARC3_EPISTEMIC_WORLD_MODEL": "1",
            "ARC3_EPISTEMIC_EFFECT_MODEL": "0",
            "ARC3_EPISTEMIC_CLICK_MODEL": "0",
        },
    },
    "effect_model": {
        "title": "Effect Models",
        "switches": {
            "ARC3_EPISTEMIC_CONTROLLER": "1",
            "ARC3_EPISTEMIC_ROLES": "0",
            "ARC3_EPISTEMIC_GOALS": "0",
            "ARC3_EPISTEMIC_ROUTING": "0",
            "ARC3_EPISTEMIC_SUPERVISOR": "0",
            "ARC3_EPISTEMIC_CANDIDATES": "0",
            "ARC3_EPISTEMIC_WORLD_MODEL": "0",
            "ARC3_EPISTEMIC_EFFECT_MODEL": "1",
            "ARC3_EPISTEMIC_CLICK_MODEL": "1",
        },
    },
    "full": {
        "title": "Full",
        "switches": {
            "ARC3_EPISTEMIC_CONTROLLER": "1",
            "ARC3_EPISTEMIC_ROLES": "1",
            "ARC3_EPISTEMIC_GOALS": "1",
            "ARC3_EPISTEMIC_ROUTING": "1",
            "ARC3_EPISTEMIC_SUPERVISOR": "1",
            "ARC3_EPISTEMIC_CANDIDATES": "1",
            "ARC3_EPISTEMIC_WORLD_MODEL": "1",
            "ARC3_EPISTEMIC_EFFECT_MODEL": "1",
            "ARC3_EPISTEMIC_CLICK_MODEL": "1",
        },
    },
    "deterministic_lean": {
        "title": "Deterministic Lean",
        "switches": {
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
    },
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


def lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def replace_default(text: str, key: str, value: str) -> str:
    pattern = re.compile(
        rf'os\.environ\.setdefault\("{re.escape(key)}", "[^"]*"\)'
    )
    replacement = f'os.environ.setdefault("{key}", "{value}")'
    updated, count = pattern.subn(replacement, text)
    if count != 1:
        raise RuntimeError(f"expected one default for {key}, found {count}")
    return updated


def arm_notebook(arm: str) -> dict:
    definition = ARMS[arm]
    notebook = copy.deepcopy(build_epistemic_notebook())
    cells = notebook["cells"]
    title = next(
        cell
        for cell in cells
        if source(cell).startswith("# ARC3 Franzen Goal-First Epistemic Frontier")
    )
    title["source"] = lines(
        f"# ARC3 Goal-First Epistemic Factorial - {definition['title']} Arm\n\n"
        "This locally generated arm keeps the frozen model, serving stack, "
        "memory, fork/retry, lossless evidence, prediction queue, and runtime "
        "guards identical. Only the advertised epistemic tool bundles differ.\n\n"
        f"Default arm switches: `{json.dumps(definition['switches'], sort_keys=True)}`.\n"
    )
    activation_indexes = [
        index
        for index, cell in enumerate(cells)
        if "ARC3_EPISTEMIC_CONTROLLER_STATUS" in source(cell)
        and "epistemic_controller_install.json" in source(cell)
    ]
    if len(activation_indexes) != 1:
        raise RuntimeError(
            "expected exactly one epistemic activation cell"
        )
    index = activation_indexes[0]
    text = source(cells[index])
    for key, value in definition["switches"].items():
        text = replace_default(text, key, value)
    cells[index]["source"] = lines(text)
    return notebook


def build_arm(arm: str, *, force: bool = False) -> dict:
    definition = ARMS[arm]
    output_dir = OUTPUT_ROOT / arm
    notebook_name = f"candidate_duck_epistemic_arm_{arm}.ipynb"
    notebook_path = output_dir / notebook_name
    metadata_path = output_dir / "kernel-metadata.json"
    manifest_path = output_dir / "candidate_manifest.json"
    if not force and any(
        path.exists()
        for path in (notebook_path, metadata_path, manifest_path)
    ):
        raise RuntimeError(f"factorial arm already exists: {output_dir}")
    notebook = arm_notebook(arm)
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    metadata = {
        "id": f"intoxicatinglips/arc3-epistemic-factorial-{arm.replace('_', '-')}",
        "title": f"ARC3 Epistemic Factorial {definition['title']}",
        "code_file": notebook_name,
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": True,
        "enable_tpu": False,
        "enable_internet": False,
        "keywords": ["gpu"],
        "dataset_sources": [
            "dfranzen/pennyroyal-v253",
            "dfranzen/taaf-kaggle-source-bundle-copy",
        ],
        "kernel_sources": [],
        "competition_sources": ["arc-prize-2026-arc-agi-3"],
        "model_sources": [
            "dfranzen/intel-qwen3.8-flash-next-w4a16-autoround/Transformers/default/1",
            "dfranzen/albucino-qwen3-8-flash-next-drafter/Transformers/default/1",
        ],
        "docker_image": (
            "gcr.io/kaggle-images/python@sha256:"
            "e5452ce6268c2e8345cfe5141f31ca7ff47032aca46a7ea532bbb87481281d0c"
        ),
        "machine_shape": "NvidiaRtxPro6000",
    }
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "arm": arm,
        "title": definition["title"],
        "candidate": str(output_dir),
        "source_full_candidate": str(
            ROOT
            / "kaggle_kernels"
            / "candidate_duck_memory_fork_retry_frontier_epistemic"
        ),
        "switches": definition["switches"],
        "matched_factors": {
            "frontier_evidence_runtime_stack": True,
            "model_and_serving": "frozen",
            "epistemic_bundle": {
                "control": "none",
                "role_goal": "roles+goals+candidate_generation",
                "routing_supervisor": (
                    "hierarchical_lookup+supervisor+world_model_verifier"
                ),
                "effect_model": (
                    "counterfactual_control_and_click_safety_priors"
                ),
                "full": "all_observable_epistemic_tools",
                "deterministic_lean": (
                    "all deterministic tools; learned safety priors disabled"
                ),
            }[arm],
        },
        "claim_boundary": (
            "Local matched arms only. Signal audits and static readiness do "
            "not establish a hidden-score improvement."
        ),
        "no_remote_dev_or_submission": True,
        "files": {
            "notebook": {
                "path": str(notebook_path),
                "sha256": sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path),
                "sha256": sha256(metadata_path),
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


def build_all(*, force: bool = False) -> dict[str, dict]:
    return {
        arm: build_arm(arm, force=force)
        for arm in ARMS
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build_all(force=args.force), indent=2))


if __name__ == "__main__":
    main()
