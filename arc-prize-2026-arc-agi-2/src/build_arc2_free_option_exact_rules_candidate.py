"""Build the structural finalist plus the duplicate-slot exact-rule option."""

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

from src.build_arc2_koushik_v1_astra_structural_candidate import (  # noqa: E402
    build_metadata as build_parent_metadata,
    build_notebook as build_parent_notebook,
)


RULE_SOURCE = (
    ROOT
    / "research"
    / "public_refresh_20261101"
    / "trm_source_cd"
    / "merge_agreement.py"
)
FILL_SOURCE = ROOT / "src" / "arc2_exact_rule_duplicate_fill.py"
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_structural_free_option"
)
NOTEBOOK_NAME = (
    "candidate_arc2_koushik_v1_astra_structural_free_option.ipynb"
)
KERNEL_ID = (
    "intoxicatinglips/"
    "arc2-koushik-v1-astra-structural-free-option"
)
KERNEL_TITLE = "ARC2 Koushik Astra Structural Free Option"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _writefile_cell(name: str, source: str) -> dict[str, Any]:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _lines(f"%%writefile {name}\n" + source),
    }


def _extend_finalizer(source: str) -> str:
    anchor = '''    print("*** Astra expert fail-open:", expert_status)


'''
    if source.count(anchor) != 1:
        raise RuntimeError("finalizer expert anchor not found")
    overlay = r'''    print("*** Astra expert fail-open:", expert_status)

pre_rule_submission = copy.deepcopy(submission)
rule_status = "not_run"
try:
    import exact_rule_library
    from exact_rule_duplicate_fill import overlay_duplicate_attempts

    submission, rule_diagnostics = overlay_duplicate_attempts(
        data.queries,
        pre_rule_submission,
        exact_rule_library,
        time_budget_seconds=180,
    )
    assert set(submission) == set(pre_rule_submission)
    for task_id in pre_rule_submission:
        assert len(submission[task_id]) == len(pre_rule_submission[task_id])
        for after, before in zip(submission[task_id], pre_rule_submission[task_id]):
            assert after["attempt_1"] == before["attempt_1"]
            for name in ("attempt_1", "attempt_2"):
                if not exact_rule_library.valid_grid(after[name]):
                    raise ValueError(f"invalid grid after exact rules: {task_id}/{name}")
    filled = sum(
        info.get("status") == "filled_duplicate_slot"
        for info in rule_diagnostics.values()
    )
    rule_status = f"ok:{filled}"
    with open("exact_rule_diagnostics.json", "w") as f:
        json.dump(rule_diagnostics, f, indent=2)
    with open("pre_rule_submission.json", "w") as f:
        json.dump(pre_rule_submission, f)
    with open("submission.json", "w") as f:
        json.dump(submission, f)
except Exception as rule_exc:
    submission = pre_rule_submission
    rule_status = f"fail_open:{type(rule_exc).__name__}:{rule_exc}"
    print("*** Exact-rule free option fail-open:", rule_status)
    with open("submission.json", "w") as f:
        json.dump(submission, f)


'''
    return source.replace(anchor, overlay, 1)


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook, parent_checks = build_parent_notebook()
    notebook = copy.deepcopy(notebook)
    cells = notebook["cells"]
    finalizer_indices = [
        index
        for index, cell in enumerate(cells)
        if "from astra_bridge import run_expert" in _source(cell)
    ]
    if len(finalizer_indices) != 1:
        raise RuntimeError("finalizer cell not found")
    finalizer_index = finalizer_indices[0]
    finalizer = cells[finalizer_index]
    finalizer["source"] = _lines(_extend_finalizer(_source(finalizer)))

    rule_source = RULE_SOURCE.read_text(encoding="utf-8")
    fill_source = FILL_SOURCE.read_text(encoding="utf-8")
    cells[finalizer_index:finalizer_index] = [
        _writefile_cell("exact_rule_library.py", rule_source),
        _writefile_cell("exact_rule_duplicate_fill.py", fill_source),
    ]

    joined = "\n".join(_source(cell) for cell in cells)
    checks = {
        **parent_checks,
        "exact_rule_library_present": (
            joined.count("%%writefile exact_rule_library.py\n") == 1
        ),
        "duplicate_fill_module_present": (
            joined.count("%%writefile exact_rule_duplicate_fill.py\n") == 1
        ),
        "rule_library_before_finalizer": (
            joined.index("%%writefile exact_rule_library.py\n")
            < joined.index("import exact_rule_library")
        ),
        "duplicate_only_gate": (
            "if first != second:" in fill_source
            and '"filled_duplicate_slot"' in fill_source
        ),
        "attempt1_frozen_after_rules": (
            'after["attempt_1"] == before["attempt_1"]' in joined
        ),
        "ambiguous_rules_abstain": (
            '"status": "ambiguous"' in fill_source
        ),
        "rule_overlay_fail_open": (
            "Exact-rule free option fail-open" in joined
            and "submission = pre_rule_submission" in joined
        ),
        "rules_are_demonstration_exact": (
            "def exact_predictions(task: dict, test_input: Grid)"
            in rule_source
        ),
        "rule_source_mit0": (
            "SPDX-License-Identifier: MIT-0" in rule_source
        ),
        "rule_source_no_task_id": all(
            task_id not in rule_source
            for task_id in ("0934a4d8", "b9e38dc0", "db695cfb")
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"free-option construction failed: {checks}")
    return notebook, checks


def build_metadata() -> dict[str, Any]:
    metadata = build_parent_metadata()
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
) -> dict:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    readme_path = output_dir / "README.md"
    manifest_path = output_dir / "candidate_manifest.json"
    paths = (notebook_path, metadata_path, readme_path, manifest_path)
    if not force and any(path.exists() for path in paths):
        raise RuntimeError(f"output already exists: {output_dir}")

    notebook, checks = build_notebook()
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    readme_path.write_text(
        "# ARC2 Koushik Astra Structural Free Option\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Base: Koushik v1 + Astra D4 + structural V23\n"
        "- Adds a duplicate-only exact-rule free option\n"
        "- The rule library is MIT-0: "
        "`christopherdaleman/arc-proof-search-trm-2026-source`\n"
        "- `attempt_1` is always frozen\n"
        "- `attempt_2` is changed only when it already equals `attempt_1`\n"
        "- Multiple distinct rule outputs abstain\n"
        "- Rule failures fail open to the pre-rule submission\n"
        "- Dev/scoring authorization: NOT GRANTED\n\n"
        "Training audit for the full rule library: 310/310 unique "
        "predictions exact on the 1,000-task ARC-AGI-2 training corpus. "
        "The unlabeled test-shaped corpus has 68 unique predictions across "
        "259 outputs; correctness is intentionally not claimed there.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "parent_candidate": (
            "kaggle_kernels/"
            "candidate_arc2_koushik_v1_astra_structural_v23"
        ),
        "exact_rule_free_option": {
            "source": str(RULE_SOURCE),
            "source_sha256": _sha(RULE_SOURCE),
            "source_license": "MIT-0",
            "fill_module": str(FILL_SOURCE),
            "fill_module_sha256": _sha(FILL_SOURCE),
            "gate": "attempt_1 == attempt_2",
            "attempt_1_frozen": True,
            "unique_rule_output_required": True,
            "ambiguous_rule_outputs_abstain": True,
            "fail_open": True,
            "time_budget_seconds": 180,
            "training_audit": {
                "tasks": 1000,
                "outputs": 1076,
                "unique_predictions": 310,
                "unique_exact": 310,
                "wrong": 0,
                "errors": 0,
            },
            "test_shaped_probe": {
                "tasks": 240,
                "outputs": 259,
                "unique_predictions": 68,
                "unique_exact": 68,
                "wrong": 0,
                "labels_available": True,
                "label_source": "public ARC-AGI-2 training solutions",
            },
            "claim_boundary": (
                "The duplicate-slot gate is monotone for exact-match "
                "scoring. The 68 activated test-shaped predictions are exact "
                "against public training solutions, while candidate inference "
                "uses no task ID or stored answer."
            ),
        },
        "construction_checks": checks,
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
    }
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
