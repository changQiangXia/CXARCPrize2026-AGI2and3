"""Add the audited stagnation batch limiter to the private ARC-AGI-3 candidate."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_dprime"
    / "candidate_duck_dprime.ipynb"
)
PATCH = ROOT / "research" / "stagnation_batch_guard.patch"

GUARDS_HEADER = "    ########## guards ##########\n"
WORLD_MODEL_HEADER = "\n    ########## world model ##########"
GUARDS_BLOCK = """\
    'ARC3_GUARDS_FROM_LEVEL': 2,
    'ARC3_BATCH_NOOP_BLOCK': '1',
    'ARC3_STALE_STATE_BLOCK': '1',
    'ARC3_STAGNATION_BATCH_LIMIT': '0',
    'ARC3_STAGNATION_REGROUND': '0',
    'ARC3_STAGNATION_PRIORITY_DECAY': '0',
    'ARC3_STAGNATION_SOFT_ACTIONS': '120',
    'ARC3_STAGNATION_HARD_ACTIONS': '180',
    'ARC3_STAGNATION_SOFT_TOKENS': '80000',
    'ARC3_STAGNATION_HARD_TOKENS': '160000',
    'ARC3_STAGNATION_MIN_LEVEL': '2',
    'ARC3_STAGNATION_COOLDOWN_ACTIONS': '60',
    'ARC3_STAGNATION_COOLDOWN_TOKENS': '40000',
    'ARC3_STAGNATION_MAX_REPORTS': '2',
"""


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


def normalize_setup(source_text: str) -> str:
    """Keep one canonical guard block."""
    start = source_text.index(GUARDS_HEADER) + len(GUARDS_HEADER)
    end = source_text.index(WORLD_MODEL_HEADER, start)
    return source_text[:start] + GUARDS_BLOCK + source_text[end:]


def normalize_dev_concurrency(source_text: str) -> str:
    """Let every dev game reach the internal gate instead of the outer semaphore."""
    source_text, count = re.subn(
        r"(?m)^DEV_CONCURRENCY = [0-9]+$",
        "DEV_CONCURRENCY = len(DEV_GAMES)",
        source_text,
    )
    if count != 1:
        raise RuntimeError("expected exactly one DEV_CONCURRENCY assignment")
    return source_text


def main() -> None:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    patch_text = PATCH.read_text(encoding="utf-8")
    patch_cell_source = (
        "%%writefile /kaggle/stagnation_batch_guard.patch\n" + patch_text
    )

    marker = "%%writefile /kaggle/harness-changes.patch\n"
    base_cells = [
        index
        for index, cell in enumerate(notebook["cells"])
        if cell["cell_type"] == "code"
        and source(cell).startswith(marker)
    ]
    if len(base_cells) != 1:
        raise RuntimeError(f"expected one harness patch cell, found {len(base_cells)}")

    inserted = [
        index
        for index, cell in enumerate(notebook["cells"])
        if cell["cell_type"] == "code"
        and source(cell).startswith(
            "%%writefile /kaggle/stagnation_batch_guard.patch\n"
        )
    ]
    if inserted:
        if len(inserted) != 1:
            raise RuntimeError(
                f"expected at most one stagnation patch cell, found {len(inserted)}"
            )
        notebook["cells"][inserted[0]]["source"] = patch_cell_source
    else:
        notebook["cells"].insert(
            base_cells[0] + 1,
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": patch_cell_source,
            },
        )

    setup_cells = [
        cell
        for cell in notebook["cells"]
        if cell["cell_type"] == "code"
        and '"/kaggle/harness-changes.patch"' in source(cell)
        and "subprocess.run" in source(cell)
    ]
    if len(setup_cells) != 1:
        raise RuntimeError(f"expected one setup cell, found {len(setup_cells)}")
    setup = source(setup_cells[0])
    apply_line = (
        'subprocess.run(["git", "apply", "--include=ARC3-Inference/*", '
        '"-v", "/kaggle/harness-changes.patch"], '
        'cwd=f"{BUNDLE_DIR}/src", check=True)'
    )
    stagnation_apply = (
        'subprocess.run(["git", "apply", "-v", '
        '"/kaggle/stagnation_batch_guard.patch"], '
        'cwd=f"{BUNDLE_DIR}/src", check=True)'
    )
    if stagnation_apply not in setup:
        if setup.count(apply_line) != 1:
            raise RuntimeError("base patch command did not occur exactly once")
        setup = setup.replace(
            apply_line,
            apply_line
            + "\n"
            + stagnation_apply
            + "\nprint('stagnation batch guard patch applied successfully')",
        )

    setup = normalize_setup(setup)
    setup_cells[0]["source"] = setup

    config_cells = [
        cell
        for cell in notebook["cells"]
        if cell["cell_type"] == "code"
        and "DEV_CONCURRENCY =" in source(cell)
    ]
    if len(config_cells) != 1:
        raise RuntimeError(
            f"expected one dev configuration cell, found {len(config_cells)}"
        )
    config_cells[0]["source"] = normalize_dev_concurrency(
        source(config_cells[0])
    )

    markdown_cells = [
        cell
        for cell in notebook["cells"]
        if cell["cell_type"] == "markdown"
        and (
            "Stagnation batch limiter." in source(cell)
            or "Stagnation re-grounding." in source(cell)
        )
    ]
    addition = (
        "**Stagnation re-grounding.** From level 2 onward, after 120/180 "
        "actions or 80k/160k generated tokens without a level increase, refuse "
        "one action to force an explicit re-grounding turn. A second report is "
        "allowed after a 60-action or 40k-token cooldown. Batch shortening "
        "remains available but is disabled."
    )
    if len(markdown_cells) > 1:
        raise RuntimeError(
            f"expected at most one stagnation summary, found {len(markdown_cells)}"
        )
    if not markdown_cells:
        patch_index = next(
            index
            for index, cell in enumerate(notebook["cells"])
            if cell["cell_type"] == "code"
            and source(cell).startswith(
                "%%writefile /kaggle/stagnation_batch_guard.patch\n"
            )
        )
        notebook["cells"].insert(
            patch_index,
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": (
                    "## Candidate post-processing change\n\n" + addition + "\n"
                ),
            },
        )
    else:
        markdown_cells[0]["source"] = (
            "## Candidate post-processing change\n\n" + addition + "\n"
        )

    NOTEBOOK.write_text(
        json.dumps(notebook, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )
    print(f"updated {NOTEBOOK}")


if __name__ == "__main__":
    main()
