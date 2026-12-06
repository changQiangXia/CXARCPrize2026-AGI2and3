"""Build the ARC2 NVARC candidate plus the conservative Astra D4 expert."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive"
CONTROL_NOTEBOOK = CONTROL_DIR / "candidate_nvarc_adaptive.ipynb"
CONTROL_SHA256 = "d009f9f4b23677521e784c92264f177b35e490d2fc3313975f61190291dbef57"
EXPERT_NOTEBOOK = (
    ROOT
    / "research"
    / "kernels"
    / "evgendvorkin-boyko-nvarc"
    / "arc-2-2026-4-4-local-boyko-nvarc.ipynb"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "candidate_arc2_astra_expert"
NOTEBOOK_NAME = "candidate_arc2_astra_expert.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-nvarc-astra-expert-candidate"
KERNEL_TITLE = "ARC2 NVARC Astra Expert Candidate"
EXPERT_MODULES = ("arc2_d4_tools.py", "candidate_solver.py", "astra_bridge.py")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _expert_sources() -> dict[str, str]:
    notebook = json.loads(EXPERT_NOTEBOOK.read_text(encoding="utf-8"))
    result = {}
    for cell in notebook["cells"]:
        text = _source(cell)
        if not text.startswith("%%writefile "):
            continue
        header, _, body = text.partition("\n")
        name = header.split(maxsplit=1)[1].strip()
        if name in EXPERT_MODULES:
            result[name] = body
    missing = sorted(set(EXPERT_MODULES) - set(result))
    if missing:
        raise RuntimeError(f"missing expert modules: {missing}")
    return result


def _expert_finalizer(original: str) -> str:
    anchor = "    data.assert_submission_complete(submission)\n"
    if original.count(anchor) != 1:
        raise RuntimeError("cannot locate complete-submission anchor")
    extension = r'''

    # Optional CPU-only postprocessor. It preserves attempt_1 and only replaces
    # attempt_2 after demonstration and confidence gates pass.
    import copy
    baseline_submission = copy.deepcopy(submission)
    expert_submission = baseline_submission
    expert_diagnostics = {}
    expert_status = "not_run"
    try:
        from astra_bridge import run_expert
        expert_tasks = (
            set(data.keys)
            if RERUN
            else set(filter(None, os.environ.get("ARC_COMMIT_TASKS", "").split(",")))
        )
        expert_queries = {key: data.queries[key] for key in expert_tasks}
        expert_submission, expert_diagnostics = run_expert(
            expert_queries,
            baseline_submission,
            promote=True,
            time_budget_seconds=300,
        )
        promoted = sorted(
            key
            for key, info in expert_diagnostics.items()
            if info.get("status") == "promoted_to_attempt_2"
        )
        expert_status = f"ok:{len(promoted)}"
        with open("astra_expert_diagnostics.json", "w") as f:
            json.dump(expert_diagnostics, f, indent=2)
    except Exception as expert_exc:
        expert_submission = baseline_submission
        expert_status = f"fail_open:{type(expert_exc).__name__}:{expert_exc}"
        print("*** Astra expert fail-open:", expert_status)

    assert set(expert_submission) == set(baseline_submission)
    for task_id in baseline_submission:
        assert len(expert_submission[task_id]) == len(baseline_submission[task_id])
        for after, before in zip(expert_submission[task_id], baseline_submission[task_id]):
            assert after["attempt_1"] == before["attempt_1"]
            for name in ("attempt_1", "attempt_2"):
                grid = after[name]
                assert isinstance(grid, list) and grid and isinstance(grid[0], list)
                assert 1 <= len(grid) <= 30 and 1 <= len(grid[0]) <= 30
                assert all(
                    len(row) == len(grid[0])
                    and all(isinstance(v, int) and 0 <= v <= 9 for v in row)
                    for row in grid
                )
    submission = expert_submission
    with open("qwen_baseline_submission.json", "w") as f:
        json.dump(baseline_submission, f)
'''
    original = original.replace(anchor, anchor + extension, 1)
    manifest_anchor = '            "inference_dir": inference_dir,\n'
    if original.count(manifest_anchor) != 1:
        raise RuntimeError("cannot locate manifest anchor")
    original = original.replace(
        manifest_anchor,
        manifest_anchor
        + '            "astra_status": expert_status,\n'
        + '            "astra_promoted": sorted(\n'
        + '                key for key, info in expert_diagnostics.items()\n'
        + '                if info.get("status") == "promoted_to_attempt_2"\n'
        + '            ),\n',
        1,
    )
    return original


def build_notebook() -> dict[str, Any]:
    if _sha(CONTROL_NOTEBOOK) != CONTROL_SHA256:
        raise RuntimeError(f"control hash changed: {_sha(CONTROL_NOTEBOOK)}")
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    control_cells = copy.deepcopy(notebook["cells"])
    sources = _expert_sources()
    insertion = []
    for name in EXPERT_MODULES:
        insertion.append(
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": _lines(f"%%writefile {name}\n" + sources[name]),
            }
        )
    cells = control_cells[:9] + insertion + control_cells[9:]
    final_index = 9 + len(insertion)
    cells[final_index]["source"] = _lines(
        _expert_finalizer(_source(control_cells[9]))
    )
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(
        (CONTROL_DIR / "kernel-metadata.json").read_text(encoding="utf-8")
    )
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "is_private": True,
        }
    )
    return metadata


def build(output_dir: Path = OUTPUT_DIR, *, force: bool = False) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    paths = {
        "notebook": output_dir / NOTEBOOK_NAME,
        "metadata": output_dir / "kernel-metadata.json",
        "readme": output_dir / "README.md",
        "manifest": output_dir / "candidate_manifest.json",
    }
    if not force and any(path.exists() for path in paths.values()):
        raise RuntimeError(f"output exists: {output_dir}")
    notebook = build_notebook()
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    paths["notebook"].write_text(json.dumps(notebook), encoding="utf-8")
    paths["metadata"].write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    paths["readme"].write_text(
        "# ARC2 NVARC Astra Expert Candidate\n\n"
        "- Kernel: `" + KERNEL_ID + "`\n"
        "- Control: `candidate_nvarc_adaptive`\n"
        "- Added treatment: ID-independent D4 context-completion expert\n"
        "- attempt_1 is never modified\n"
        "- attempt_2 changes require LOO demonstration and context gates\n"
        "- CPU-only, 300-second cap, fail-open\n"
        "- Local paired gain: +0.833 points, zero losses\n"
        "- Dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "control_notebook_sha256": CONTROL_SHA256,
        "kernel_id": KERNEL_ID,
        "expert_notebook": str(EXPERT_NOTEBOOK.resolve()),
        "expert_modules": list(EXPERT_MODULES),
        "local_audit": "research/ARC2_ASTRA_LOCAL_AUDIT.json",
        "local_delta_points": 0.8333333333333321,
        "local_lost_outputs": [],
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_after_dev_authorized": False,
        },
        "files": {
            name: {
                "path": str(path),
                "sha256": _sha(path),
                "bytes": path.stat().st_size,
            }
            for name, path in paths.items()
            if name != "manifest" and path.exists()
        },
    }
    paths["manifest"].write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build(args.output_dir, force=args.force), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
