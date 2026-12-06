"""Sync the tested gated selector into the Kaggle candidate notebook."""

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
LOCAL_WORK = NOTEBOOK.parent / "local_work"


def cell_source(cell: dict) -> str:
    source = cell.get("source", "")
    return "".join(source) if isinstance(source, list) else source


def main() -> None:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))

    for filename in ("arc_decoder.py", "arc_sched.py"):
        source = (LOCAL_WORK / filename).read_text(encoding="utf-8")
        cells = [
            cell
            for cell in notebook["cells"]
            if cell["cell_type"] == "code"
            and cell_source(cell).startswith(f"%%writefile {filename}\n")
        ]
        if len(cells) != 1:
            raise RuntimeError(
                f"expected one {filename} cell, found {len(cells)}"
            )
        cells[0]["source"] = f"%%writefile {filename}\n" + source

    selection_cells = [
        cell
        for cell in notebook["cells"]
        if cell["cell_type"] == "code"
        and (
            "decoder.run_selection_algo()" in cell_source(cell)
            or "decoder.run_gated_selection_algo()" in cell_source(cell)
            or "decoder.run_rank_fusion_selection_algo()" in cell_source(cell)
        )
    ]
    if len(selection_cells) != 1:
        raise RuntimeError(
            "expected one run_selection_algo call, "
            f"found {len(selection_cells)}"
        )
    selection = cell_source(selection_cells[0])
    if "decoder.run_selection_algo()" in selection:
        if selection.count("decoder.run_selection_algo()") != 1:
            raise RuntimeError("selection call did not occur exactly once")
        selection_cells[0]["source"] = selection.replace(
            "decoder.run_selection_algo()",
            "decoder.run_rank_fusion_selection_algo()",
        )
    elif "decoder.run_gated_selection_algo()" in selection:
        if selection.count("decoder.run_gated_selection_algo()") != 1:
            raise RuntimeError("gated selection call did not occur exactly once")
        selection_cells[0]["source"] = selection.replace(
            "decoder.run_gated_selection_algo()",
            "decoder.run_rank_fusion_selection_algo()",
        )
    elif selection.count("decoder.run_rank_fusion_selection_algo()") != 1:
        raise RuntimeError("rank-fusion selection call did not occur exactly once")
    if "submission = data.get_submission()" in selection:
        selection = selection.replace(
            "    submission = data.get_submission()",
            "    raise",
        )
        selection_cells[0]["source"] = selection
    if "submission = data.get_submission()" in selection_cells[0]["source"]:
        raise RuntimeError("selection fallback still writes placeholder outputs")

    old_description = (
        "candidates are pooled with the first run under `score_kgmon`."
    )
    union_description = (
        "on low-confidence outputs, candidates from the first and second runs "
        "are de-duplicated and ranked by their best run-local `score_kgmon`; "
        "confident primary answers are preserved."
    )
    best_pass_description = (
        "on low-confidence outputs, selection switches to an independent pass "
        "only when that pass has a stronger top-1; each pass keeps its "
        "calibrated top-2 instead of mixing incomparable scores."
    )
    rank_fusion_description = (
        "on the least-confident 40% of outputs, selection fuses candidate ranks "
        "from both TTT passes: one vote for each pass where the grid is top-1, "
        "then reciprocal within-pass rank as a tie-break; raw scores from "
        "different passes are never compared, and confident outputs keep the "
        "primary pass's calibrated top-2."
    )
    markdown_cells = [
        cell
        for cell in notebook["cells"]
        if cell["cell_type"] == "markdown"
        and (
            old_description in cell_source(cell)
            or union_description in cell_source(cell)
            or best_pass_description in cell_source(cell)
            or rank_fusion_description in cell_source(cell)
        )
    ]
    if len(markdown_cells) != 1:
        raise RuntimeError(
            "expected one markdown description of second-pass selection, "
            f"found {len(markdown_cells)}"
        )
    description = cell_source(markdown_cells[0])
    description = description.replace(old_description, rank_fusion_description)
    description = description.replace(
        union_description, rank_fusion_description
    )
    description = description.replace(
        best_pass_description, rank_fusion_description
    )
    markdown_cells[0]["source"] = description

    NOTEBOOK.write_text(
        json.dumps(notebook, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )
    print(f"updated {NOTEBOOK}")


if __name__ == "__main__":
    main()
