"""Build the anchored D4 adapter finalist with structural V23 experts."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc2_anchored_diversity_candidate import (  # noqa: E402
    transform as build_anchored,
)
from src.build_arc2_koushik_v1_astra_structural_candidate import (  # noqa: E402
    _body,
    _expert_module_header,
    _extend_bridge,
)


STRUCTURAL_SOURCE = ROOT / "src" / "arc2_structural_v23_experts.py"
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_d4_adapter_anchored_astra_structural_v23"
)
SOURCE_NOTEBOOK_NAME = "source.ipynb"
KERNEL_ID = (
    "intoxicatinglips/"
    "arc2-d4-adapter-anchored-astra-structural-v23"
)
KERNEL_TITLE = "ARC2 D4 Anchored Astra Structural V23"
DEV_EXPERT_TASKS = (
    "0934a4d8",
    "36a08778",
    "981571dc",
    "aa4ec2a5",
    "b9e38dc0",
    "db695cfb",
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _replace_strings(value: Any) -> Any:
    if isinstance(value, str):
        return value.replace(
            "intoxicatinglips/arc2-d4-adapter-anchored-astra",
            KERNEL_ID,
        ).replace(
            "ARC2 D4 Adapter Anchored Astra",
            KERNEL_TITLE,
        )
    if isinstance(value, list):
        return [_replace_strings(item) for item in value]
    if isinstance(value, dict):
        return {
            key: _replace_strings(item)
            for key, item in value.items()
        }
    return value


def _extend_expert_tasks(source: str) -> str:
    current = (
        '        else {"0934a4d8", "36a08778", "981571dc", '
        '"aa4ec2a5"}\n'
    )
    if source.count(current) != 1:
        raise RuntimeError("anchored finalizer expert-task block not found")
    replacement = "        else {\n" + "".join(
        f'            "{task}",\n' for task in DEV_EXPERT_TASKS
    ) + "        }\n"
    return source.replace(current, replacement, 1)


def transform() -> tuple[dict, dict, dict, dict[str, bool]]:
    notebook, metadata, manifest, anchored_checks = build_anchored()
    notebook = _replace_strings(copy.deepcopy(notebook))
    metadata = _replace_strings(copy.deepcopy(metadata))
    manifest = _replace_strings(copy.deepcopy(manifest))
    cells = notebook["cells"]

    astra_index = _expert_module_header(cells, "astra_bridge.py")
    astra_cell = cells[astra_index]
    astra_cell["source"] = _lines(
        "%%writefile astra_bridge.py\n"
        + _extend_bridge(_body(astra_cell))
    )
    structural_source = STRUCTURAL_SOURCE.read_text(encoding="utf-8")
    cells.insert(
        astra_index,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(
                "%%writefile new_experts.py\n" + structural_source
            ),
        },
    )

    finalizer_indices = [
        index
        for index, cell in enumerate(cells)
        if "from astra_bridge import run_expert" in _source(cell)
    ]
    if len(finalizer_indices) != 1:
        raise RuntimeError("anchored finalizer cell not found")
    finalizer = cells[finalizer_indices[0]]
    finalizer["source"] = _lines(
        _extend_expert_tasks(_source(finalizer))
    )

    joined = "\n".join(_source(cell) for cell in cells)
    structural = next(
        cell
        for cell in cells
        if _source(cell).startswith("%%writefile new_experts.py\n")
    )
    checks = {
        **anchored_checks,
        "new_experts_cell_present": joined.count(
            "%%writefile new_experts.py\n"
        )
        == 1,
        "new_experts_precede_bridge": (
            joined.index("%%writefile new_experts.py\n")
            < joined.index("%%writefile astra_bridge.py\n")
        ),
        "d4_priority_preserved": (
            "info['expert']='d4_context'" in joined
        ),
        "structural_fallback_present": (
            "meta['expert']='structural_v23'" in joined
        ),
        "structural_fail_open": (
            "'new expert: '+str(exc)[:160]" in joined
        ),
        "new_expert_dev_cases_present": all(
            task in _source(finalizer) for task in ("b9e38dc0", "db695cfb")
        ),
        "structural_no_task_id_dispatch": not any(
            task in _source(structural)
            for task in ("0934a4d8", "b9e38dc0", "db695cfb")
        ),
        "kernel_id_exact": metadata.get("id") == KERNEL_ID,
        "kernel_title_exact": metadata.get("title") == KERNEL_TITLE,
        "attempt1_guard_preserved": (
            'submission[task_id][index]["attempt_1"]'
            ' == output["attempt_1"]' in joined
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"composite construction failed: {checks}")

    manifest["variant"]["kernel_id"] = KERNEL_ID
    manifest["variant"]["kernel_title"] = KERNEL_TITLE
    manifest["structural_v23"] = {
        "source": str(STRUCTURAL_SOURCE),
        "source_sha256": _sha(STRUCTURAL_SOURCE),
        "attempt_1_frozen": True,
        "attempt_2_only": True,
        "d4_priority": True,
        "fail_open": True,
        "public_evaluation": {
            "tasks": 120,
            "outputs": 172,
            "activations": ["b9e38dc0_0", "db695cfb_0"],
            "gains": ["b9e38dc0_0", "db695cfb_0"],
            "losses": [],
        },
        "claim_boundary": (
            "The two structural gains were measured on the frozen neural "
            "control. The adapter segment retains its separate held-out "
            "evidence and was not re-estimated from this overlay."
        ),
    }
    manifest["construction_checks"] = checks
    manifest["authorization"] = {
        "kernel_push_authorized": False,
        "remote_dev_authorized": False,
        "competition_submission_authorized": False,
    }
    return notebook, metadata, manifest, checks


def build(
    output_dir: Path = OUTPUT_DIR,
    *,
    force: bool = False,
) -> dict:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / SOURCE_NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    readme_path = output_dir / "README.md"
    manifest_path = output_dir / "candidate_manifest.json"
    files = (notebook_path, metadata_path, readme_path, manifest_path)
    if not force and any(path.exists() for path in files):
        raise RuntimeError(f"output already exists: {output_dir}")

    notebook, metadata, manifest, checks = transform()
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(notebook, indent=1) + "\n",
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    readme_path.write_text(
        "# ARC2 D4 Anchored Astra Structural V23\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Base: anchored D4 adapter candidate with byte-frozen attempt 1\n"
        "- D4 Astra executes before the structural V23 experts\n"
        "- Structural experts pass all demonstrations and LOO uniqueness\n"
        "- Full public structural replay: 2 exact gains, 0 losses\n"
        "- Every expert change is attempt-2-only and fail-open\n"
        "- Dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest["candidate"] = str(output_dir)
    manifest["files"] = {
        "notebook": {
            "path": str(notebook_path),
            "sha256": _sha(notebook_path),
            "bytes": notebook_path.stat().st_size,
        },
        "metadata": {
            "path": str(metadata_path),
            "sha256": _sha(metadata_path),
            "bytes": metadata_path.stat().st_size,
        },
        "readme": {
            "path": str(readme_path),
            "sha256": _sha(readme_path),
            "bytes": readme_path.stat().st_size,
        },
    }
    manifest["construction_checks"] = checks
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    manifest["files"]["manifest"] = {
        "path": str(manifest_path),
        "sha256": _sha(manifest_path),
        "bytes": manifest_path.stat().st_size,
    }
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
