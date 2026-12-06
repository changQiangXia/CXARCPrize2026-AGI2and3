"""Build one action-phase-mod-4 diagnostic against the retry guard control."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = (
    ROOT
    / "kaggle_kernels"
    / "arc3_phase_guard_arms"
    / "retry_guard_on"
)
CONTROL_NOTEBOOK = CONTROL_DIR / "retry_guard_on.ipynb"
CONTROL_METADATA = CONTROL_DIR / "kernel-metadata.json"
CONTROL_MANIFEST = CONTROL_DIR / "candidate_manifest.json"
RUNTIME_MODULE = ROOT / "src" / "arc3_runtime_postprocess.py"
DEFAULT_OUTPUT = ROOT / "kaggle_kernels" / "arc3_phase_mod4_diagnostic"
OUTPUT_NOTEBOOK_NAME = "arc3_phase_mod4_diagnostic.ipynb"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _find_single_cell(
    notebook: dict[str, Any],
    predicate: Any,
    description: str,
) -> int:
    matches = [
        index
        for index, cell in enumerate(notebook["cells"])
        if predicate(cell)
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one {description} cell, found {matches}"
        )
    return matches[0]


def diagnostic_title() -> str:
    return (
        "# ARC3 Phase Key Diagnostic: Action Step mod 4\n\n"
        "This private diagnostic is paired with "
        "`intoxicatinglips/arc3-phase-guard-retry-on`. It changes only the "
        "phase-failure key from the previous three action/effect transitions "
        "to the level-local action step modulo 4. Probe, RESET exposure, "
        "level-1 retry at 140 actions, the one-observation override, and all "
        "other guard settings remain fixed.\n\n"
        "| Setting | Control | Diagnostic |\n"
        "|---|---:|---:|\n"
        "| Phase failure guard | `1` | `1` |\n"
        "| Key mode | context-3 | action mod 4 |\n"
        "| Hints | `0` | `0` |\n"
        "| Immediate repeat latch | `0` | `0` |\n"
        "| First-action guard | `0` | `0` |\n\n"
        "The public model panel has 394 potential actions and one known "
        "`sk48` conflict; human replay has 25 potential actions and zero "
        "conflicts. Remote execution requires explicit approval. This "
        "notebook does not submit itself.\n"
    )


def phase_activation(control_source: str) -> str:
    lines = control_source.splitlines()
    history_index = next(
        (
            index
            for index, line in enumerate(lines)
            if 'os.environ["ARC3_PHASE_FAILURE_HISTORY"]' in line
        ),
        None,
    )
    if history_index is None:
        raise RuntimeError("control phase activation lacks history switch")
    additions = [
        'os.environ["ARC3_PHASE_FAILURE_KEY_MODE"] = "action_phase"',
        'os.environ["ARC3_PHASE_FAILURE_PHASE_PERIOD"] = "4"',
    ]
    lines[history_index + 1 : history_index + 1] = additions
    text = "\n".join(lines) + ("\n" if control_source.endswith("\n") else "")
    text = text.replace(
        "/kaggle/working/phase_guard_install_status.json",
        "/kaggle/working/phase_mod4_install_status.json",
    )
    return text


def build(
    output_dir: Path = DEFAULT_OUTPUT,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    if output_dir.exists() and any(output_dir.iterdir()) and not force:
        raise RuntimeError(f"diagnostic output already exists: {output_dir}")
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    metadata = json.loads(CONTROL_METADATA.read_text(encoding="utf-8"))
    control_manifest = json.loads(
        CONTROL_MANIFEST.read_text(encoding="utf-8")
    )
    title_index = _find_single_cell(
        notebook,
        lambda cell: cell.get("cell_type") == "markdown"
        and source(cell).startswith(
            "# ARC3 Phase Guard: Retry Plus Guard"
        ),
        "control title",
    )
    phase_index = _find_single_cell(
        notebook,
        lambda cell: "ARC3_PHASE_GUARD_STATUS" in source(cell)
        and "phase.install(" in source(cell),
        "phase activation",
    )
    runtime_cells = [
        cell
        for cell in notebook["cells"]
        if source(cell).startswith(
            "%%writefile /kaggle/arc3_runtime_postprocess.py\n"
        )
    ]
    if len(runtime_cells) != 1:
        raise RuntimeError("control must contain one runtime module cell")
    runtime_source = source(runtime_cells[0])[
        len("%%writefile /kaggle/arc3_runtime_postprocess.py\n") :
    ]
    if runtime_source != RUNTIME_MODULE.read_text(encoding="utf-8"):
        raise RuntimeError("control runtime module is stale")

    diagnostic = copy.deepcopy(notebook)
    diagnostic["cells"][title_index]["source"] = [
        diagnostic_title()
    ]
    diagnostic["cells"][phase_index]["source"] = phase_activation(
        source(notebook["cells"][phase_index])
    ).splitlines(keepends=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path = output_dir / OUTPUT_NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    manifest_path = output_dir / "candidate_manifest.json"
    notebook_path.write_text(
        json.dumps(diagnostic, ensure_ascii=False),
        encoding="utf-8",
    )
    metadata.update(
        {
            "id": "intoxicatinglips/arc3-phase-mod4-diagnostic",
            "title": "ARC3 Phase Key Diagnostic: Action Mod 4",
            "code_file": OUTPUT_NOTEBOOK_NAME,
        }
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    created_at = datetime.now(timezone.utc).isoformat()
    manifest = {
        "schema_version": 1,
        "created_at": created_at,
        "candidate": "arc3_phase_mod4_diagnostic",
        "control": "arc3_phase_guard_arms/retry_guard_on",
        "comparison": "context-3 phase key vs level-local action step mod 4",
        "switches": {
            "ARC3_PHASE_FAILURE_GUARD": "1",
            "ARC3_PHASE_FAILURE_HINTS": "0",
            "ARC3_PHASE_FAILURE_HISTORY": "3",
            "ARC3_PHASE_FAILURE_MAX_KEYS": "128",
            "ARC3_PHASE_FAILURE_KEY_MODE": "action_phase",
            "ARC3_PHASE_FAILURE_PHASE_PERIOD": "4",
            "ARC3_IMMEDIATE_REPEAT_LATCH": "0",
            "ARC3_FIRST_ACTION_GUARD": "0",
            "ARC3_HP_LEVEL1_RETRY": "1",
            "ARC3_HP_LEVEL1_RETRY_ACTIONS": "140",
        },
        "files": {
            "notebook_sha256": sha256(notebook_path),
            "metadata_sha256": sha256(metadata_path),
            "runtime_module_sha256": sha256(RUNTIME_MODULE),
            "control_notebook_sha256": sha256(CONTROL_NOTEBOOK),
            "control_metadata_sha256": sha256(CONTROL_METADATA),
        },
        "claim_boundary": (
            "Local diagnostic only. No complete-game result, score gain, "
            "push, remote dev, or submission is implied."
        ),
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (output_dir / "README.md").write_text(
        diagnostic_title(),
        encoding="utf-8",
    )
    result = {
        **manifest,
        "control_manifest": control_manifest,
        "notebook_path": str(notebook_path),
        "metadata_path": str(metadata_path),
        "manifest_path": str(manifest_path),
    }
    (output_dir / "diagnostic_manifest.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build(args.output, force=args.force),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
