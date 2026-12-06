"""Build the local control/evidence/guards/full ARC3 factorial arms."""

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

from src.build_arc3_frontier_controller_candidate import (
    build_notebook as build_frontier_notebook,
)


OUTPUT_ROOT = ROOT / "kaggle_kernels" / "frontier_factorial"
ARMS = {
    "control": {
        "title": "Control",
        "switches": {
            "ARC3_PREDICTION_GATE": "0",
            "ARC3_EPISODIC_MEMORY": "0",
            "ARC3_RUNTIME_POSTPROCESS": "0",
            "ARC3_IMMEDIATE_REPEAT_LATCH": "0",
            "ARC3_FIRST_ACTION_GUARD": "0",
            "ARC3_NOOP_REPEAT_GUARD": "0",
            "ARC3_REPEAT_STATE_GUARD": "0",
        },
    },
    "evidence": {
        "title": "Evidence",
        "switches": {
            "ARC3_PREDICTION_GATE": "0",
            "ARC3_EPISODIC_MEMORY": "1",
            "ARC3_RUNTIME_POSTPROCESS": "0",
            "ARC3_IMMEDIATE_REPEAT_LATCH": "0",
            "ARC3_FIRST_ACTION_GUARD": "0",
            "ARC3_NOOP_REPEAT_GUARD": "0",
            "ARC3_REPEAT_STATE_GUARD": "0",
        },
    },
    "guards": {
        "title": "Guards",
        "switches": {
            "ARC3_PREDICTION_GATE": "1",
            "ARC3_EPISODIC_MEMORY": "0",
            "ARC3_RUNTIME_POSTPROCESS": "1",
            "ARC3_IMMEDIATE_REPEAT_LATCH": "1",
            "ARC3_FIRST_ACTION_GUARD": "1",
            "ARC3_NOOP_REPEAT_GUARD": "1",
            "ARC3_REPEAT_STATE_GUARD": "1",
        },
    },
    "full": {
        "title": "Full",
        "switches": {
            "ARC3_PREDICTION_GATE": "1",
            "ARC3_EPISODIC_MEMORY": "1",
            "ARC3_RUNTIME_POSTPROCESS": "1",
            "ARC3_IMMEDIATE_REPEAT_LATCH": "1",
            "ARC3_FIRST_ACTION_GUARD": "1",
            "ARC3_NOOP_REPEAT_GUARD": "1",
            "ARC3_REPEAT_STATE_GUARD": "1",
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
        raise RuntimeError(
            f"expected one default for {key}, found {count}"
        )
    return updated


def arm_notebook(arm: str) -> dict:
    definition = ARMS[arm]
    notebook = copy.deepcopy(build_frontier_notebook())
    cells = notebook["cells"]
    title = next(
        cell
        for cell in cells
        if source(cell).startswith("# ARC3 Franzen Frontier Controller")
    )
    title["source"] = lines(
        f"# ARC3 Franzen Frontier Controller - {definition['title']} Arm\n\n"
        "This is a locally generated arm of the matched frontier factorial. "
        "The underlying model, serving stack, memory, early fork, level-1 "
        "retry, and operator heuristics remain identical across arms.\n\n"
        f"Default arm switches: `{json.dumps(definition['switches'], sort_keys=True)}`.\n"
    )
    activation = next(
        cell
        for cell in cells
        if "ARC3_FRONTIER_CONTROLLER_STATUS" in source(cell)
    )
    text = source(activation)
    for key, value in definition["switches"].items():
        text = replace_default(text, key, value)
    activation["source"] = lines(text)
    return notebook


def build_arm(arm: str, *, force: bool = False) -> dict:
    definition = ARMS[arm]
    output_dir = OUTPUT_ROOT / arm
    notebook_name = f"candidate_duck_frontier_arm_{arm}.ipynb"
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
        "id": (
            "intoxicatinglips/"
            f"arc3-frontier-factorial-{arm}"
        ),
        "title": f"ARC3 Frontier Factorial {definition['title']}",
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
            / "candidate_duck_memory_fork_retry_frontier"
        ),
        "switches": definition["switches"],
        "matched_factors": {
            "probe_memory_fork_retry": True,
            "model_and_serving": "frozen",
            "transient_layers": {
                "evidence": arm in {"evidence", "full"},
                "runtime_guards": arm in {"guards", "full"},
            },
        },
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

