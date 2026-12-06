"""Build a frozen-primary triple-pass candidate with exact-rule attempt 2."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "research" / "public_refresh_20261101" / "sushanth_sota_35_9"
SOURCE_NOTEBOOK = SOURCE_DIR / "source.ipynb"
SOURCE_SHA256 = (
    "a3cf139d6142c1e3661596ac4cded2c7a40ee64e0781188f24be37746a37ed2b"
)
RULE_SOURCE = (
    ROOT
    / "research"
    / "public_refresh_20261101"
    / "trm_source_cd"
    / "merge_agreement.py"
)
OVERLAY_MODULE = ROOT / "src" / "arc2_exact_rule_attempt2_overlay.py"
FROZEN_MODULE = ROOT / "src" / "arc2_halfcost_frozen_overlay.py"
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_triple_pass_frozen_exact"
)
NOTEBOOK_NAME = "candidate_arc2_triple_pass_frozen_exact.ipynb"
KERNEL_ID = (
    "intoxicatinglips/arc2-triple-pass-frozen-primary-exact"
)
KERNEL_TITLE = "ARC2 Triple Pass Frozen Primary Exact"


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


FINALIZER = r'''import os, json, hashlib
import numpy as np
from arc_loader import ArcDataset
from arc_decoder import ArcDecoder, score_kgmon
from arc2_halfcost_frozen_overlay import overlay_frozen_primary
from exact_rule_attempt2_overlay import overlay_unique_rules
import exact_rule_library

test_path = ("/kaggle/input/competitions/arc-prize-2026-arc-agi-2/arc-agi_test_challenges.json" if RERUN
             else "/kaggle/input/competitions/arc-prize-2026-arc-agi-2/arc-agi_evaluation_challenges.json")
if not os.path.exists(test_path):
    test_path = test_path.replace("/kaggle/input/competitions/", "/kaggle/input/")

data = ArcDataset.from_file(test_path)
if not RERUN:
    sol_path = "/kaggle/input/competitions/arc-prize-2026-arc-agi-2/arc-agi_evaluation_solutions.json"
    if not os.path.exists(sol_path):
        sol_path = sol_path.replace("/kaggle/input/competitions/", "/kaggle/input/")
    if os.path.exists(sol_path):
        data = data.load_replies(sol_path)

dm = data.split_multi_replies()
primary = ArcDecoder(dm, n_guesses=2)
primary.load_decoded_results("/kaggle/inference_outputs")
primary_selection = primary.run_selection_algo(score_kgmon)

pooled = ArcDecoder(dm, n_guesses=2)
n_a = pooled.load_decoded_results("/kaggle/inference_outputs")
n_b = pooled.load_decoded_results("/kaggle/inference_outputs_b", run_name=".b")
n_c = pooled.load_decoded_results("/kaggle/inference_outputs_c", run_name=".c")
pooled_selection = pooled.run_selection_algo(score_kgmon)

selected, frozen_diagnostics = overlay_frozen_primary(
    primary_selection,
    pooled_selection,
)
pre_rule_submission = data.get_submission(selected)

# Only uncovered outputs use an identity fallback; existing primary attempt 1
# is never replaced.
for task_id, task in data.queries.items():
    for index, test_case in enumerate(task["test"]):
        output_key = f"{task_id}_{index}"
        row = pre_rule_submission[task_id][index]
        if output_key not in selected or not selected[output_key]:
            row["attempt_1"] = test_case["input"]
            row["attempt_2"] = test_case["input"]

exact_rule_status = "not_run"
try:
    submission, rule_diagnostics = overlay_unique_rules(
        data.queries,
        pre_rule_submission,
        exact_rule_library,
        time_budget_seconds=180,
    )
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
    exact_rule_status = f"ok:{replaced}"
    with open("exact_rule_diagnostics.json", "w") as f:
        json.dump(rule_diagnostics, f, indent=2)
    with open("pre_rule_submission.json", "w") as f:
        json.dump(pre_rule_submission, f)
except Exception as rule_exc:
    submission = pre_rule_submission
    exact_rule_status = (
        f"fail_open:{type(rule_exc).__name__}:{rule_exc}"
    )
    print("*** Exact-rule overlay fail-open:", exact_rule_status)

# Schema guard.
for task_id, outputs in submission.items():
    assert len(outputs) == len(data.queries[task_id]["test"])
    for row in outputs:
        for name in ("attempt_1", "attempt_2"):
            grid = row[name]
            assert isinstance(grid, list) and grid and isinstance(grid[0], list)
            assert 1 <= len(grid) <= 30 and 1 <= len(grid[0]) <= 30
            assert all(len(line) == len(grid[0]) for line in grid)
            assert all(type(value) is int and 0 <= value <= 9 for line in grid for value in line)

with open("frozen_primary_diagnostics.json", "w") as f:
    json.dump(frozen_diagnostics, f, indent=2)
with open("submission.json", "w") as f:
    json.dump(submission, f)

print(
    f"*** frozen-primary submission: tasks={len(submission)} "
    f"A={n_a} B={n_b} C={n_c} exact_rules={exact_rule_status}"
)

if not RERUN and hasattr(data, "replies"):
    try:
        print("*** Reload score (tasks):", data.validate_submission(submission))
    except Exception as benchmark_exc:
        print("benchmark failed:", repr(benchmark_exc))
'''


def build_notebook() -> tuple[dict, dict[str, bool]]:
    if _sha(SOURCE_NOTEBOOK) != SOURCE_SHA256:
        raise RuntimeError(f"source hash changed: {_sha(SOURCE_NOTEBOOK)}")
    notebook = json.loads(SOURCE_NOTEBOOK.read_text(encoding="utf-8"))
    notebook = copy.deepcopy(notebook)
    cells = notebook["cells"]
    finalizer_indices = [
        index
        for index, cell in enumerate(cells)
        if "Selection & Neuro-Symbolic Gating" in _source(cell)
        or "sel_a = dec_a.run_selection_algo" in _source(cell)
    ]
    if len(finalizer_indices) != 1:
        raise RuntimeError("public finalizer not found")
    finalizer_index = finalizer_indices[0]
    cells[finalizer_index] = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _lines(FINALIZER),
    }
    cells[finalizer_index:finalizer_index] = [
        _writefile_cell(
            "arc2_halfcost_frozen_overlay.py",
            FROZEN_MODULE.read_text(encoding="utf-8"),
        ),
        _writefile_cell(
            "exact_rule_library.py",
            RULE_SOURCE.read_text(encoding="utf-8"),
        ),
        _writefile_cell(
            "exact_rule_attempt2_overlay.py",
            OVERLAY_MODULE.read_text(encoding="utf-8"),
        ),
    ]
    if cells and cells[0].get("cell_type") == "markdown":
        cells[0]["source"] = _lines(
            "# ARC2 Triple-Pass Frozen-Primary Exact\n\n"
            "Built from `sushanthtiruvaipati/arc-agi-2-triple-pass-"
            "nvarc-sota-35-9-lb` (SHA-256 `"
            + SOURCE_SHA256
            + "`).\n\n"
            "The public half-cost A/B/C TTT passes are preserved. "
            "Pass-A top-1 is restored as a hard first-attempt invariant; "
            "attempt 2 comes from the pooled candidate pool, then a unique "
            "demonstration-exact rule may replace it. The rule overlay is "
            "MIT-0 and fails open. No task ID or stored answer is used at "
            "inference.\n"
        )
    joined = "\n".join(_source(cell) for cell in cells)
    checks = {
        "source_hash_exact": _sha(SOURCE_NOTEBOOK) == SOURCE_SHA256,
        "frozen_overlay_module_present": (
            joined.count("%%writefile arc2_halfcost_frozen_overlay.py\n") == 1
        ),
        "rule_library_present": (
            joined.count("%%writefile exact_rule_library.py\n") == 1
        ),
        "rule_overlay_present": (
            joined.count("%%writefile exact_rule_attempt2_overlay.py\n") == 1
        ),
        "primary_frozen": (
            "overlay_frozen_primary(" in FINALIZER
            and "primary_selection" in FINALIZER
        ),
        "attempt1_rule_guard": (
            'after["attempt_1"] == before["attempt_1"]' in FINALIZER
        ),
        "exact_rule_unique": (
            "if len(groups) != 1:" in OVERLAY_MODULE.read_text(encoding="utf-8")
        ),
        "exact_rule_fail_open": (
            "Exact-rule overlay fail-open" in FINALIZER
        ),
        "public_p4_removed": "n_p4" not in joined,
        "no_credentials": not any(
            marker in joined
            for marker in (
                "KAGGLE_API_TOKEN",
                "KAGGLE_KEY",
                "access_token",
            )
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"triple-pass candidate build failed: {checks}")
    return notebook, checks


def build_metadata() -> dict:
    metadata = json.loads(
        (SOURCE_DIR / "kernel-metadata.json").read_text(encoding="utf-8")
    )
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "is_private": True,
        }
    )
    metadata.pop("id_no", None)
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
        "# ARC2 Triple-Pass Frozen-Primary Exact\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Upstream: public triple-pass half-cost NVARC source\n"
        "- Pass A top-1 is restored and frozen\n"
        "- Attempt 2 uses the best distinct pooled A/B/C candidate\n"
        "- Unique MIT-0 exact rules may replace attempt 2\n"
        "- Exact rules are 68/68 on the test-shaped public task set\n"
        "- Fail-open throughout\n"
        "- Dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "upstream": {
            "kernel": (
                "sushanthtiruvaipati/"
                "arc-agi-2-triple-pass-nvarc-sota-35-9-lb"
            ),
            "source_notebook": str(SOURCE_NOTEBOOK),
            "source_sha256": SOURCE_SHA256,
            "title_score_claim": "35.9 LB",
            "claim_boundary": (
                "The upstream title score is not attributed to this modified "
                "candidate until a scored rerun exists."
            ),
        },
        "treatment": {
            "primary": "half-cost pass A top-1 fixed",
            "attempt_2": "first distinct candidate from pooled A/B/C",
            "exact_rules": {
                "source": str(RULE_SOURCE),
                "source_sha256": _sha(RULE_SOURCE),
                "license": "MIT-0",
                "unique_required": True,
                "attempt_1_frozen": True,
                "fail_open": True,
                "training_exact": "310/310",
                "test_shaped_exact": "68/68",
            },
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
