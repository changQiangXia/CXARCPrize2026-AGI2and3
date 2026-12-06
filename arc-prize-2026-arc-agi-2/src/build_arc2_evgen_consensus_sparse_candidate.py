"""Add the consensus-gated second attempt to the scored Evgen sparse finalist."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc2_evgen_v21_sparse_experts_candidate import (
    build_metadata as build_base_metadata,
    build_notebook as build_base_notebook,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_evgen_consensus_sparse"
)
KERNEL_ID = "intoxicatinglips/arc2-evgen-consensus-sparse"
KERNEL_TITLE = "ARC2 Evgen Consensus Sparse"
NOTEBOOK_NAME = "source.ipynb"
CONSENSUS_SELECTOR = ROOT / "src" / "arc2_consensus_diversity_selector.py"


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _patch_finalizer(source: str) -> str:
    source = source.replace(
        "from arc_decoder import ArcDecoder\n",
        "from arc_decoder import ArcDecoder\n"
        "from arc2_consensus_diversity_selector import select_all\n",
        1,
    )
    old_a = "selected_a=decA.run_selection_algo()"
    new_a = "selected_a=select_all(decA.decoded_results)[0]"
    if source.count(old_a) != 1:
        raise RuntimeError("Evgen pass-A selection anchor not found")
    source = source.replace(old_a, new_a, 1)
    old_p = "selected_p=pooled.run_selection_algo()"
    new_p = "selected_p=select_all(pooled.decoded_results)[0]"
    if source.count(old_p) != 1:
        raise RuntimeError("Evgen pooled selection anchor not found")
    source = source.replace(old_p, new_p, 1)
    old_guard = (
        "    if a1 is not None and not any(np.array_equal(a1,g) for g in top):\n"
        "        top=top[:1]+[a1] if top else [a1]\n"
        "        forced+=1\n"
    )
    new_guard = (
        "    if a1 is not None and (\n"
        "        not top or not np.array_equal(a1, top[0])\n"
        "    ):\n"
        "        distinct = [\n"
        "            g for g in top\n"
        "            if not np.array_equal(a1, g)\n"
        "        ]\n"
        "        top = [\n"
        "            a1,\n"
        "            distinct[0] if distinct else (\n"
        "                selected_a[basekey][1]\n"
        "                if len(selected_a.get(basekey, [])) > 1\n"
        "                else a1\n"
        "            ),\n"
        "        ]\n"
        "        forced+=1\n"
    )
    if source.count(old_guard) != 1:
        raise RuntimeError("Evgen attempt-1 guard anchor not found")
    source = source.replace(old_guard, new_guard, 1)
    return source


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook, checks = build_base_notebook()
    notebook = copy.deepcopy(notebook)
    final_index = next(
        index
        for index, cell in enumerate(notebook["cells"])
        if "selected_a=decA.run_selection_algo()" in _source(cell)
    )
    selector_source = CONSENSUS_SELECTOR.read_text(encoding="utf-8")
    compile(
        selector_source,
        "arc2_consensus_diversity_selector.py",
        "exec",
    )
    selector_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _lines(
            "%%writefile arc2_consensus_diversity_selector.py\n"
            + selector_source
        ),
    }
    notebook["cells"].insert(final_index, selector_cell)
    final_index += 1
    final_source = _patch_finalizer(_source(notebook["cells"][final_index]))
    notebook["cells"][final_index]["source"] = _lines(final_source)
    compile(final_source, "<evgen-consensus-finalizer>", "exec")
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    checks = {
        **checks,
        "consensus_selector_present": (
            joined.count(
                "%%writefile arc2_consensus_diversity_selector.py\n"
            )
            == 1
        ),
        "consensus_finalizer_import": (
            joined.count(
                "from arc2_consensus_diversity_selector import select_all"
            )
            == 1
        ),
        "consensus_attempt1_kgmon": (
            "selected_a=select_all(decA.decoded_results)[0]" in joined
        ),
        "consensus_pooled_selection": (
            "selected_p=select_all(pooled.decoded_results)[0]" in joined
        ),
        "consensus_attempt1_pinned": (
            "top = [\n            a1," in joined
            and "selected_a[basekey][1]" in joined
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"Evgen consensus candidate build failed: {checks}")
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
    metadata = build_base_metadata()
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "is_private": True,
        }
    )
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
        "# ARC2 Evgen Consensus Sparse\n\n"
        "- Exact scored Evgen V21 dual-pass base\n"
        "- Consensus gate: KGMon attempt 1, probmul hedge on disagreement\n"
        "- Exact-rule prefilter and attempt-2 overlay\n"
        "- Connector and 2x2 code-pack sparse experts\n"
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
            "kaggle_kernels/candidate_arc2_evgen_v21_sparse_experts"
        ),
        "treatment": {
            "base": "exact scored Evgen V21 dual-pass",
            "attempt_1": "KGMon top-1",
            "attempt_2": "consensus gate; full-probmul on disagreement",
            "exact_rule_prefilter": True,
            "exact_rule_overlay": True,
            "connector_attempt2_only": True,
            "code_pack_attempt2_only": True,
            "all_overlays_fail_open": True,
        },
        "evidence": {
            "consensus_panel": {
                "control": 9.833333333333332,
                "consensus": 10.333333333333334,
                "gained": ["36a08778_1"],
                "lost": [],
            },
            "full_120_panel": {
                "control": 31.83333333333333,
                "consensus": 32.83333333333333,
                "gained": ["a6f40cea_0"],
                "lost": [],
            },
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
