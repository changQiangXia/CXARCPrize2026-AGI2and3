"""Package the scored public ARC2 V21 notebook as an exact-source finalist."""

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
    / "evgendvorkin-v21"
    / "v021__scriptVersionId-363301250"
)
SOURCE_NOTEBOOK = SOURCE_DIR / "source.ipynb"
SOURCE_METADATA = SOURCE_DIR / "metadata.json"
OUTPUT_DIR = ROOT / "kaggle_kernels" / "candidate_arc2_evgen_v21_scored"
NOTEBOOK_NAME = "candidate_arc2_evgen_v21_scored.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-evgen-v21-scored"
KERNEL_TITLE = "ARC2 Evgen V21 Scored Finalist"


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
    notebook = copy.deepcopy(source_notebook)
    archive_metadata = json.loads(SOURCE_METADATA.read_text(encoding="utf-8"))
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
        "dataset_sources": ["konstantinboyko/flash-attn-2-8-2"],
        "kernel_sources": [
            "konstantinboyko/unsloth-2025-9-7-torch-2-8-0-py3-12-patched"
        ],
        "competition_sources": ["arc-prize-2026-arc-agi-2"],
        "model_sources": [
            "konstantinboyko/qwen3-4b-bfloat16-v02-01-01/"
            "Transformers/default/1"
        ],
        "docker_image": (
            "gcr.io/kaggle-private-byod/python@sha256:"
            "37c64f7dd9c54116ecd1bcc88817c5469b88387388fade02bfa8bf3fc647d461"
        ),
        "machine_shape": "NvidiaL4",
    }
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "is_private": True,
        }
    )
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
        "# ARC2 Evgen V21 Scored Finalist\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Public source: `evgendvorkin/"
        "arc-2-2026-4-4-local-boyko-nvarc` v21\n"
        "- Every notebook cell source is preserved exactly\n"
        "- Public source is a private packaging copy only\n"
        "- Scored public result for v21: 32.64\n"
        "- Public observed V17-V20 range: 31.81-32.64\n"
        "- Dev and scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "source": {
            "kernel": "evgendvorkin/arc-2-2026-4-4-local-boyko-nvarc",
            "version": 21,
            "public_score": 32.64,
            "notebook": str(SOURCE_NOTEBOOK.resolve()),
            "notebook_sha256": _sha(SOURCE_NOTEBOOK),
            "code_cells": _code_hashes(source_notebook),
            "embedded_files": _embedded_files(source_notebook),
            "all_cell_sources_exact": True,
            "archive_public_score": archive_metadata["selected_version"][
                "public_lb_numeric"
            ],
            "archive_status": archive_metadata["selected_version"]["status"],
            "archive_version": archive_metadata["selected_version"][
                "version_number"
            ],
        },
        "public_evidence": {
            "source_title_says_v17_score": 32.22,
            "v17_v20_successful_runs": 4,
            "v17_v20_public_range": [31.81, 32.64],
            "v17_v20_mean": 32.12,
            "claim_boundary": (
                "Observed public versions are not a controlled repeated-seed "
                "estimate and are not a hidden-score guarantee."
            ),
        },
        "runtime_contract": {
            "commit_tasks": 4,
            "commit_budget_minutes": 75,
            "competition_rerun_budget_hours": 12,
            "write_buffer_minutes": 15,
            "gpu": "NvidiaL4",
            "internet": False,
            "expert_promotes_only_attempt_2": True,
            "attempt_1_preserved": True,
        },
        "local_expert_evidence": {
            "astra_bridge_audit": "research/ARC2_ASTRA_LOCAL_AUDIT.json",
            "astra_bridge_seed_audit": "research/ARC2_ASTRA_TWO_SEED_AUDIT.json",
            "claim_boundary": (
                "The embedded expert logic is locally audited; the exact public "
                "Qwen BF16 base and dual-pass runtime are not reproduced here."
            ),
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
