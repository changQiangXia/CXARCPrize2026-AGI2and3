"""Build Koushik v1 + Astra D4 + verified structural V23 experts."""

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

from src.build_arc2_koushik_v1_astra_candidate import (  # noqa: E402
    build_notebook as build_base,
)


STRUCTURAL_SOURCE = ROOT / "src" / "arc2_structural_v23_experts.py"
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_structural_v23"
)
NOTEBOOK_NAME = "candidate_arc2_koushik_v1_astra_structural_v23.ipynb"
KERNEL_ID = (
    "intoxicatinglips/arc2-koushik-v1-astra-structural-v23"
)
KERNEL_TITLE = "ARC2 Koushik V1 Astra Structural V23"
DEV_TASKS = (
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


def _expert_module_header(cells: list[dict[str, Any]], name: str) -> int:
    matches = [
        index
        for index, cell in enumerate(cells)
        if _source(cell).startswith(f"%%writefile {name}\n")
    ]
    if len(matches) != 1:
        raise RuntimeError(f"expected one {name} cell, found {len(matches)}")
    return matches[0]


def _body(cell: dict[str, Any]) -> str:
    return _source(cell).partition("\n")[2]


def _extend_bridge(source: str) -> str:
    replacement = source.replace(
        "def expert_guess(train_pairs,test_input):",
        "def _d4_expert_guess(train_pairs,test_input):",
        1,
    )
    if replacement == source:
        raise RuntimeError("D4 expert entrypoint not found")
    anchor = "\n\ndef run_expert(queries, baseline_submission"
    if replacement.count(anchor) != 1:
        raise RuntimeError("Astra run_expert anchor not found")
    wrapper = '''


def expert_guess(train_pairs,test_input):
    """Prefer an established D4 answer, then try the V23 structural experts."""
    grid,info=_d4_expert_guess(train_pairs,test_input)
    if grid is not None:
        info['expert']='d4_context'
        return grid,info
    from new_experts import expert_guess as extra_guess
    try:
        extra,meta=extra_guess(train_pairs,test_input)
        if extra is not None:
            validate_grid(extra)
            meta['expert']='structural_v23'
            return extra,meta
    except Exception as exc:
        return None,{'status':'abstain','reason':'new expert: '+str(exc)[:160]}
    return None,info
'''
    return replacement.replace(anchor, wrapper + anchor, 1)


def _extend_dev_tasks(source: str) -> str:
    current = '''        else {
            "0934a4d8",
            "36a08778",
            "981571dc",
            "aa4ec2a5",
        }'''
    replacement = "        else {\n" + "".join(
        f'            "{task}",\n' for task in DEV_TASKS
    ) + "        }"
    if source.count(current) != 1:
        raise RuntimeError("finalizer dev-task block not found")
    return source.replace(current, replacement, 1)


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook = copy.deepcopy(build_base())
    cells = notebook["cells"]
    astra_index = _expert_module_header(cells, "astra_bridge.py")
    astra_cell = cells[astra_index]
    extended_bridge = _extend_bridge(_body(astra_cell))
    astra_cell["source"] = _lines(
        "%%writefile astra_bridge.py\n" + extended_bridge
    )

    structural_source = STRUCTURAL_SOURCE.read_text(encoding="utf-8")
    structural_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _lines(
            "%%writefile new_experts.py\n" + structural_source
        ),
    }
    cells.insert(astra_index, structural_cell)

    finalizer_indices = [
        index
        for index, cell in enumerate(cells)
        if "from astra_bridge import run_expert" in _source(cell)
    ]
    if len(finalizer_indices) != 1:
        raise RuntimeError("finalizer cell not found")
    finalizer = cells[finalizer_indices[0]]
    finalizer["source"] = _lines(
        _extend_dev_tasks(_source(finalizer))
    )

    joined = "\n".join(_source(cell) for cell in cells)
    checks = {
        "new_experts_cell_present": (
            joined.count("%%writefile new_experts.py\n") == 1
        ),
        "new_experts_precede_bridge": (
            joined.index("%%writefile new_experts.py\n")
            < joined.index("%%writefile astra_bridge.py\n")
        ),
        "d4_priority_preserved": (
            "if grid is not None:" in joined
            and "info['expert']='d4_context'" in joined
        ),
        "structural_fallback_present": (
            "meta['expert']='structural_v23'" in joined
        ),
        "structural_fail_open": (
            "'new expert: '+str(exc)[:160]" in joined
        ),
        "attempt1_guard_preserved": (
            'after["attempt_1"] == before["attempt_1"]' in joined
        ),
        "attempt2_only_preserved": (
            "updated[task_id][ti]['attempt_2']=grid" in joined
        ),
        "dev_cases_cover_new_experts": all(
            task in joined for task in DEV_TASKS
        ),
        "no_task_id_dispatch_in_expert": not any(
            task in structural_source for task in DEV_TASKS
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"structural candidate construction failed: {checks}")
    return notebook, checks


def build_metadata() -> dict[str, Any]:
    base_dir = (
        ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_astra_expert"
    )
    metadata = json.loads(
        (base_dir / "kernel-metadata.json").read_text(encoding="utf-8")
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
        raise RuntimeError(f"output already exists: {output_dir}")

    notebook, checks = build_notebook()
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
        "# ARC2 Koushik V1 Astra Structural V23\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: exact public `Failed in AIMO` lineage (`33.89` LB)\n"
        "- D4 Astra remains first and `attempt_1` is byte-frozen\n"
        "- Adds V23 diagonal-geometry and directional-channel experts\n"
        "- Full public evaluation: 2 activations, 2 exact gains, 0 losses\n"
        "- Every structural prediction must reproduce all demonstrations and "
        "pass leave-one-demonstration-out uniqueness\n"
        "- CPU expert work; no model or TTT change\n"
        "- Dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "kernel": "intoxicatinglips/arc2-koushik-v1-astra-expert",
            "public_score": 33.89,
            "candidate": str(
                ROOT
                / "kaggle_kernels"
                / "candidate_arc2_koushik_v1_astra_expert"
            ),
        },
        "treatment": {
            "name": "verified_structural_v23_attempt2",
            "structural_source": str(STRUCTURAL_SOURCE),
            "structural_source_sha256": _sha(STRUCTURAL_SOURCE),
            "attempt_1_frozen": True,
            "attempt_2_only": True,
            "d4_priority_preserved": True,
            "structural_fail_open": True,
            "time_budget_seconds": 300,
            "public_evaluation": {
                "tasks": 120,
                "outputs": 172,
                "activations": ["b9e38dc0_0", "db695cfb_0"],
                "exact_gains": ["b9e38dc0_0", "db695cfb_0"],
                "losses": [],
            },
        },
        "construction_checks": checks,
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
    }
    manifest["files"] = {
        name: {
            "path": str(path),
            "sha256": _sha(path),
            "bytes": path.stat().st_size,
        }
        for name, path in paths.items()
        if name != "manifest"
    }
    paths["manifest"].write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    manifest["files"]["manifest"] = {
        "path": str(paths["manifest"]),
        "sha256": _sha(paths["manifest"]),
        "bytes": paths["manifest"].stat().st_size,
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
