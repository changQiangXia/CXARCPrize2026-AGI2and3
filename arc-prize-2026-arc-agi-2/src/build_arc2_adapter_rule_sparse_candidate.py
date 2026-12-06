"""Build the adapter-diversity candidate with exact rules and sparse experts."""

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
from src.build_arc2_evgen_v21_sparse_experts_candidate import (
    rule_overlay_source,
    rule_payload_source,
    rule_precompute_source,
)
from src.build_arc2_koushik_object_union_connector_candidate import (
    _connector_overlay_source,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_adapter_rule_sparse"
)
KERNEL_ID = "intoxicatinglips/arc2-adapter-rule-sparse"
KERNEL_TITLE = "ARC2 Adapter Rule Sparse"
NOTEBOOK_NAME = "source.ipynb"
CONNECTOR_PATH = ROOT / "src" / "arc2_connector_assembly_expert.py"
CODE_PACK_PATH = ROOT / "src" / "arc2_code_pack_expert.py"
CONSENSUS_SELECTOR_PATH = ROOT / "src" / "arc2_consensus_diversity_selector.py"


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


def _patched_rule_overlay() -> str:
    source = rule_overlay_source()
    old = (
        'with open("/kaggle/working/submission.json") as f:\n'
        "    pre_rule_submission = json.load(f)"
    )
    new = "pre_rule_submission = copy.deepcopy(submission)"
    if source.count(old) != 1:
        raise RuntimeError("rule overlay submission anchor not found")
    source = source.replace(old, new, 1)
    source += "\nsubmission = rule_submission\n"
    return source


def _patch_starter(source: str) -> str:
    anchor = (
        "    est = {k: est_task_seconds(t) for k, t in data.items()}\n"
    )
    replacement = (
        "    # Exact-rule-covered tasks are restored by the finalizer; do not\n"
        "    # spend GPU time re-learning a deterministic answer.\n"
        "    skip_path = '/kaggle/working/rule_skip_tasks.json'\n"
        "    if os.path.isfile(skip_path):\n"
        "        with open(skip_path) as skip_file:\n"
        "            skipped = set(json.load(skip_file))\n"
        "        before_skip = len(data)\n"
        "        data = {k: v for k, v in data.items() if k not in skipped}\n"
        "        print(f'[starter] exact-rule skip: {before_skip-len(data)} tasks')\n"
        + anchor
    )
    if source.count(anchor) != 1:
        raise RuntimeError("starter task-cost anchor not found exactly once")
    return source.replace(anchor, replacement, 1)


def _patched_finalizer() -> str:
    anchor = 'with open("selection_diagnostics.json", "w")'
    if FINALIZER.count(anchor) != 1:
        raise RuntimeError("selection diagnostic anchor not found")
    source = FINALIZER.replace(
        anchor,
        _connector_overlay_source().lstrip("\n") + "\n" + anchor,
        1,
    )
    old_import = "from arc2_confident_diversity_selector import select_all"
    new_import = "from arc2_consensus_diversity_selector import select_all"
    if source.count(old_import) != 1:
        raise RuntimeError("consensus selector import anchor not found")
    source = source.replace(old_import, new_import, 1)
    return source + "\n" + _patched_rule_overlay()


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook, checks = build_adapter_notebook()
    notebook = copy.deepcopy(notebook)
    selector_cell_index = next(
        index
        for index, cell in enumerate(notebook["cells"])
        if "%%writefile arc2_confident_diversity_selector.py"
        in _source(cell)
    )
    selector_source = CONSENSUS_SELECTOR_PATH.read_text(encoding="utf-8")
    compile(
        selector_source,
        "arc2_consensus_diversity_selector.py",
        "exec",
    )
    notebook["cells"][selector_cell_index]["source"] = _lines(
        "%%writefile arc2_consensus_diversity_selector.py\n"
        + selector_source
    )
    # Materialize rule modules and build the verified-search cache before any
    # neural pass starts. The precompute itself is fail-open.
    rule_cells = [
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(rule_payload_source()),
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(rule_precompute_source()),
        },
    ]
    notebook["cells"][3:3] = rule_cells
    final_index = next(
        index
        for index, cell in enumerate(notebook["cells"])
        if "selection_diagnostics.json" in _source(cell)
    )
    notebook["cells"].insert(
        final_index,
        _expert_cell(CONNECTOR_PATH, "connector_assembly_expert.py"),
    )
    notebook["cells"].insert(
        final_index + 1,
        _expert_cell(CODE_PACK_PATH, "arc2_code_pack_expert.py"),
    )
    final_index += 2
    starter_index = next(
        index
        for index, cell in enumerate(notebook["cells"])
        if "def main(worker_fn=local_worker):" in _source(cell)
    )
    notebook["cells"][starter_index]["source"] = _lines(
        _patch_starter(_source(notebook["cells"][starter_index]))
    )
    finalizer = _patched_finalizer()
    compile(finalizer, "<adapter-rule-sparse-finalizer>", "exec")
    notebook["cells"][final_index]["source"] = _lines(finalizer)
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    checks = {
        **checks,
        "rule_payload_present_once": (
            joined.count("_RULE_PAYLOADS =") == 1
        ),
        "rule_precompute_present_once": (
            joined.count("[exact-rule prefilter]") >= 1
        ),
        "rule_overlay_present_once": (
            joined.count("overlay_unique_rules(") == 1
        ),
        "rule_attempt1_guard": (
            'before["attempt_1"] == after["attempt_1"]' in joined
        ),
        "rule_fail_open": "exact-rule overlay fail-open" in joined,
        "consensus_selector_present": (
            "from arc2_consensus_diversity_selector import select_all"
            in joined
            and "arc2_consensus_diversity_selector.py" in joined
        ),
        "consensus_selector_keeps_kgmon_first": (
            "attempt1 = base_kg[0]" in joined
        ),
        "starter_rule_skip_present": (
            "exact-rule skip:" in joined
            and "rule_skip_tasks.json" in joined
        ),
        "connector_module_present_once": (
            joined.count("%%writefile connector_assembly_expert.py\n") == 1
        ),
        "code_pack_module_present_once": (
            joined.count("%%writefile arc2_code_pack_expert.py\n") == 1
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
        raise RuntimeError(f"adapter rule sparse candidate build failed: {checks}")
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
        "# ARC2 Adapter Rule Sparse\n\n"
        "- Adapter-diversity triple-pass base\n"
        "- Exact-rule/object-remap/verified-search overlay\n"
        "- Connector and 2x2 code-pack sparse experts\n"
        "- All overlays preserve attempt_1 and fail open\n"
        "- No remote or scoring authorization\n",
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
            "exact_rule_prefilter": True,
            "exact_rule_attempt2_overlay": True,
            "connector_attempt2_only": True,
            "code_pack_attempt2_only": True,
            "attempt_1_frozen": True,
            "all_overlays_fail_open": True,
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
