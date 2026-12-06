"""Build a deterministic scoring-seed variant of Koushik v1 + Astra."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = (
    ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_astra_expert"
)
CONTROL_NOTEBOOK = (
    CONTROL_DIR / "candidate_arc2_koushik_v1_astra_expert.ipynb"
)
CONTROL_SHA256 = (
    "57561747776f4ab647b53a741a38fbaf7fbe18a9222012e05fdc925126272afd"
)
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_stable_seed"
)
NOTEBOOK_NAME = "candidate_arc2_koushik_v1_astra_stable_seed.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-koushik-v1-astra-stable-seed"
KERNEL_TITLE = "ARC2 Koushik V1 Astra Stable Seed"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _replace_once(source: str, old: str, new: str, label: str) -> str:
    if source.count(old) != 1:
        raise RuntimeError(f"{label}: expected one match, found {source.count(old)}")
    return source.replace(old, new, 1)


def _stable_seed_source(source: str) -> str:
    source = _replace_once(
        source,
        "import gc\n",
        "import zlib\nimport gc\n",
        "zlib import",
    )
    source = _replace_once(
        source,
        "def worker(rank, queue, end_time):\n",
        (
            "def stable_seed(key, offset=0):\n"
            "    return (zlib.crc32(key.encode(\"utf-8\")) + offset) % (1024 ** 2)\n"
            "\n\n"
            "def worker(rank, queue, end_time):\n"
        ),
        "stable_seed insertion",
    )
    return _replace_once(
        source,
        "aug_dataset = aug_dataset.augment(seed=hash(bk) % 1024**2)\n",
        "aug_dataset = aug_dataset.augment(seed=stable_seed(bk))\n",
        "scoring seed replacement",
    )


def build_notebook() -> dict[str, Any]:
    if _sha(CONTROL_NOTEBOOK) != CONTROL_SHA256:
        raise RuntimeError(f"control hash changed: {_sha(CONTROL_NOTEBOOK)}")
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    cells[4]["source"] = _lines(_stable_seed_source(_source(cells[4])))
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(
        (CONTROL_DIR / "kernel-metadata.json").read_text(encoding="utf-8")
    )
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "is_private": True,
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
        raise RuntimeError(f"candidate output exists: {output_dir}")
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    notebook = build_notebook()
    if len(notebook["cells"]) != len(control["cells"]):
        raise RuntimeError("stable-seed candidate must preserve cell count")
    for index, (before, after) in enumerate(zip(control["cells"], notebook["cells"])):
        if index != 4 and _source(before) != _source(after):
            raise RuntimeError(f"unexpected changed cell: {index}")
    output_dir.mkdir(parents=True, exist_ok=True)
    paths["notebook"].write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    paths["metadata"].write_text(
        json.dumps(build_metadata(), indent=2) + "\n",
        encoding="utf-8",
    )
    paths["readme"].write_text(
        "# ARC2 Koushik V1 Astra Stable Seed\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `candidate_arc2_koushik_v1_astra_expert`\n"
        "- Treatment: replace process-random Python hash with CRC32 for candidate-scoring augmentation seeds\n"
        "- Model, TTT, Astra, submission selection and attempt ordering are unchanged\n"
        "- This is a local determinism experiment; no remote action is authorized\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "candidate": str(CONTROL_DIR),
            "kernel": "intoxicatinglips/arc2-koushik-v1-astra-expert",
            "notebook_sha256": CONTROL_SHA256,
        },
        "single_treatment": {
            "name": "stable_crc32_scoring_augmentation_seed",
            "changed_cell_indices": [4],
            "model_unchanged": True,
            "ttt_unchanged": True,
            "astra_unchanged": True,
            "selection_unchanged": True,
            "remote_authorization": False,
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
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
        "claim_boundary": (
            "Determinism improvement only. Exact-score improvement remains "
            "unmeasured until a matched local panel is run."
        ),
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
    print(json.dumps(build(args.output_dir, force=args.force), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
