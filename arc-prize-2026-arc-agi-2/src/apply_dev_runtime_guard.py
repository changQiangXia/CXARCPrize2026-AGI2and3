"""Make the ARC2 commit run actually exercise the adaptive inference path."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "candidate_nvarc_adaptive.ipynb"
)
LOCAL_SOLVER = NOTEBOOK.parent / "local_work" / "arc_solver.py"

INFERENCE_DIR = "/kaggle/working/inference_outputs"
COMMIT_TASKS = "0934a4d8,36a08778,981571dc,aa4ec2a5"

OLD_DEADLINE = (
    "global_end_time = T0 + "
    "(12 * 3600 - 900 if RERUN else 32 * 60)"
)
NEW_DEADLINE = (
    "global_end_time = T0 + "
    "(12 * 3600 - 900 if RERUN else 4 * 3600)"
)

OLD_STARTER_CELL = (
    "import subprocess, sys\n"
    "env = dict(\n"
)
NEW_STARTER_CELL = (
    "import os, subprocess, sys\n"
    f'os.environ["ARC_OUT_DIR"] = "{INFERENCE_DIR}"\n'
    f'os.environ["ARC_COMMIT_TASKS"] = "{COMMIT_TASKS}"\n'
    "env = dict(\n"
)

OLD_LOADER = """try:
    decoder = ArcDecoder(data.split_multi_replies(), n_guesses=2)
    if os.path.isdir("/kaggle/inference_outputs"):
        decoder.load_decoded_results("/kaggle/inference_outputs")
    results = decoder.run_rank_fusion_selection_algo()
"""
NEW_LOADER = """inference_dir = os.environ["ARC_OUT_DIR"]
if not os.path.isdir(inference_dir):
    raise RuntimeError(f"inference output directory missing: {inference_dir}")

try:
    decoder = ArcDecoder(data.split_multi_replies(), n_guesses=2)
    decoder.load_decoded_results(inference_dir)
    results = decoder.run_rank_fusion_selection_algo()
"""

OLD_COVERAGE = """    data.assert_submission_complete(submission)
except Exception as e:
"""
NEW_COVERAGE = """    data.assert_submission_complete(submission)
    if not RERUN:
        commit_tasks = set(os.environ["ARC_COMMIT_TASKS"].split(","))
        selected_tasks = {key.rsplit("_", 1)[0] for key in results}
        if not selected_tasks:
            raise RuntimeError("dev validation produced no adaptive candidates")
        unexpected = sorted(selected_tasks - commit_tasks)
        if unexpected:
            raise RuntimeError(
                f"dev validation produced candidates outside committed tasks: "
                f"{unexpected}"
            )
except Exception as e:
"""

OLD_MANIFEST = """            "task_count": len(submission),
            "selected_output_count": len(results),
            "fallback_outputs": fallback_keys,
"""
NEW_MANIFEST = """            "task_count": len(submission),
            "selected_output_count": len(results),
            "selected_outputs": sorted(results),
            "fallback_outputs": fallback_keys,
            "rerun": RERUN,
            "inference_dir": inference_dir,
            "commit_tasks": sorted(
                set(os.environ.get("ARC_COMMIT_TASKS", "").split(","))
            ) if not RERUN else [],
