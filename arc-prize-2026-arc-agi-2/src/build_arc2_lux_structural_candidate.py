"""Build a structural-selector derivative of the Lux half-cost dual-pass source."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SOURCE_NOTEBOOK = (
    ROOT
    / "research"
    / "public_refresh_20261102"
    / "lux_nvarc"
    / "arc2-nvarc-v1.ipynb"
)
SOURCE_METADATA = SOURCE_NOTEBOOK.with_name("kernel-metadata.json")
OUTPUT_DIR = ROOT / "kaggle_kernels" / "candidate_arc2_lux_structural"
KERNEL_ID = "intoxicatinglips/arc2-lux-structural"
KERNEL_TITLE = "ARC2 Lux Structural"
NOTEBOOK_NAME = "source.ipynb"
SELECTOR_PATH = ROOT / "src" / "arc2_structural_diversity_selector.py"
AUDIT_PATH = ROOT / "research" / "ARC2_P4_STRUCTURAL_SELECTOR_20261102.json"


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one match, found {count}")
    return text.replace(old, new, 1)


def _patch_finalizer(source: str) -> str:
    source = _replace_once(
        source,
        "from arc_decoder import ArcDecoder\n",
        "from arc_decoder import ArcDecoder\n"
        "from arc2_consensus_diversity_selector import select_all\n",
        "selector import",
    )
    source = _replace_once(
        source,
        "sel_a = dec_a.run_selection_algo()",
        "sel_a = select_all(dec_a.decoded_results)[0]",
        "pass-A selector",
    )
    source = _replace_once(
        source,
        "sel_p = pooled.run_selection_algo()",
        "sel_p = select_all(pooled.decoded_results)[0]",
        "pooled selector",
    )
    old_guard = (
        "    if a1 is not None and not any(np.array_equal(a1, g) for g in top):\n"
        "        top = (top[:1] + [a1]) if top else [a1]\n"
        "        n_forced += 1\n"
    )
    new_guard = (
        "    if a1 is not None:\n"
        "        distinct = [\n"
        "            g for g in top\n"
        "            if not np.array_equal(a1, g)\n"
        "        ]\n"
        "        if not distinct and len(sel_a.get(bk, [])) > 1:\n"
        "            candidate = sel_a[bk][1]\n"
        "            if not np.array_equal(a1, candidate):\n"
        "                distinct = [candidate]\n"
        "        repaired = (\n"
        "            not top\n"
        "            or not np.array_equal(a1, top[0])\n"
        "            or len(top) < 2\n"
        "            or np.array_equal(top[0], top[1])\n"
        "        )\n"
        "        if repaired:\n"
        "            top = [a1, distinct[0] if distinct else a1]\n"
        "            n_forced += 1\n"
    )
    source = _replace_once(
        source,
        old_guard,
        new_guard,
        "pass-A top-1 guard",
    )
    return source


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook = json.loads(SOURCE_NOTEBOOK.read_text(encoding="utf-8"))
    notebook = copy.deepcopy(notebook)
    finalizer_index = next(
        (
            index
            for index, cell in enumerate(notebook["cells"])
            if (
                "sel_a = dec_a.run_selection_algo()" in _source(cell)
                and "sel_p = pooled.run_selection_algo()" in _source(cell)
            )
        ),
        None,
    )
    if finalizer_index is None:
        raise RuntimeError("Lux finalizer cell not found")
    selector = SELECTOR_PATH.read_text(encoding="utf-8")
    compile(selector, SELECTOR_PATH.name, "exec")
    selector_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _lines(
            "%%writefile arc2_consensus_diversity_selector.py\n" + selector
        ),
    }
    notebook["cells"].insert(finalizer_index, selector_cell)
    finalizer_index += 1
    finalizer = _patch_finalizer(_source(notebook["cells"][finalizer_index]))
    compile(finalizer, "<lux-structural-finalizer>", "exec")
    notebook["cells"][finalizer_index]["source"] = _lines(finalizer)
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    checks = {
        "source_cell_count_10": len(
            json.loads(SOURCE_NOTEBOOK.read_text(encoding="utf-8"))["cells"]
        )
        == 10,
        "selector_written_once": (
            joined.count(
                "%%writefile arc2_consensus_diversity_selector.py\n"
            )
            == 1
        ),
        "selector_import_once": (
            joined.count(
                "from arc2_consensus_diversity_selector import select_all"
            )
            == 1
        ),
        "pass_a_selection_replaced": (
            "sel_a = select_all(dec_a.decoded_results)[0]" in joined
        ),
        "pooled_selection_replaced": (
            "sel_p = select_all(pooled.decoded_results)[0]" in joined
        ),
        "attempt1_pinned_to_pass_a": (
            "sel_a[bk][1]" in joined
            and "not np.array_equal(a1, top[0])" in joined
        ),
        "structural_max_present": (
            "structural_max_agreement" in joined
        ),
        "consensus3_present": (
            "consensus3_stacked" in joined
            and "_consensus3_choice" in joined
        ),
        "b_pass_supported": '".p2" in source or ".b" in source' in joined,
        "no_competition_submit_call": "competitions submit" not in joined,
        "under_one_megabyte": (
            len(json.dumps(notebook, ensure_ascii=False).encode("utf-8"))
            < 1_000_000
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"Lux structural build failed: {checks}")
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
    metadata = json.loads(SOURCE_METADATA.read_text(encoding="utf-8"))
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
        "# ARC2 Lux Structural\n\n"
        "- Exact Lux half-cost two-pass NVARC source\n"
        "- Pass A top-1 remains the frozen attempt-1 anchor\n"
        "- Duplicate attempt-2 slots are repaired from the pass-A runner-up\n"
        "- Structural runner-up selection across A/B pools\n"
        "- Strict 3-of-4 metric-consensus third-candidate stack with support\n"
        "  in both passes and a required rank-one appearance\n"
        "- No rule or sparse-expert overlay in this challenger\n"
        "- No remote dev or scoring authorization\n",
        encoding="utf-8",
    )
    audit = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "upstream": {
            "kernel": "luxluxshan/arc2-nvarc-v1",
            "notebook": str(SOURCE_NOTEBOOK),
            "notebook_sha256": _sha(SOURCE_NOTEBOOK),
            "claimed_public_range": "33.89-35.97",
            "claim_boundary": (
                "Public source-reported runtime scores; stochastic and not "
                "independently reproduced by this package."
            ),
        },
        "treatment": {
            "base": "half-cost dual-pass NVARC: 64 TTT sequences, 8 views",
            "attempt_1": "pass-A KGMon top-1, frozen",
            "attempt_2_distinctness": (
                "duplicate attempt slots are repaired with a distinct pass-A "
                "runner-up when available"
            ),
            "agreement": "more structurally distinct A/B runner-up",
            "disagreement": "first distinct probmul candidate",
            "metric_consensus": (
                "strict 3-of-4 pass/metric top-two stack with at least one "
                "rank-one appearance and top-two support in both passes"
            ),
            "p3_adapter": "not attached",
            "rule_overlay": "not included",
            "sparse_experts": "not included",
        },
        "evidence": {
            "selector_public_pool": audit["candidate_selector_reference"],
            "selector_independent_panels": {
                name: values["candidate_selector"]
                for name, values in audit["independent_panels"].items()
            },
            "end_to_end_lux_parity": "not tested",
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
            "selector": {
                "path": str(SELECTOR_PATH),
                "sha256": _sha(SELECTOR_PATH),
                "bytes": SELECTOR_PATH.stat().st_size,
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
