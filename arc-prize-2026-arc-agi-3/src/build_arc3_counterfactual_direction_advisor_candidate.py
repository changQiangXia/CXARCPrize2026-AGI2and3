"""Build H84 plus a CPU-only counterfactual top-two direction advisor."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import lines, sha256, source
from src.build_arc3_memory_v3_startup_hardened_candidate import RTX_DOCKER_IMAGE


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_click_guard"
CONTROL_NOTEBOOK = CONTROL_DIR / "arc3_adaptive_toolkit_click_guard.ipynb"
CONTROL_NOTEBOOK_SHA256 = (
    "4f0f63d39b6365de61ec36f253310e8645f76915cc454aaf98028f114c5ab8ee"
)
ADVISOR_MODULE = ROOT / "src" / "arc3_counterfactual_direction_advisor.py"
ADVISOR_DATASET = "intoxicatinglips/arc3-qwen-counterfactual-direction-v2"
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_counterfactual_direction_advisor"
NOTEBOOK_NAME = "arc3_counterfactual_direction_advisor.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-counterfactual-direction-advisor"
KERNEL_TITLE = "ARC3 Counterfactual Direction Advisor"


def _module_source() -> str:
    return ADVISOR_MODULE.read_text(encoding="utf-8")


def _activation_source() -> str:
    return r'''from pathlib import Path as _CounterfactualPath
import arc3_counterfactual_direction_advisor as _counterfactual_advisor

_COUNTERFACTUAL_MODEL_ROOTS = [
    _CounterfactualPath(
        "/kaggle/input/datasets/intoxicatinglips/"
        "arc3-qwen-counterfactual-direction-v2"
    ),
    _CounterfactualPath(
        "/kaggle/input/arc3-qwen-counterfactual-direction-v2"
    ),
]
_COUNTERFACTUAL_MODEL_DIR = next(
    (
        path
        for path in _COUNTERFACTUAL_MODEL_ROOTS
        if (path / "config.json").is_file()
        and (path / "model.safetensors.index.json").is_file()
    ),
    None,
)
try:
    if _COUNTERFACTUAL_MODEL_DIR is None:
        raise FileNotFoundError(
            "ARC3 counterfactual direction model is not mounted"
        )
    _COUNTERFACTUAL_ADVISOR_STATUS = _counterfactual_advisor.install(
        str(_COUNTERFACTUAL_MODEL_DIR),
        device="cpu",
        cpu_threads=4,
        max_calls_per_game=6,
        max_calls_per_level=2,
        min_interval_seconds=12.0,
        min_margin=0.01,
    )
except Exception as _counterfactual_exc:
    _COUNTERFACTUAL_ADVISOR_STATUS = {
        "installed": False,
        "reason": f"activation_error: {_counterfactual_exc!r}",
        "fail_open": True,
    }
print(
    "ARC3_COUNTERFACTUAL_ADVISOR_STATUS",
    _COUNTERFACTUAL_ADVISOR_STATUS,
    flush=True,
)
'''


def _code_cell(content: str) -> dict[str, Any]:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": lines(content),
    }


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            f"H84 control hash changed: {sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    marker = "# ARC3 Adaptive Toolkit Click Guard"
    title = source(cells[0])
    if title.count(marker) != 1:
        raise RuntimeError("expected one H84 title marker")
    cells[0]["source"] = lines(
        title.replace(marker, "# ARC3 Counterfactual Direction Advisor", 1)
        + (
            "\nThis treatment preserves H84 and adds a bounded top-two "
            "counterfactual direction prior. A Qwen3-1.7B checkpoint is "
            "adapted on one-step public control counterfactuals, runs in a "
            "four-thread CPU lane, and only injects advisory text after an "
            "observed stall. It never executes an action and fails open.\n"
        )
    )
    insertion = [
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": lines(
                "## 8. Counterfactual direction advisor\n"
                "A private merged checkpoint ranks legal primitive actions by "
                "their expected immediate board/level change. The top two "
                "safe actions are supplied as advisory context at most six "
                "times per game and twice per level.\n"
            ),
        },
        _code_cell(
            "%%writefile /kaggle/arc3_counterfactual_direction_advisor.py\n"
            + _module_source()
        ),
        _code_cell(_activation_source()),
    ]
    cells[25:25] = insertion
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(
        (CONTROL_DIR / "kernel-metadata.json").read_text(encoding="utf-8")
    )
    datasets = [
        item
        for item in metadata.get("dataset_sources") or []
        if item
        not in {
            "intoxicatinglips/arc3-qwen3-1-7b-action-advisor-v1",
            "intoxicatinglips/arc3-qwen-advisor-deps-v1",
            ADVISOR_DATASET,
        }
    ]
    datasets.append(ADVISOR_DATASET)
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "docker_image": RTX_DOCKER_IMAGE,
            "dataset_sources": datasets,
        }
    )
    return metadata


def build(
    output_dir: Path = OUTPUT_DIR,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    paths = {
        "notebook": output_dir / NOTEBOOK_NAME,
        "metadata": output_dir / "kernel-metadata.json",
        "readme": output_dir / "README.md",
        "manifest": output_dir / "candidate_manifest.json",
    }
    if not force and any(path.exists() for path in paths.values()):
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    notebook = build_notebook()
    if len(notebook["cells"]) != len(control["cells"]) + 3:
        raise RuntimeError("candidate must add exactly three cells")
    for index in range(25):
        if index == 0:
            continue
        if source(notebook["cells"][index]) != source(control["cells"][index]):
            raise RuntimeError(f"unexpected H84 control change at cell {index}")
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    paths["notebook"].write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    paths["metadata"].write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    paths["readme"].write_text(
        "# ARC3 Counterfactual Direction Advisor\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        f"- Control: `{CONTROL_DIR.name}`\n"
        f"- Model dataset: `{ADVISOR_DATASET}`\n"
        "- Device: CPU, four threads, BF16\n"
        "- Advice: top two legal actions, advisory only\n"
        "- Trigger: observed no-op or repeated visible state\n"
        "- Limits: 6 calls/game, 2 calls/level, 12s cooldown\n"
        "- Failure behavior: lazy load and inference fail open\n"
        "- Push/dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    module_source = _module_source()
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "kernel": (
                "intoxicatinglips/arc3-adaptive-toolkit-click-guard"
            ),
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "counterfactual_top2_direction_advisor",
            "module_sha256": hashlib.sha256(
                module_source.encode("utf-8")
            ).hexdigest(),
            "model_dataset": ADVISOR_DATASET,
            "trigger": "observed_noop_or_visible_state_repeat",
            "read_only": True,
            "fail_open": True,
            "device": "cpu",
            "cpu_threads": 4,
            "min_margin": 0.01,
            "top_k": 2,
            "max_calls_per_game": 6,
            "max_calls_per_level": 2,
            "min_interval_seconds": 12.0,
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_after_dev_authorized": False,
        },
        "files": {
            name: {
                "path": str(path),
                "sha256": sha256(path),
                "bytes": path.stat().st_size,
            }
            for name, path in paths.items()
            if name != "manifest" and path.exists()
        },
    }
    paths["manifest"].write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build(args.output_dir, force=args.force),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
