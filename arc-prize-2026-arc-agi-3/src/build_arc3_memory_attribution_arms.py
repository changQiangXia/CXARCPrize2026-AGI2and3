"""Build a same-source solved-memory on/off attribution pair."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
BASE_DIR = ROOT / "kaggle_kernels" / "candidate_duck_memory"
BASE_NOTEBOOK = BASE_DIR / "candidate_duck_memory.ipynb"
BASE_METADATA = BASE_DIR / "kernel-metadata.json"
BASE_MANIFEST = BASE_DIR / "candidate_manifest.json"
DEFAULT_OUTPUT = ROOT / "kaggle_kernels" / "arc3_memory_attribution_arms"
ACTIVATION_MARKER = 'os.environ.setdefault("ARC3_SOLVED_LEVEL_MEMORY", "1")'


@dataclass(frozen=True)
class ArmSpec:
    key: str
    slug: str
    title: str
    memory: str


ARMS = (
    ArmSpec(
        key="memory_off",
        slug="arc3-memory-attribution-off",
        title="ARC3 Memory Attribution: Off",
        memory="0",
    ),
    ArmSpec(
        key="memory_on",
        slug="arc3-memory-attribution-on",
        title="ARC3 Memory Attribution: On",
        memory="1",
    ),
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _find_single_cell(
    notebook: dict[str, Any],
    predicate: Any,
    description: str,
) -> int:
    matches = [
        index
        for index, cell in enumerate(notebook["cells"])
        if predicate(cell)
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one {description} cell, found {matches}"
        )
    return matches[0]


def _title(spec: ArmSpec) -> str:
    state = "enabled" if spec.memory == "1" else "disabled"
    return (
        f"# {spec.title}\n\n"
        "This arm is generated from the exact scored memory-v3 notebook. "
        "The only behavioral change between the pair is the solved-level "
        "memory switch.\n\n"
        "| Setting | Value |\n"
        "|---|---:|\n"
        f"| `ARC3_SOLVED_LEVEL_MEMORY` | `{spec.memory}` |\n\n"
        f"Solved-level memory is {state}. The model, serving stack, launcher, "
        "scheduler, prompts, multimodal profile, and time budget are otherwise "
        "identical. Remote execution requires explicit approval.\n"
    )


def _activation(original: str, memory: str) -> str:
    if original.count(ACTIVATION_MARKER) != 1:
        raise RuntimeError("memory activation marker must occur exactly once")
    return original.replace(
        ACTIVATION_MARKER,
        f'os.environ["ARC3_SOLVED_LEVEL_MEMORY"] = "{memory}"',
        1,
    )


def build_arms(
    output_dir: Path = DEFAULT_OUTPUT,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    if output_dir.exists() and any(output_dir.iterdir()) and not force:
        raise RuntimeError(f"memory attribution output exists: {output_dir}")
    base_notebook = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    base_metadata = json.loads(BASE_METADATA.read_text(encoding="utf-8"))
    base_manifest = json.loads(BASE_MANIFEST.read_text(encoding="utf-8"))
    title_index = _find_single_cell(
        base_notebook,
        lambda cell: cell.get("cell_type") == "markdown"
        and source(cell).startswith("# ARC3 Franzen Memory Candidate"),
        "base title",
    )
    activation_index = _find_single_cell(
        base_notebook,
        lambda cell: ACTIVATION_MARKER in source(cell)
        and "install_solved_level_memory(" in source(cell),
        "memory activation",
    )
    memory_index = _find_single_cell(
        base_notebook,
        lambda cell: source(cell).startswith(
            "%%writefile /kaggle/arc3_solved_level_memory.py\n"
        ),
        "memory module",
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    created_at = datetime.now(timezone.utc).isoformat()
    arm_records = {}
    for spec in ARMS:
        notebook = copy.deepcopy(base_notebook)
        notebook["cells"][title_index]["source"] = [_title(spec)]
        notebook["cells"][activation_index]["source"] = _activation(
            source(base_notebook["cells"][activation_index]),
            spec.memory,
        ).splitlines(keepends=True)
        arm_dir = output_dir / spec.key
        arm_dir.mkdir(parents=True, exist_ok=True)
        notebook_name = f"{spec.key}.ipynb"
        notebook_path = arm_dir / notebook_name
        metadata_path = arm_dir / "kernel-metadata.json"
        manifest_path = arm_dir / "candidate_manifest.json"
        notebook_path.write_text(
            json.dumps(notebook, ensure_ascii=False),
            encoding="utf-8",
        )
        metadata = copy.deepcopy(base_metadata)
        metadata.update(
            {
                "id": f"intoxicatinglips/{spec.slug}",
                "title": spec.title,
                "code_file": notebook_name,
            }
        )
        metadata_path.write_text(
            json.dumps(metadata, indent=2) + "\n",
            encoding="utf-8",
        )
        manifest = {
            "schema_version": 1,
            "created_at": created_at,
            "arm": spec.key,
            "role": (
                "scored memory-v3 treatment"
                if spec.memory == "1"
                else "same-source memory-off control"
            ),
            "base_candidate": "candidate_duck_memory",
            "base_public_score": 30.23,
            "switches": {
                "ARC3_SOLVED_LEVEL_MEMORY": spec.memory,
            },
            "files": {
                "notebook_sha256": sha256(notebook_path),
                "metadata_sha256": sha256(metadata_path),
                "base_notebook_sha256": sha256(BASE_NOTEBOOK),
                "base_metadata_sha256": sha256(BASE_METADATA),
                "memory_module_sha256": sha256(
                    ROOT / "src" / "solved_level_memory.py"
                ),
            },
            "claim_boundary": (
                "Local attribution arm only. No remote score or causal gain is "
                "implied."
            ),
        }
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        (arm_dir / "README.md").write_text(_title(spec), encoding="utf-8")
        arm_records[spec.key] = {
            "slug": spec.slug,
            "title": spec.title,
            "memory": spec.memory,
            "notebook_sha256": manifest["files"]["notebook_sha256"],
            "metadata_sha256": manifest["files"]["metadata_sha256"],
            "path": str(arm_dir),
        }
    matrix = {
        "schema_version": 1,
        "created_at": created_at,
        "base_candidate": str(BASE_DIR),
        "base_artifacts": {
            "notebook_sha256": sha256(BASE_NOTEBOOK),
            "metadata_sha256": sha256(BASE_METADATA),
            "memory_module_sha256": sha256(
                ROOT / "src" / "solved_level_memory.py"
            ),
        },
        "arms": arm_records,
        "comparison": ["memory_off", "memory_on"],
        "claim_boundary": (
            "Same-source attribution pair only. No push, remote dev, polling, "
            "or submission."
        ),
    }
    (output_dir / "matrix_manifest.json").write_text(
        json.dumps(matrix, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (output_dir / "MATRIX.md").write_text(
        "# ARC3 Memory Attribution Arms\n\n"
        f"Created: `{created_at}`\n\n"
        "| Arm | Solved memory |\n"
        "|---|---:|\n"
        "| `memory_off` | `0` |\n"
        "| `memory_on` | `1` |\n\n"
        "Both arms use the exact memory-v3 notebook. No remote run is "
        "included.\n",
        encoding="utf-8",
    )
    return matrix


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build_arms(args.output, force=args.force),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
