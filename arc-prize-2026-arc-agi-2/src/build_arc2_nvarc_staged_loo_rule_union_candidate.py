"""Add the audited exact-rule union to the source-bound staged candidate."""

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

from src.build_arc2_nvarc_staged_loo_candidate import (
    CONTROL_DIR,
    OUTPUT_DIR as BASE_OUTPUT_DIR,
    build_notebook as build_base_notebook,
    build_metadata as build_base_metadata,
)
from src.build_arc2_koushik_task_loo_object_union_skip_candidate import (
    _lines,
    _sha,
    _source,
    _writefile_cell,
)


RULE_NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_aggressive_object_union_skip"
    / "candidate_arc2_koushik_aggressive_object_union_skip.ipynb"
)
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "candidate_arc2_nvarc_staged_loo_rule_union"
)
NOTEBOOK_NAME = "candidate_arc2_nvarc_staged_loo_rule_union.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-nvarc-staged-loo-rule-union"
KERNEL_TITLE = "ARC2 NVARC Staged LOO Rule Union"
RULE_MODULES = (
    "exact_rule_library.py",
    "exact_rule_library_plus.py",
    "exact_rule_library_extended.py",
    "exact_rule_attempt2_overlay.py",
    "exact_rule_library_union_extended.py",
)


def _module_source(notebook: dict[str, Any], name: str) -> str:
    matches = [
        _source(cell)
        for cell in notebook["cells"]
        if _source(cell).startswith(f"%%writefile {name}\n")
    ]
    if len(matches) != 1:
        raise RuntimeError(f"expected one {name} source, found {len(matches)}")
    return matches[0].split("\n", 1)[1]


def _rule_overlay_source() -> str:
    return r'''

# Exact-rule attempt-2 overlay. attempt_1 remains byte-frozen.
import copy
pre_rule_submission = copy.deepcopy(submission)
rule_status = "not_run"
try:
    import exact_rule_library_union_extended as exact_rule_library
    from exact_rule_attempt2_overlay import overlay_unique_rules

    submission, rule_diagnostics = overlay_unique_rules(
        data.queries,
        pre_rule_submission,
        exact_rule_library,
        time_budget_seconds=180,
    )
    assert set(submission) == set(pre_rule_submission)
    for task_id in pre_rule_submission:
        assert len(submission[task_id]) == len(pre_rule_submission[task_id])
        for after, before in zip(
            submission[task_id], pre_rule_submission[task_id]
        ):
            assert after["attempt_1"] == before["attempt_1"]
            for name in ("attempt_1", "attempt_2"):
                if not exact_rule_library.valid_grid(after[name]):
                    raise ValueError(f"invalid grid after rule union: {task_id}/{name}")
    replaced = sum(
        info.get("status") == "attempt2_replaced"
        for info in rule_diagnostics.values()
    )
    rule_status = f"ok:{replaced}"
    with open("exact_rule_diagnostics.json", "w") as f:
        json.dump(rule_diagnostics, f, indent=2)
    with open("pre_rule_submission.json", "w") as f:
        json.dump(pre_rule_submission, f)
    with open("submission.json", "w") as f:
        json.dump(submission, f)
except Exception as rule_exc:
    submission = pre_rule_submission
    rule_status = f"fail_open:{type(rule_exc).__name__}:{rule_exc}"
    print("*** exact-rule union failed open:", rule_status)
    with open("submission.json", "w") as f:
        json.dump(submission, f)

with open("exact_rule_status.json", "w") as f:
    json.dump({"status": rule_status}, f)
'''


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook, base_checks = build_base_notebook()
    notebook = copy.deepcopy(notebook)
    rule_notebook = json.loads(RULE_NOTEBOOK.read_text(encoding="utf-8"))
    finalizer_indices = [
        index
        for index, cell in enumerate(notebook["cells"])
        if "decoder.run_rank_fusion_selection_algo()" in _source(cell)
    ]
    if len(finalizer_indices) != 1:
        raise RuntimeError("exact-rule finalizer anchor not found")
    finalizer_index = finalizer_indices[0]
    rule_cells = [
        _writefile_cell(name, _module_source(rule_notebook, name))
        for name in RULE_MODULES
    ]
    notebook["cells"][finalizer_index:finalizer_index] = rule_cells
    finalizer_cell = notebook["cells"][finalizer_index + len(rule_cells)]
    finalizer_cell["source"] = _lines(
        _source(finalizer_cell) + _rule_overlay_source()
    )
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    checks = {
        **base_checks,
        "rule_modules_present": all(
            joined.count(f"%%writefile {name}\n") == 1
            for name in RULE_MODULES
        ),
        "rule_union_imported_after_selection": (
            joined.index("decoder.run_rank_fusion_selection_algo()")
            < joined.index("import exact_rule_library_union_extended as")
        ),
        "rule_overlay_attempt1_guard": (
            'after["attempt_1"] == before["attempt_1"]' in joined
        ),
        "rule_overlay_fails_open": "exact-rule union failed open" in joined,
    }
    if not all(checks.values()):
        raise RuntimeError(f"NVARC rule-union build failed: {checks}")
    return notebook, checks


def build_metadata() -> dict[str, Any]:
    metadata = build_base_metadata()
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
        json.dumps(notebook, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    paths["metadata"].write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    paths["readme"].write_text(
        "# ARC2 NVARC Staged LOO Rule Union\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Source-bound NVARC staged LOO candidate\n"
        "- Exact-rule + audited object-remap union on attempt_2\n"
        "- attempt_1 frozen; union fails open\n"
        "- No remote authorization\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "base_candidate": str(BASE_OUTPUT_DIR),
        "base_control": str(CONTROL_DIR),
        "mechanism": {
            "staged_loo": True,
            "stable_scoring_seed": True,
            "exact_rule_union": True,
            "attempt1_frozen": True,
            "rule_overlay_fails_open": True,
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
        "claim_boundary": (
            "Rule union is high-precision on audited public corpora but does "
            "not change the matched public-evaluation panel. No hidden-score "
            "claim is made."
        ),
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
    print(json.dumps(build(args.output_dir, force=args.force), indent=2))


if __name__ == "__main__":
    main()
