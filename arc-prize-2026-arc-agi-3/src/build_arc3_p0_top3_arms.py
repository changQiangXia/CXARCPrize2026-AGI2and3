"""Build a minimal top3-on/off pair on the P0 retry-only candidate."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_top3_action_prior_candidate import (
    MEMORY_MARKER,
    patched_memory_source,
)


ROOT = Path(__file__).resolve().parents[1]
BASE_DIR = (
    ROOT
    / "kaggle_kernels"
    / "arc3_minimal_fork_retry_arms"
    / "retry_only"
)
BASE_NOTEBOOK = BASE_DIR / "retry_only.ipynb"
BASE_METADATA = BASE_DIR / "kernel-metadata.json"
BASE_MANIFEST = BASE_DIR / "candidate_manifest.json"
DEFAULT_OUTPUT = ROOT / "kaggle_kernels" / "arc3_p0_top3_arms"


@dataclass(frozen=True)
class ArmSpec:
    key: str
    slug: str
    title: str
    action_prior: str


ARMS = (
    ArmSpec(
        key="top3_off",
        slug="arc3-p0-top3-off",
        title="ARC3 P0 Top3: Off Control",
        action_prior="0",
    ),
    ArmSpec(
        key="top3_on",
        slug="arc3-p0-top3-on",
        title="ARC3 P0 Top3: All-History Candidate Prior",
        action_prior="1",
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
    state = "enabled" if spec.action_prior == "1" else "disabled"
    return (
        f"# {spec.title}\n\n"
        "This arm holds the scored solved-level memory, H14 probe, RESET "
        "exposure, and one-shot level-1 retry fixed. The all-history top3 "
        "control candidate prior is "
        f"{state}.\n\n"
        "| Setting | Value |\n"
        "|---|---:|\n"
        f"| `ARC3_SLM_ACTION_PRIOR` | `{spec.action_prior}` |\n"
        "| `ARC3_SLM_ACTION_PRIOR_LIMIT` | `3` |\n"
        "| `ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS` | `30` |\n"
        "| Level-1 retry | `1` |\n"
        "| Early fork | `0` |\n"
        "| Phase guard | `0` |\n\n"
        "Remote execution requires explicit approval. This notebook does not "
        "submit itself.\n"
    )


def _activation(
    original: str,
    action_prior: str,
) -> str:
    marker = 'os.environ.setdefault("ARC3_SOLVED_LEVEL_MEMORY", "1")'
    replacement = (
        marker
        + f'\nos.environ.setdefault("ARC3_SLM_ACTION_PRIOR", "{action_prior}")'
        + '\nos.environ.setdefault("ARC3_SLM_ACTION_PRIOR_LIMIT", "3")'
        + '\nos.environ.setdefault("ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS", "30")'
    )
    if original.count(marker) != 1:
        raise RuntimeError("memory activation marker must occur exactly once")
    return original.replace(marker, replacement, 1)


def build_arms(
    output_dir: Path = DEFAULT_OUTPUT,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    if output_dir.exists() and any(output_dir.iterdir()) and not force:
        raise RuntimeError(f"top3 arm output already exists: {output_dir}")
    base_notebook = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    base_metadata = json.loads(BASE_METADATA.read_text(encoding="utf-8"))
    base_manifest = json.loads(BASE_MANIFEST.read_text(encoding="utf-8"))
    title_index = _find_single_cell(
        base_notebook,
        lambda cell: cell.get("cell_type") == "markdown"
        and source(cell).startswith(
            "# ARC3 Minimal Arm: Level-1 Retry Only"
        ),
        "retry-only title",
    )
    memory_index = _find_single_cell(
        base_notebook,
        lambda cell: source(cell).startswith(MEMORY_MARKER),
        "solved-memory module",
    )
    activation_index = _find_single_cell(
        base_notebook,
        lambda cell: 'os.environ.setdefault("ARC3_SOLVED_LEVEL_MEMORY", "1")'
        in source(cell)
        and "install_solved_level_memory(" in source(cell),
        "solved-memory activation",
    )
    patched_memory = patched_memory_source()
    output_dir.mkdir(parents=True, exist_ok=True)
    created_at = datetime.now(timezone.utc).isoformat()
    arm_records = {}
    for spec in ARMS:
        notebook = copy.deepcopy(base_notebook)
        notebook["cells"][title_index]["source"] = [_title(spec)]
        notebook["cells"][memory_index]["source"] = (
            MEMORY_MARKER + patched_memory
        ).splitlines(keepends=True)
        notebook["cells"][activation_index]["source"] = _activation(
            source(base_notebook["cells"][activation_index]),
            spec.action_prior,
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
        switches = {
            str(key): str(value)
            for key, value in base_manifest["switches"].items()
        }
        switches.update(
            {
                "ARC3_SOLVED_LEVEL_MEMORY": "1",
                "ARC3_SLM_ACTION_PRIOR": spec.action_prior,
                "ARC3_SLM_ACTION_PRIOR_LIMIT": "3",
                "ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS": "30",
            }
        )
        manifest = {
            "schema_version": 1,
            "created_at": created_at,
            "arm": spec.key,
            "role": (
                "all-history top3 control candidate prior on"
                if spec.action_prior == "1"
                else "exact top3-off solved-memory control"
            ),
            "base_candidate": "arc3_minimal_fork_retry_arms/retry_only",
            "base_public_score": 30.23,
            "switches": switches,
            "files": {
                "notebook_sha256": sha256(notebook_path),
                "metadata_sha256": sha256(metadata_path),
                "patched_memory_sha256": hashlib.sha256(
                    patched_memory.encode("utf-8")
                ).hexdigest(),
                "base_notebook_sha256": sha256(BASE_NOTEBOOK),
                "base_metadata_sha256": sha256(BASE_METADATA),
            },
            "claim_boundary": (
                "Local matched arm only. No complete-game result or score "
                "gain is implied."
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
            "action_prior": spec.action_prior,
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
            "patched_memory_sha256": hashlib.sha256(
                patched_memory.encode("utf-8")
            ).hexdigest(),
        },
        "arms": arm_records,
        "comparison": ["top3_off", "top3_on"],
        "fixed": {
            key: value
            for key, value in base_manifest["switches"].items()
            if key not in {
                "ARC3_SLM_ACTION_PRIOR",
                "ARC3_SLM_ACTION_PRIOR_LIMIT",
                "ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS",
            }
        },
        "claim_boundary": (
            "Local two-arm packaging only. No kernel has been pushed or run "
            "remotely."
        ),
    }
    (output_dir / "matrix_manifest.json").write_text(
        json.dumps(matrix, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (output_dir / "MATRIX.md").write_text(
        "# ARC3 P0 Top3 Matched Arms\n\n"
        f"Created: `{created_at}`\n\n"
        "| Arm | Action prior |\n"
        "|---|---:|\n"
        "| `top3_off` | `0` |\n"
        "| `top3_on` | `1` |\n\n"
        "Everything else is fixed to the P0 retry-only candidate. No remote "
        "run or submission is included.\n",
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
