"""Build the no-loss anchored variant of the adapter/rule sparse candidate."""

from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc2_adapter_diversity_candidate import ADAPTER_DATASET
from src.build_arc2_adapter_rule_sparse_candidate import (
    _lines,
    _sha,
    _source,
    build_notebook as build_unmodified_notebook,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_adapter_rule_sparse_anchored"
)
KERNEL_ID = "intoxicatinglips/arc2-adapter-rule-sparse-anchored"
KERNEL_TITLE = "ARC2 Adapter Rule Sparse Anchored"
NOTEBOOK_NAME = "source.ipynb"
ANCHORED_SELECTOR_PATH = (
    ROOT / "src" / "arc2_anchored_consensus_selector.py"
)


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook, inherited_checks = build_unmodified_notebook()
    notebook = copy.deepcopy(notebook)
    selector_source = ANCHORED_SELECTOR_PATH.read_text(encoding="utf-8")
    compile(
        selector_source,
        "arc2_anchored_consensus_selector.py",
        "exec",
    )

    selector_index = next(
        index
        for index, cell in enumerate(notebook["cells"])
        if "%%writefile arc2_consensus_diversity_selector.py"
        in _source(cell)
    )
    notebook["cells"][selector_index]["source"] = _lines(
        "%%writefile arc2_anchored_consensus_selector.py\n"
        + selector_source
    )

    solver_index = next(
        index
        for index, cell in enumerate(notebook["cells"])
        if "%%writefile arc_solver.py" in _source(cell)
    )
    solver_source = _source(notebook["cells"][solver_index])
    if "\nimport glob\n" not in solver_source:
        anchor = "\nimport os\n"
        if solver_source.count(anchor) != 1:
            raise RuntimeError("arc_solver import os anchor not found once")
        solver_source = solver_source.replace(
            anchor,
            "\nimport os\nimport glob\n",
            1,
        )
        compile(
            solver_source.split("\n", 1)[1],
            "<adapter-rule-sparse-anchored-solver>",
            "exec",
        )
        notebook["cells"][solver_index]["source"] = _lines(solver_source)

    finalizer_index = next(
        index
        for index, cell in enumerate(notebook["cells"])
        if "selection_diagnostics.json" in _source(cell)
    )
    finalizer = _source(notebook["cells"][finalizer_index])
    old_import = (
        "from arc2_consensus_diversity_selector import select_all"
    )
    new_import = (
        "from arc2_anchored_consensus_selector import select_all"
    )
    if finalizer.count(old_import) != 1:
        raise RuntimeError("anchored finalizer import anchor not found once")
    finalizer = finalizer.replace(old_import, new_import, 1)
    compile(finalizer, "<adapter-rule-sparse-anchored-finalizer>", "exec")
    notebook["cells"][finalizer_index]["source"] = _lines(finalizer)

    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    checks = {
        **{
            key: value
            for key, value in inherited_checks.items()
            if key
            not in {
                "consensus_selector_present",
                "consensus_selector_keeps_kgmon_first",
            }
        },
        "old_selector_absent": (
            "arc2_consensus_diversity_selector" not in joined
        ),
        "anchored_selector_present_once": (
            joined.count(
                "%%writefile arc2_anchored_consensus_selector.py\n"
            )
            == 1
            and "from arc2_anchored_consensus_selector import select_all"
            in joined
        ),
        "anchored_rank_cap": (
            "MAX_NOVEL_RANK = 3" in joined
            and "if rank > MAX_NOVEL_RANK:" in joined
            and 'diagnostics["novel_adapter_rank"]' in joined
        ),
        "adapter_anchor_required": (
            "adapter_anchor_in_primary" in joined
            and "adapter_anchor" in joined
        ),
        "rank2_promotion_guard": (
            "incumbent_hashes" in joined
            and "rank == 2 else full_base_hashes" in joined
        ),
        "full_support_frozen": "support < views" in joined,
        "glob_import_global": "\nimport os\nimport glob\n" in joined,
        "attempt1_pinned": (
            "attempt1 = primary_kg[0] if primary_kg else base_kg[0]"
            in joined
        ),
        "rule_attempt1_guard": (
            'before["attempt_1"] == after["attempt_1"]' in joined
        ),
        "rule_fail_open": "exact-rule overlay fail-open" in joined,
        "connector_fail_open": "Connector assembly fail-open" in joined,
        "code_pack_fail_open": "Code-pack expert fail-open" in joined,
        "experts_attempt2_only": (
            'entry["attempt_2"] = copy.deepcopy(grid)' in joined
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(
            f"anchored adapter rule sparse build failed: {checks}"
        )
    return notebook, checks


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
    notebook, checks = build_notebook()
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
        "dataset_sources": [ADAPTER_DATASET],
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
        "# ARC2 Adapter Rule Sparse Anchored\n\n"
        "- Adapter-aware triple-pass candidate with exact-rule prefilter\n"
        "- Adapter replacement requires matching primary anchor\n"
        "- Adapter replacement is capped to novel rank 3\n"
        "- Fully supported primary outputs are frozen\n"
        "- Connector and code-pack experts are attempt-2-only and fail-open\n"
        "- No scoring or remote authorization\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "base_candidate": (
            "kaggle_kernels/candidate_arc2_adapter_rule_sparse"
        ),
        "treatment": {
            "adapter_anchor_required": True,
            "adapter_novel_rank_cap": 3,
            "full_support_frozen": True,
            "attempt_1_frozen": True,
            "rule_prefilter": True,
            "connector_attempt2_only": True,
            "code_pack_attempt2_only": True,
            "all_experts_fail_open": True,
            "adapter_dataset": ADAPTER_DATASET,
        },
        "evidence": {
            "full_public16_control": 9.0,
            "full_public16_anchored": 11.0,
            "gained": ["31f7f899_0", "8f3a5a89_0"],
            "lost": [],
            "aggressive_control_gain": 2,
            "aggressive_control_loss": 1,
            "anchored_observed_gain": 2,
            "anchored_observed_loss": 0,
        },
        "construction_checks": checks,
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "files": {
            "notebook": {
                "path": str(paths["notebook"]),
                "sha256": _sha(paths["notebook"]),
                "bytes": paths["notebook"].stat().st_size,
            },
            "metadata": {
                "path": str(paths["metadata"]),
                "sha256": _sha(paths["metadata"]),
                "bytes": paths["metadata"].stat().st_size,
            },
            "readme": {
                "path": str(paths["readme"]),
                "sha256": _sha(paths["readme"]),
                "bytes": paths["readme"].stat().st_size,
            },
        },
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
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build(args.output_dir, force=args.force), indent=2))


if __name__ == "__main__":
    main()
