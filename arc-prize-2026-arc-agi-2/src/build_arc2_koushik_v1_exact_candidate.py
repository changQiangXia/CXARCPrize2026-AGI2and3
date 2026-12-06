"""Package the highest scored public ARC2 notebook as an exact-source finalist."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = (
    ROOT
    / "research"
    / "kernels"
    / "koushik-failed-in-aimo-v1"
    / "v001__scriptVersionId-312063593"
)
SOURCE_NOTEBOOK = SOURCE_DIR / "source.ipynb"
SOURCE_METADATA = SOURCE_DIR / "metadata.json"
OUTPUT_DIR = ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_exact"
NOTEBOOK_NAME = "candidate_arc2_koushik_v1_exact.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-koushik-v1-exact"
KERNEL_TITLE = "ARC2 Koushik V1 Exact 33.89"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _code_hashes(notebook: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for index, cell in enumerate(notebook["cells"]):
        if cell.get("cell_type") != "code":
            continue
        text = _source(cell)
        rows.append(
            {
                "cell_index": index,
                "bytes": len(text.encode("utf-8")),
                "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            }
        )
    return rows


def _embedded_files(notebook: dict[str, Any]) -> dict[str, dict[str, Any]]:
    output = {}
    for cell in notebook["cells"]:
        text = _source(cell)
        if not text.startswith("%%writefile "):
            continue
        header, _, body = text.partition("\n")
        name = header.split(maxsplit=1)[1].strip()
        output[name] = {
            "bytes": len(body.encode("utf-8")),
            "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        }
    return output


def build(output_dir: Path = OUTPUT_DIR, *, force: bool = False) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    paths = {
        "notebook": output_dir / NOTEBOOK_NAME,
        "metadata": output_dir / "kernel-metadata.json",
        "readme": output_dir / "README.md",
        "manifest": output_dir / "candidate_manifest.json",
    }
    if not force and any(path.exists() for path in paths.values()):
        raise RuntimeError(f"output already exists: {output_dir}")
    source_notebook = json.loads(SOURCE_NOTEBOOK.read_text(encoding="utf-8"))
    archive_metadata = json.loads(SOURCE_METADATA.read_text(encoding="utf-8"))
    notebook = copy.deepcopy(source_notebook)
    metadata = {
        "id": KERNEL_ID,
        "title": KERNEL_TITLE,
        "code_file": NOTEBOOK_NAME,
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": True,
        "enable_tpu": False,
        "enable_internet": False,
        "keywords": ["gpu"],
        "dataset_sources": [],
        "kernel_sources": ["sorokin/pip-install-unsloth-flash-patch"],
        "competition_sources": ["arc-prize-2026-arc-agi-2"],
        "model_sources": [
            "sorokin/qwen3_4b_grids15_sft139/Transformers/bfloat16/1"
        ],
        "docker_image": (
            "gcr.io/kaggle-private-byod/python@sha256:"
            "320043e14c68293f1c946585b9257123385205a58af4b94b17d31868cae4e868"
        ),
        "machine_shape": "NvidiaL4",
    }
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
        "# ARC2 Koushik V1 Exact 33.89\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Public source: `koushikrudra/failed-in-aimo` v1\n"
        "- Public score: 33.89\n"
        "- Every notebook cell source is preserved exactly\n"
        "- Four-task dev budget observed: approximately 25.8 minutes\n"
        "- Scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "source": {
            "kernel": "koushikrudra/failed-in-aimo",
            "version": 1,
            "public_score": 33.89,
            "status": archive_metadata["selected_version"]["status"],
            "notebook": str(SOURCE_NOTEBOOK.resolve()),
            "notebook_sha256": _sha(SOURCE_NOTEBOOK),
            "code_cells": _code_hashes(source_notebook),
            "embedded_files": _embedded_files(source_notebook),
            "all_cell_sources_exact": True,
        },
        "public_evidence": {
            "only_scored_version": 1,
            "version_2_status": "CANCEL_ACKNOWLEDGED",
            "recorded_commit_duration_seconds": 1548.19876,
            "claim_boundary": (
                "Historical public score and exact source only; hidden reruns "
                "and one-draw variance remain material."
            ),
        },
        "runtime_contract": {
            "commit_tasks": 4,
            "commit_workers": 4,
            "competition_rerun_budget_hours": 12,
            "write_buffer_minutes": 10,
            "model": "Qwen3-4B grids15_sft139 BF16",
            "internet": False,
            "per_task_ttt": True,
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_after_dev_authorized": False,
        },
        "files": {
            name: {
                "path": str(path),
                "sha256": _sha(path),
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
