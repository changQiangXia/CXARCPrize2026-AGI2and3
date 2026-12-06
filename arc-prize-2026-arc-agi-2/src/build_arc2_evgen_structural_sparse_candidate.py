"""Build the Evgen sparse finalist with structural-diversity attempt 2."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc2_evgen_consensus_sparse_candidate import (
    build_notebook as build_consensus_notebook,
)
from src.build_arc2_evgen_v21_sparse_experts_candidate import (
    build_metadata as build_base_metadata,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_evgen_structural_sparse"
)
KERNEL_ID = "intoxicatinglips/arc2-evgen-structural-sparse"
KERNEL_TITLE = "ARC2 Evgen Structural Sparse"
NOTEBOOK_NAME = "source.ipynb"
SELECTOR_PATH = ROOT / "src" / "arc2_structural_diversity_selector.py"
P4_AUDIT = ROOT / "research" / "ARC2_P4_STRUCTURAL_SELECTOR_20261102.json"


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


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook, checks = build_consensus_notebook()
    notebook = copy.deepcopy(notebook)
    selector = SELECTOR_PATH.read_text(encoding="utf-8")
    compile(selector, SELECTOR_PATH.name, "exec")
    matches = [
        index
        for index, cell in enumerate(notebook["cells"])
        if _source(cell).startswith(
            "%%writefile arc2_consensus_diversity_selector.py\n"
        )
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one consensus selector cell, found {matches}"
        )
    index = matches[0]
    notebook["cells"][index]["source"] = _lines(
        "%%writefile arc2_consensus_diversity_selector.py\n" + selector
    )
    finalizer_matches = [
        index
        for index, cell in enumerate(notebook["cells"])
        if "selected_a=select_all(decA.decoded_results)[0]" in _source(cell)
    ]
    if len(finalizer_matches) != 1:
        raise RuntimeError(
            "expected one embedded finalizer, found "
            f"{finalizer_matches}"
        )
    finalizer_index = finalizer_matches[0]
    old_guard = (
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
    new_guard = (
        "    if a1 is not None:\n"
        "        distinct = [\n"
        "            g for g in top\n"
        "            if not np.array_equal(a1, g)\n"
        "        ]\n"
        "        if not distinct and len(selected_a.get(basekey, [])) > 1:\n"
        "            candidate = selected_a[basekey][1]\n"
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
        "            forced+=1\n"
    )
    notebook["cells"][finalizer_index]["source"] = _lines(
        _replace_once(
            _source(notebook["cells"][finalizer_index]),
            old_guard,
            new_guard,
            "structural attempt-2 repair",
        )
    )
    sparse_matches = [
        index
        for index, cell in enumerate(notebook["cells"])
        if "for expert_name, expert in experts:" in _source(cell)
    ]
    if len(sparse_matches) != 1:
        raise RuntimeError(
            f"expected one sparse overlay, found {sparse_matches}"
        )
    sparse_index = sparse_matches[0]
    sparse_source = _source(notebook["cells"][sparse_index])
    old_sparse = (
        "for expert_name, expert in experts:\n"
        "    expert_diagnostics = {}\n"
        "    replaced = 0\n"
        "    try:\n"
        "        for task_id, task in challenges.items():\n"
        "            for index, test_case in enumerate(task[\"test\"]):\n"
        "                entry = sparse_submission[task_id][index]\n"
    )
    new_sparse = (
        "for expert_name, expert in experts:\n"
        "    expert_diagnostics = {}\n"
        "    replaced = 0\n"
        "    staged_submission = copy.deepcopy(sparse_submission)\n"
        "    try:\n"
        "        for task_id, task in challenges.items():\n"
        "            for index, test_case in enumerate(task[\"test\"]):\n"
        "                entry = staged_submission[task_id][index]\n"
    )
    sparse_source = _replace_once(
        sparse_source,
        old_sparse,
        new_sparse,
        "sparse staged mutation",
    )
    sparse_source = _replace_once(
        sparse_source,
        "        sparse_diagnostics[expert_name] = {\n"
        "            \"status\": f\"ok:{replaced}\",\n"
        "            \"outputs\": expert_diagnostics,\n"
        "        }\n",
        "        sparse_submission = staged_submission\n"
        "        sparse_diagnostics[expert_name] = {\n"
        "            \"status\": f\"ok:{replaced}\",\n"
        "            \"outputs\": expert_diagnostics,\n"
        "        }\n",
        "sparse commit",
    )
    notebook["cells"][sparse_index]["source"] = _lines(sparse_source)
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    new_checks = {
        **checks,
        "structural_selector_present_once": (
            joined.count(
                "%%writefile arc2_consensus_diversity_selector.py\n"
            )
            == 1
        ),
        "structural_selector_present": (
            "structural_max_agreement" in joined
        ),
        "structural_tie_diagnostics": (
            "structural_tie" in joined
            and "probmul_second_difference" in joined
        ),
        "consensus3_stacked": (
            "consensus3_stacked" in joined
            and "_consensus3_choice" in joined
        ),
        "attempt1_still_kgmon_top1": (
            "attempt1 = base_kg[0]" in joined
        ),
        "adapter_hedge_retained": (
            "adapter_diversity" in joined
            and "support / views >= 0.75" in joined
        ),
        "attempt2_distinctness_repair": (
            "or np.array_equal(top[0], top[1])" in joined
            and "not distinct and len(selected_a.get(basekey, [])) > 1"
            in joined
        ),
        "second_pass_tag_supported": (
            '".second" in source' in joined
        ),
        "second_pass_store_wired": (
            "B_DIR='/kaggle/inference_outputs_b'" in joined
            and "run_name='.second'" in joined
            and "pooled.load_decoded_results(B_DIR,run_name='.second')"
            in joined
        ),
        "sparse_experts_stage_before_commit": (
            "staged_submission = copy.deepcopy(sparse_submission)" in joined
            and "entry = staged_submission[task_id][index]" in joined
            and "sparse_submission = staged_submission" in joined
        ),
    }
    if not all(new_checks.values()):
        raise RuntimeError(
            f"Evgen structural candidate build failed: {new_checks}"
        )
    return notebook, new_checks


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
        "# ARC2 Evgen Structural Sparse\n\n"
        "- Exact scored Evgen V21 dual-pass base\n"
        "- KGMon top-1 attempt 1, always frozen\n"
        "- Attempt 2 is repaired to a distinct pass-A runner-up if needed\n"
        "- Probmul hedge on selector disagreement\n"
        "- On agreement, use the more structurally distinct runner-up\n"
        "- Stack a strict 3-of-4 top-two metric-consensus third candidate\n"
        "  supported by both passes and rank one in at least one ranking\n"
        "- The selector retains adapter-C compatibility, but this candidate does\n"
        "  not attach an adapter dataset or generate a p3 pass\n"
        "- Exact-rule prefilter, connector, and 2x2 code-pack experts remain\n"
        "- No remote dev or scoring authorization\n",
        encoding="utf-8",
    )
    audit = json.loads(P4_AUDIT.read_text(encoding="utf-8"))
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "base_candidate": (
            "kaggle_kernels/candidate_arc2_evgen_consensus_sparse"
        ),
        "treatment": {
            "base": "exact scored Evgen V21 dual-pass",
            "attempt_1": "KGMon top-1, frozen",
            "attempt_2_distinctness": (
                "duplicate attempt slots are repaired with a distinct pass-A "
                "runner-up when available"
            ),
            "disagreement": "first distinct probmul top-2 hedge",
            "agreement": "more structurally distinct KGMon/probmul runner-up",
            "metric_consensus": (
                "stack a third candidate only when it appears in at least "
                "3 of 4 KGMon/augmentation-NLL top-two rankings, is in both "
                "passes' top two, and is rank one in at least one ranking"
            ),
            "adapter": (
                "p3 compatibility branch retained in code; no adapter pass "
                "or adapter dataset is attached in this candidate"
            ),
            "exact_rule_prefilter": True,
            "exact_rule_overlay": True,
            "connector_attempt2_only": True,
            "code_pack_attempt2_only": True,
            "all_overlays_fail_open": True,
        },
        "evidence": {
            "full_120_panel": {
                "kgmon": audit["kgmon"]["score"],
                "consensus": audit["consensus_reference"]["score"],
                "structural_max": audit["structural_max_reference"]["score"],
                "candidate_selector": audit[
                    "candidate_selector_reference"
                ]["score"],
                "gained_vs_consensus": audit[
                    "candidate_selector_reference"
                ][
                    "gained_vs_consensus"
                ],
                "lost_vs_consensus": audit[
                    "candidate_selector_reference"
                ][
                    "lost_vs_consensus"
                ],
                "gained_vs_structural_max": audit[
                    "candidate_selector_reference"
                ]["gained_vs_structural_max"],
                "lost_vs_structural_max": audit[
                    "candidate_selector_reference"
                ]["lost_vs_structural_max"],
            },
            "independent_panels": {
                name: {
                    "kgmon": values["kgmon"]["score"],
                    "consensus": values["consensus"]["score"],
                    "structural_max": values["structural_max"]["score"],
                    "candidate_selector": values["candidate_selector"][
                        "score"
                    ],
                    "gained_vs_kgmon": values["consensus3_stacked"][
                        "gained_vs_kgmon"
                    ],
                    "lost_vs_kgmon": values["consensus3_stacked"][
                        "lost_vs_kgmon"
                    ],
                }
                for name, values in audit["independent_panels"].items()
            },
            "sparse_expert_replay": {
                "full_pool_delta_task_units": 1.5,
                "gained_outputs": [
                    "cbebaa4b_0",
                    "cbebaa4b_1",
                    "f560132c_1",
                ],
                "known_losses": [],
            },
            "astra_replay": {
                "full_pool_delta_task_units": 1.0,
                "promoted_outputs": ["0934a4d8_0"],
                "known_losses": [],
            },
            "local_composite_reference": {
                "task_units": 37.333333333333336,
                "percentage": 31.11111111111111,
                "claim_boundary": (
                    "Frozen local public-evaluation candidate pool; not a "
                    "hidden-score estimate."
                ),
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
