"""Build a one-factor memory candidate with configurable visual upscale."""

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

from src.build_arc3_memory_candidate import (
    build_metadata as build_memory_metadata,
    build_notebook as build_memory_notebook,
)


OUTPUT_DIR = ROOT / "kaggle_kernels" / "candidate_duck_memory_up4"
NOTEBOOK_NAME = "candidate_duck_memory_up4.ipynb"
OLD_UPSCALE = "    'MULTIMODAL_UPSCALE': '10',\n"
NEW_UPSCALE = (
    "    'MULTIMODAL_UPSCALE': "
    "os.getenv(\"ARC3_MULTIMODAL_UPSCALE\", \"4\"),\n"
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


def lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def build_notebook() -> dict:
    notebook = build_memory_notebook()
    cells = copy.deepcopy(notebook["cells"])
    title_hits = [
        cell
        for cell in cells
        if source(cell).startswith("# ARC3 Franzen Memory Candidate")
    ]
    if len(title_hits) != 1:
        raise RuntimeError("memory candidate title cell must occur once")
    title_hits[0]["source"] = lines(
        "# ARC3 Franzen Memory + Visual Upscale Candidate\n\n"
        "This candidate preserves the exact-base solved-level-memory mechanism "
        "and changes one runtime variable: `MULTIMODAL_UPSCALE`. The treatment "
        "default is `4`; the matched control sets "
        "`ARC3_MULTIMODAL_UPSCALE=10`.\n\n"
        "The completed memory dev measured image tokens at 13.47% of prompt "
        "tokens under 10x. The visual-upscale ablation is a throughput and "
        "token-efficiency test, not a prompt-policy change.\n"
    )
    hits = [cell for cell in cells if OLD_UPSCALE in source(cell)]
    if len(hits) != 1 or sum(
        source(cell).count(OLD_UPSCALE) for cell in hits
    ) != 1:
        raise RuntimeError("MULTIMODAL_UPSCALE marker must occur once")
    hits[0]["source"] = lines(
        source(hits[0]).replace(OLD_UPSCALE, NEW_UPSCALE, 1)
    )
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict:
    metadata = build_memory_metadata()
    metadata["id"] = "intoxicatinglips/arc3-franzen-memory-up4-candidate"
    metadata["title"] = "ARC3 Franzen Memory Upscale4 Candidate"
    metadata["code_file"] = NOTEBOOK_NAME
    return metadata


def build(output_dir: Path = OUTPUT_DIR, *, force: bool = False) -> dict:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    if not force and (notebook_path.exists() or metadata_path.exists()):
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
        "base_candidate": "candidate_duck_memory",
        "mechanism": "solved-level memory + visual upscale 4",
        "control_switch": "ARC3_MULTIMODAL_UPSCALE=10",
        "candidate_switch": "ARC3_MULTIMODAL_UPSCALE=4",
        "rationale": (
            "Image tokens are 13.47% of prompt tokens at 10x in the completed "
            "memory dev. VISTA reports 4x/8x near 8x image quality with about "
            "75% fewer image tokens; this remains a hypothesis for Qwen."
        ),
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
    (output_dir / "candidate_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build(args.output_dir, force=args.force), indent=2))


if __name__ == "__main__":
    main()