"""

OLD_SOLVER_PATH = (
    '    out_dir          = _env('
    '"ARC_OUT_DIR", "/kaggle/inference_outputs", str),'
)
NEW_SOLVER_PATH = (
    '    out_dir          = _env('
    f'"ARC_OUT_DIR", "{INFERENCE_DIR}", str),'
)


def cell_source(cell: dict) -> str:
    source = cell.get("source", "")
    return "".join(source) if isinstance(source, list) else source


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one match, found {count}")
    return source.replace(old, new, 1)


def main() -> None:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    cells = notebook["cells"]
    changed = False

    deadline_cells = [
        cell for cell in cells if OLD_DEADLINE in cell_source(cell)
    ]
    if deadline_cells:
        if len(deadline_cells) != 1:
            raise RuntimeError("expected exactly one dev deadline cell")
        source = replace_once(
            cell_source(deadline_cells[0]),
            OLD_DEADLINE,
            NEW_DEADLINE,
            "dev deadline",
        )
        deadline_cells[0]["source"] = source
        changed = True
    elif sum(NEW_DEADLINE in cell_source(cell) for cell in cells) != 1:
        raise RuntimeError("recognized dev deadline was not found")

    starter_cells = [
        cell
        for cell in cells
        if 'ARC_COMMIT_TASKS="0934a4d8,36a08778,981571dc,aa4ec2a5"'
        in cell_source(cell)
    ]
    if len(starter_cells) != 1:
        raise RuntimeError("expected exactly one ARC2 commit-task cell")
    source = cell_source(starter_cells[0])
    if f'os.environ["ARC_OUT_DIR"] = "{INFERENCE_DIR}"' not in source:
        source = replace_once(
            source,
            OLD_STARTER_CELL,
            NEW_STARTER_CELL,
            "starter environment",
        )
        starter_cells[0]["source"] = source
        changed = True
    if f'os.environ["ARC_COMMIT_TASKS"] = "{COMMIT_TASKS}"' not in source:
        anchor = f'os.environ["ARC_OUT_DIR"] = "{INFERENCE_DIR}"'
        source = replace_once(
            source,
            anchor,
            anchor + f'\nos.environ["ARC_COMMIT_TASKS"] = "{COMMIT_TASKS}"',
            "parent commit-task environment",
        )
        starter_cells[0]["source"] = source
        changed = True

    loader_cells = [
        cell for cell in cells if OLD_LOADER in cell_source(cell)
    ]
    if loader_cells:
        if len(loader_cells) != 1:
            raise RuntimeError("expected exactly one selection loader cell")
        source = replace_once(
            cell_source(loader_cells[0]),
            OLD_LOADER,
            NEW_LOADER,
            "selection loader",
        )
        loader_cells[0]["source"] = source
        changed = True

    loader_cells = [
        cell for cell in cells if "inference_dir = os.environ" in cell_source(cell)
    ]
    if len(loader_cells) != 1:
        raise RuntimeError("expected exactly one patched selection loader cell")
    source = cell_source(loader_cells[0])
    if "dev validation produced no adaptive candidates" not in source:
        source = replace_once(
            source,
            OLD_COVERAGE,
            NEW_COVERAGE,
            "dev coverage guard",
        )
        changed = True
    if '"selected_outputs": sorted(results)' not in source:
        source = replace_once(
            source,
            OLD_MANIFEST,
            NEW_MANIFEST,
            "selection manifest",
        )
        changed = True
    loader_cells[0]["source"] = source

    solver_cells = [
        cell
        for cell in cells
        if OLD_SOLVER_PATH in cell_source(cell)
        or NEW_SOLVER_PATH in cell_source(cell)
    ]
    if len(solver_cells) != 1:
        raise RuntimeError("expected exactly one embedded solver config cell")
    source = cell_source(solver_cells[0])
    if OLD_SOLVER_PATH in source:
        source = replace_once(
            source,
            OLD_SOLVER_PATH,
            NEW_SOLVER_PATH,
            "embedded solver output directory",
        )
        solver_cells[0]["source"] = source
        changed = True

    if changed:
        NOTEBOOK.write_text(
            json.dumps(notebook, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8",
        )
        print("updated", NOTEBOOK)
    else:
        print("already current", NOTEBOOK)

    solver_source = LOCAL_SOLVER.read_text(encoding="utf-8")
    if OLD_SOLVER_PATH in solver_source:
        LOCAL_SOLVER.write_text(
            solver_source.replace(OLD_SOLVER_PATH, NEW_SOLVER_PATH, 1),
            encoding="utf-8",
        )
        print("updated", LOCAL_SOLVER)


if __name__ == "__main__":
    main()
