"""Build an evaluation-only 25-public-game copy of adaptive-floor v1."""

from __future__ import annotations

import argparse
import copy
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import lines, sha256, source
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    RTX_DOCKER_IMAGE,
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)


ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "kaggle_kernels" / "arc3_memory_v3_adaptive_floor"
SOURCE_NOTEBOOK = SOURCE_DIR / "arc3_memory_v3_adaptive_floor.ipynb"
SOURCE_NOTEBOOK_SHA256 = (
    "696f82dd71b34a79c4a77317e20ca06f39e13976e7b4e028008bcdc950910c26"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_v1_public25_eval"
NOTEBOOK_NAME = "arc3_v1_public25_eval.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-v1-public25-eval"
KERNEL_TITLE = "ARC3 V1 Public25 Eval"


def _replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"expected one replacement marker: {before!r}")
    return text.replace(before, after, 1)


def build_notebook() -> dict[str, Any]:
    if sha256(SOURCE_NOTEBOOK) != SOURCE_NOTEBOOK_SHA256:
        raise RuntimeError(
            "adaptive-floor source hash changed: "
            f"{sha256(SOURCE_NOTEBOOK)}"
        )
    notebook = json.loads(SOURCE_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    title = source(cells[0])
    title = _replace_once(
        title,
        "# ARC3 Memory V3 Adaptive Floor",
        "# ARC3 Adaptive Floor V1 Public25 Evaluation",
    )
    title += (
        "\nEVALUATION ONLY. This notebook admits all 25 public games in the "
        "non-competition branch with 10 streams and must not be submitted for "
        "competition scoring.\n"
    )
    cells[0]["source"] = lines(title)
    config_indices = [
        index
        for index, cell in enumerate(cells)
        if "demo_excluded_games = [] if TRUE_SUBMISSION else [" in source(cell)
    ]
    if len(config_indices) != 1:
        raise RuntimeError(
            f"expected one dev config cell, found {len(config_indices)}"
        )
    index = config_indices[0]
    text = source(cells[index])
    text, count = re.subn(
        r"(?m)^demo_excluded_games = .+$",
        "demo_excluded_games = [] if TRUE_SUBMISSION else []",
        text,
        count=1,
    )
    if count != 1:
        raise RuntimeError("failed to replace demo game exclusion")
    text = _replace_once(
        text,
        "bm.solver.concurrency = "
        "(25 - len(demo_excluded_games)) * bm.n_passes",
        "bm.solver.concurrency = 10",
    )
    cells[index]["source"] = text
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(
        (SOURCE_DIR / "kernel-metadata.json").read_text(encoding="utf-8")
    )
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "docker_image": RTX_DOCKER_IMAGE,
        }
    )
    return metadata


def build(
    output_dir: Path = OUTPUT_DIR,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    manifest_path = output_dir / "candidate_manifest.json"
    readme_path = output_dir / "README.md"
    if not force and any(
        path.exists()
        for path in (notebook_path, metadata_path, manifest_path, readme_path)
    ):
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    source_notebook = json.loads(SOURCE_NOTEBOOK.read_text(encoding="utf-8"))
    notebook = build_notebook()
    if len(notebook["cells"]) != len(source_notebook["cells"]):
        raise RuntimeError("public25 eval must not add cells")
    if _memory_source(notebook) != _memory_source(source_notebook):
        raise RuntimeError("solved-memory module changed")
    if _policy_spans(notebook) != _policy_spans(source_notebook):
        raise RuntimeError("competition policy spans changed")
    if _extract_uncompressed_writefile_hash(
        notebook,
        "/kaggle/harness-changes.patch",
    ) != _extract_uncompressed_writefile_hash(
        source_notebook,
        "/kaggle/harness-changes.patch",
    ):
        raise RuntimeError("embedded harness patch changed")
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
    readme_path.write_text(
        "# ARC3 Adaptive Floor V1 Public25 Evaluation\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Source: adaptive-floor v1 control\n"
        "- Non-competition dev panel: all 25 public games\n"
        "- Outer concurrency: 10 streams\n"
        "- Evaluation only; never submit this kernel for competition scoring\n"
        "- No push or remote run is authorized by this artifact\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "status": "evaluation_only",
        "evaluation_only": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "source_candidate": {
            "name": "adaptive-floor-v1",
            "notebook_sha256": SOURCE_NOTEBOOK_SHA256,
        },
        "panel": {
            "name": "public_full",
            "games": 25,
            "outer_concurrency": 10,
            "passes": 1,
            "runtime_minutes_per_game": 45,
        },
        "preserved": {
            "competition_branch": True,
            "adaptive_floor_module_exact": True,
            "solved_memory_exact": True,
            "embedded_harness_patch_exact": True,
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
            "readme": {
                "path": str(readme_path),
                "sha256": sha256(readme_path),
            },
        },
        "upload": {
            "notebook_bytes": notebook_path.stat().st_size,
            "limit_bytes": 1_000_000,
            "below_limit": notebook_path.stat().st_size < 1_000_000,
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "claim_boundary": (
            "Evaluation-only panel expansion. No remote run or score exists. "
            "This kernel must never be submitted."
        ),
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
