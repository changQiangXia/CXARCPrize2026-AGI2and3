"""Build a Lux half-cost A/B composite with all audited expert overlays."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc2_evgen_structural_sparse_candidate import (
    build_notebook as build_expert_source,
)
from src.build_arc2_lux_structural_candidate import (
    build_notebook as build_lux_source,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_lux_expert_composite"
)
KERNEL_ID = "intoxicatinglips/arc2-lux-expert-composite"
KERNEL_TITLE = "ARC2 Lux Expert Composite"
NOTEBOOK_NAME = "source.ipynb"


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


def _one_cell(notebook: dict, predicate, label: str) -> dict:
    matches = [
        cell for cell in notebook["cells"] if predicate(_source(cell))
    ]
    if len(matches) != 1:
        raise RuntimeError(f"expected one {label}, found {len(matches)}")
    return copy.deepcopy(matches[0])


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook, base_checks = build_lux_source()
    notebook = copy.deepcopy(notebook)
    expert_notebook, expert_checks = build_expert_source()
    if not all(base_checks.values()) or not all(expert_checks.values()):
        raise RuntimeError(
            f"base validation failed: base={base_checks}, "
            f"experts={expert_checks}"
        )

    experts = {
        "d4": _one_cell(
            expert_notebook,
            lambda text: text.startswith(
                "%%writefile arc2_d4_tools.py\n"
            ),
            "D4 tools cell",
        ),
        "candidate": _one_cell(
            expert_notebook,
            lambda text: text.startswith(
                "%%writefile candidate_solver.py\n"
            ),
            "Astra candidate cell",
        ),
        "astra": _one_cell(
            expert_notebook,
            lambda text: text.startswith(
                "%%writefile astra_bridge.py\n"
            ),
            "Astra bridge cell",
        ),
        "rules": _one_cell(
            expert_notebook,
            lambda text: "_RULE_PAYLOADS = {" in text,
            "rule payload cell",
        ),
        "rule_precompute": _one_cell(
            expert_notebook,
            lambda text: (
                "[exact-rule prefilter] fully covered tasks:" in text
            ),
            "rule precompute cell",
        ),
        "connector": _one_cell(
            expert_notebook,
            lambda text: text.startswith(
                "%%writefile connector_assembly_expert.py\n"
            ),
            "connector module cell",
        ),
        "code_pack": _one_cell(
            expert_notebook,
            lambda text: text.startswith(
                "%%writefile arc2_code_pack_expert.py\n"
            ),
            "code-pack module cell",
        ),
        "rule_overlay": _one_cell(
            expert_notebook,
            lambda text: (
                "overlay_unique_rules(" in text
                and "rule_submission" in text
            ),
            "rule overlay cell",
        ),
        "sparse_overlay": _one_cell(
            expert_notebook,
            lambda text: "for expert_name, expert in experts:" in text,
            "sparse overlay cell",
        ),
    }
    finalizer = _one_cell(
        expert_notebook,
        lambda text: (
            "finalizer_code = r'''" in text
            and "selected_a=select_all" in text
        ),
        "expert finalizer cell",
    )
    finalizer_source = _replace_once(
        _source(finalizer),
        "run_name='.second'",
        "run_name='.b'",
        "Lux B-pass tag",
    )
    finalizer["source"] = _lines(finalizer_source)

    old_finalizer_indices = [
        index
        for index, cell in enumerate(notebook["cells"])
        if (
            "from arc2_consensus_diversity_selector import select_all"
            in _source(cell)
            and "sel_a = select_all(dec_a.decoded_results)[0]"
            in _source(cell)
            and "n_b = pooled.load_decoded_results" in _source(cell)
        )
    ]
    if len(old_finalizer_indices) != 1:
        raise RuntimeError(
            f"expected one Lux finalizer, found {old_finalizer_indices}"
        )
    old_finalizer_index = old_finalizer_indices[0]
    pass_a_indices = [
        index
        for index, cell in enumerate(notebook["cells"])
        if "# Pass A" in _source(cell)
    ]
    if len(pass_a_indices) != 1:
        raise RuntimeError(f"expected one Pass A cell, found {pass_a_indices}")
    pass_a_index = pass_a_indices[0]
    pass_a_cell = copy.deepcopy(notebook["cells"][pass_a_index])
    pass_a_cell["source"] = _lines(
        _replace_once(
            _source(pass_a_cell),
            '    "ARC_N_EVAL_AUG": os.getenv("ARC_N_EVAL_AUG", "1"),\n',
            '    "ARC_N_EVAL_AUG": os.getenv("ARC_N_EVAL_AUG", "1"),\n'
            '    "ARC_SKIP_TASKS_FILE": '
            '"/kaggle/working/rule_skip_tasks.json",\n',
            "Lux rule-skip environment",
        )
    )
    notebook["cells"][pass_a_index] = pass_a_cell

    modules = [
        experts["d4"],
        experts["candidate"],
        experts["astra"],
        experts["rules"],
        experts["rule_precompute"],
        experts["connector"],
        experts["code_pack"],
    ]
    notebook["cells"][pass_a_index:pass_a_index] = modules
    old_finalizer_index += len(modules)

    notebook["cells"][old_finalizer_index] = finalizer
    notebook["cells"].extend(
        [experts["rule_overlay"], experts["sparse_overlay"]]
    )
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    checks = {
        **base_checks,
        "astra_modules_once": (
            joined.count("%%writefile astra_bridge.py\n") == 1
            and joined.count("%%writefile candidate_solver.py\n") == 1
        ),
        "rule_payload_once": joined.count("_RULE_PAYLOADS = {") == 1,
        "rule_precompute_before_pass_a": (
            joined.index("[exact-rule prefilter] fully covered tasks:")
            < joined.index("# Pass A")
        ),
        "rule_skip_both_passes": (
            joined.count(
                'ARC_SKIP_TASKS_FILE": '
                '"/kaggle/working/rule_skip_tasks.json"'
            )
            == 1
        ),
        "expert_finalizer_uses_b_pass": (
            "run_name='.b'" in joined
            and "selected_a=select_all(decA.decoded_results)[0]" in joined
        ),
        "rule_overlay_after_finalizer": (
            joined.index("overlay_unique_rules(")
            > joined.index("finalizer_code = r'''")
        ),
        "sparse_overlay_after_rule": (
            joined.index("for expert_name, expert in experts:")
            > joined.index("overlay_unique_rules(")
        ),
        "attempt2_distinctness_repair": (
            "or np.array_equal(top[0], top[1])" in joined
        ),
        "sparse_staged_commit": (
            "staged_submission = copy.deepcopy(sparse_submission)" in joined
            and "sparse_submission = staged_submission" in joined
        ),
        "under_one_megabyte": (
            len(json.dumps(notebook, ensure_ascii=False).encode("utf-8"))
            < 1_000_000
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"Lux expert composite build failed: {checks}")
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
    base_metadata = json.loads(
        (
            ROOT
            / "kaggle_kernels"
            / "candidate_arc2_lux_structural"
            / "kernel-metadata.json"
        ).read_text(encoding="utf-8")
    )
    metadata = dict(base_metadata)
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
        "# ARC2 Lux Expert Composite\n\n"
        "- Lux half-cost A/B source: 64 TTT sequences, 8 views per pass\n"
        "- Pass A top-1 remains the frozen attempt-1 anchor\n"
        "- Structural and strict cross-pass consensus attempt-2 selection\n"
        "- Exact-rule prefilter and attempt-2 overlay\n"
        "- Astra, connector, and 2x2 code-pack experts\n"
        "- Every overlay is attempt-2-only and fail-open\n"
        "- No remote dev or scoring authorization\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "base_candidate": "kaggle_kernels/candidate_arc2_lux_structural",
        "treatment": {
            "base": "half-cost dual-pass NVARC: 64 TTT sequences, 8 views",
            "attempt_1": "pass-A KGMon top-1, frozen",
            "selector": "structural runner-up plus strict cross-pass consensus",
            "rule_prefilter": True,
            "rule_overlay": "attempt-2-only exact-rule union",
            "astra": "attempt-2-only, fail-open",
            "connector": "attempt-2-only, staged fail-open",
            "code_pack": "attempt-2-only, staged fail-open",
        },
        "evidence": {
            "lux_ab_smoke": (
                "research/ARC2_LUX_STRUCTURAL_SMOKE_AB_20261102.json"
            ),
            "rule_test_shaped": {
                "exact_outputs": 82,
                "tasks": 76,
                "wrong": 0,
            },
            "expert_smoke": {
                "astra": ["0934a4d8_0"],
                "sparse": [
                    "cbebaa4b_0",
                    "cbebaa4b_1",
                    "f560132c_1",
                ],
                "known_losses": [],
            },
            "hidden_parity": "unverified",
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
