"""Build the adapter-diversity finalist with the two sparse exact experts."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc2_adapter_diversity_candidate import (
    ADAPTER_DATASET,
    build_notebook as build_adapter_notebook,
    FINALIZER,
)
from src.build_arc2_koushik_object_union_connector_candidate import (
    _connector_overlay_source,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_adapter_sparse_experts"
)
KERNEL_ID = "intoxicatinglips/arc2-adapter-sparse-experts"
KERNEL_TITLE = "ARC2 Adapter Sparse Experts"
NOTEBOOK_NAME = "source.ipynb"
CONNECTOR_PATH = ROOT / "src" / "arc2_connector_assembly_expert.py"
CODE_PACK_PATH = ROOT / "src" / "arc2_code_pack_expert.py"


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _expert_cell(path: Path, filename: str) -> dict[str, Any]:
    body = path.read_text(encoding="utf-8")
    compile(body, filename, "exec")
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _lines(f"%%writefile {filename}\n" + body),
    }


def _patched_finalizer() -> str:
    anchor = 'with open("selection_diagnostics.json", "w")'
    if FINALIZER.count(anchor) != 1:
        raise RuntimeError("selection diagnostic anchor not found exactly once")
    overlay = _connector_overlay_source()
    return FINALIZER.replace(
        anchor,
        overlay.lstrip("\n") + "\n" + anchor,
        1,
    )


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook, checks = build_adapter_notebook()
    notebook = copy.deepcopy(notebook)
    final_index = next(
        index
        for index, cell in enumerate(notebook["cells"])
        if "selection_diagnostics.json" in _source(cell)
    )
    connector = _expert_cell(CONNECTOR_PATH, "connector_assembly_expert.py")
    code_pack = _expert_cell(CODE_PACK_PATH, "arc2_code_pack_expert.py")
    notebook["cells"].insert(final_index, connector)
    notebook["cells"].insert(final_index + 1, code_pack)
    final_index += 2
    finalizer = _patched_finalizer()
    compile(finalizer, "<adapter-sparse-finalizer>", "exec")
    notebook["cells"][final_index]["source"] = _lines(finalizer)
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    checks = {
        **checks,
        "connector_module_present_once": (
            joined.count("%%writefile connector_assembly_expert.py\n") == 1
        ),
        "code_pack_module_present_once": (
            joined.count("%%writefile arc2_code_pack_expert.py\n") == 1
        ),
        "connector_import_present_once": (
            joined.count(
                "from connector_assembly_expert import expert_guess "
                "as connector_guess"
            )
            == 1
        ),
        "code_pack_import_present_once": (
            joined.count(
                "from arc2_code_pack_expert import expert_guess "
                "as code_pack_guess"
            )
            == 1
        ),
        "attempt1_guard_after_experts": (
            'before["attempt_1"] == after["attempt_1"]' in joined
        ),
        "experts_attempt2_only": (
            'entry["attempt_2"] = copy.deepcopy(grid)' in joined
        ),
        "experts_fail_open": (
            "Connector assembly fail-open" in joined
            and "Code-pack expert fail-open" in joined
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"adapter sparse candidate build failed: {checks}")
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
        "# ARC2 Adapter Sparse Experts\n\n"
        "- Adapter-diversity triple-pass base\n"
        "- Adds connector-assembly and 2x2 code-pack experts\n"
        "- Both experts change only attempt_2 and fail open\n"
        "- Attempt 1 remains pinned to the base pass\n"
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
            "kaggle_kernels/candidate_arc2_adapter_diversity_astra"
        ),
        "treatment": {
            "adapter_confident_contested_tail": True,
            "connector_attempt2_only": True,
            "code_pack_attempt2_only": True,
            "attempt_1_frozen": True,
            "experts_fail_open": True,
            "adapter_dataset": ADAPTER_DATASET,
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
