"""Build Koushik/Astra/structural V23 plus aggressive exact-rule attempt 2."""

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

from src.build_arc2_free_option_exact_rules_candidate import (  # noqa: E402
    RULE_SOURCE,
    _lines,
    _source,
    _writefile_cell,
)
from src.build_arc2_koushik_v1_astra_structural_candidate import (  # noqa: E402
    build_metadata as build_parent_metadata,
    build_notebook as build_parent_notebook,
)


OVERLAY_SOURCE = (
    ROOT / "src" / "arc2_exact_rule_attempt2_overlay.py"
)
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_astra_aggressive_exact_rules"
)
NOTEBOOK_NAME = (
    "candidate_arc2_koushik_astra_aggressive_exact_rules.ipynb"
)
KERNEL_ID = (
    "intoxicatinglips/arc2-koushik-astra-aggressive-exact-rules"
)
KERNEL_TITLE = "ARC2 Koushik Astra Aggressive Exact Rules"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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
        for after, before in zip(submission[task_id], pre_rule_submission[task_id]):
            assert after["attempt_1"] == before["attempt_1"]
            for name in ("attempt_1", "attempt_2"):
                if not exact_rule_library.valid_grid(after[name]):
                    raise ValueError(f"invalid grid after exact rules: {task_id}/{name}")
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
    print("*** Aggressive exact-rule overlay fail-open:", rule_status)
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
    rule_text = RULE_SOURCE.read_text(encoding="utf-8")
    overlay_text = OVERLAY_SOURCE.read_text(encoding="utf-8")
    cells[finalizer_index:finalizer_index] = [
        _writefile_cell("exact_rule_library.py", rule_text),
        _writefile_cell(
            "exact_rule_attempt2_overlay.py",
            overlay_text,
        ),
    ]
    joined = "\n".join(_source(cell) for cell in cells)
    checks = {
        **parent_checks,
        "exact_rule_library_present": (
            joined.count("%%writefile exact_rule_library.py\n") == 1
        ),
        "aggressive_overlay_present": (
            joined.count("%%writefile exact_rule_attempt2_overlay.py\n") == 1
        ),
        "unique_rule_output_required": (
            "if len(groups) != 1:" in overlay_text
        ),
        "attempt1_frozen_after_rules": (
            'after["attempt_1"] == before["attempt_1"]' in joined
        ),
        "attempt2_only": (
            'updated[task_id][index]["attempt_2"] = deepcopy(grid)'
            in overlay_text
        ),
        "rule_overlay_fail_open": (
            "Aggressive exact-rule overlay fail-open" in joined
            and "submission = pre_rule_submission" in joined
        ),
        "rule_source_mit0": (
            "SPDX-License-Identifier: MIT-0" in rule_text
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"aggressive rule build failed: {checks}")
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
        "# ARC2 Koushik Astra Aggressive Exact Rules\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Base: Koushik v1 + Astra + structural V23\n"
        "- Adds a unique demonstration-exact rule to `attempt_2`\n"
        "- `attempt_1` is frozen\n"
        "- Multiple distinct rules abstain\n"
        "- Any rule failure fails open\n"
        "- Public test-shaped audit: 68/68 unique rule outputs exact\n"
        "- Dev/scoring authorization: NOT GRANTED\n",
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
        "aggressive_exact_rules": {
            "rule_source": str(RULE_SOURCE),
            "rule_source_sha256": _sha(RULE_SOURCE),
            "rule_source_license": "MIT-0",
            "overlay_module": str(OVERLAY_SOURCE),
            "overlay_module_sha256": _sha(OVERLAY_SOURCE),
            "attempt_1_frozen": True,
            "attempt_2_only": True,
            "unique_rule_output_required": True,
            "fail_open": True,
            "training_audit": {
                "tasks": 1000,
                "outputs": 1076,
                "unique_predictions": 310,
                "unique_exact": 310,
                "wrong": 0,
            },
            "test_shaped_audit": {
                "tasks": 240,
                "outputs": 259,
                "unique_predictions": 68,
                "unique_exact": 68,
                "wrong": 0,
            },
            "claim_boundary": (
                "The 68 test-shaped rule outputs are exact against public "
                "training solutions. Candidate inference does not use task "
                "IDs or stored answers."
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
