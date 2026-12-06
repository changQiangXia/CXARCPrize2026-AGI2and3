"""Build a scored-memory candidate with only level-1 fork and retry enabled."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from src.build_arc3_fork_retry_stack_candidate import (
    build_metadata as build_stack_metadata,
    build_notebook as build_stack_notebook,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "candidate_duck_memory_fork_retry_minimal"
)
NOTEBOOK_NAME = "candidate_duck_memory_fork_retry_minimal.ipynb"
PROBE_MODULE = ROOT / "src" / "arc3_level1_retry_probe.py"
EVIDENCE_MODULE = ROOT / "src" / "arc3_state_evidence.py"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"expected exactly one marker: {before!r}")
    return text.replace(before, after, 1)


def build_notebook() -> dict:
    notebook = build_stack_notebook()
    cells = copy.deepcopy(notebook["cells"])
    titles = [
        cell
        for cell in cells
        if source(cell).startswith(
            "# ARC3 Franzen Memory + Early Fork + Level-1 Retry Stack"
        )
    ]
    if len(titles) != 1:
        raise RuntimeError("stack title must occur exactly once")
    titles[0]["source"] = lines(
        "# ARC3 Franzen Minimal Level-1 Fork + Retry\n\n"
        "This candidate is derived from the scored memory-v3 path and enables "
        "only two behavioral checkpoints:\n\n"
        "- one level-1 fork after exactly eight actions;\n"
        "- one level-1 RESET retry after exactly 140 actions.\n\n"
        "All other H14 triggers and evidence/operator branches are explicitly "
        "disabled: context drain, no-progress probes, new-level probes, "
        "persistent-cycle triggers, repeat guards, action-effect compilation, "
        "grid evidence, and learned/click ranking. The one-action checkpoint "
        "and optional hypothesis carryover remain because they are intrinsic "
        "to the fork/retry contract.\n"
    )
    activations = [
        cell
        for cell in cells
        if "HYPOTHESIS_PROBE_STATUS" in source(cell)
        and "install_hypothesis_probe(" in source(cell)
    ]
    if len(activations) != 1:
        raise RuntimeError("probe activation cell must occur exactly once")
    activation = source(activations[0])
    activation = _replace_once(
        activation,
        '\n'.join(
            [
                'os.environ.setdefault("ARC3_HP_EARLY_FORK", "1")',
                'os.environ.setdefault("ARC3_HP_EARLY_FORK_ACTIONS", "8")',
                'os.environ.setdefault("ARC3_HP_EARLY_FORK_RETRY", "1")',
                'os.environ.setdefault("ARC3_HP_LEVEL1_RETRY", "1")',
                'os.environ.setdefault("ARC3_HP_LEVEL1_RETRY_ACTIONS", "140")',
                'os.environ.setdefault("ARC3_HP_MAX_PER_LEVEL", "2")',
            ]
        ),
        '\n'.join(
            [
                'os.environ.setdefault("ARC3_HP_EARLY_FORK", "1")',
                'os.environ.setdefault("ARC3_HP_EARLY_FORK_ACTIONS", "8")',
                'os.environ.setdefault("ARC3_HP_EARLY_FORK_RETRY", "1")',
                'os.environ.setdefault("ARC3_HP_LEVEL1_RETRY", "1")',
                'os.environ.setdefault("ARC3_HP_LEVEL1_RETRY_ACTIONS", "140")',
                'os.environ.setdefault("ARC3_HP_MAX_PER_LEVEL", "2")',
                'os.environ.setdefault("ARC3_HP_CARRY_CHECKPOINT", "1")',
                'os.environ.setdefault("ARC3_HP_PROBE_FEEDBACK", "1")',
                'os.environ.setdefault("ARC3_HP_MAX_PROMPT_CHARS", "3500")',
                'os.environ.setdefault("ARC3_HP_MAX_CARRY_CHARS", "250")',
                'os.environ.setdefault("ARC3_HP_CONTEXT_DRAIN", "0")',
                'os.environ.setdefault("ARC3_HP_NO_PROGRESS_ACTIONS", "1000000000")',
                'os.environ.setdefault("ARC3_HP_REPEAT_ACTIONS", "0")',
                'os.environ.setdefault("ARC3_HP_NEW_LEVEL", "0")',
                'os.environ.setdefault("ARC3_HP_EVIDENCE", "0")',
                'os.environ.setdefault("ARC3_HP_REPEAT_GUARD", "0")',
                'os.environ.setdefault("ARC3_HP_CYCLE_TRIGGER", "0")',
                'os.environ.setdefault("ARC3_HP_ACTION_EFFECTS", "0")',
            ]
        ),
    )
    activations[0]["source"] = lines(activation)
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict:
    metadata = build_stack_metadata()
    metadata["id"] = (
        "intoxicatinglips/arc3-franzen-minimal-level1-fork-retry"
    )
    metadata["title"] = "ARC3 Franzen Minimal Level-1 Fork Retry"
    metadata["code_file"] = NOTEBOOK_NAME
    return metadata


def build(output_dir: Path = OUTPUT_DIR, *, force: bool = False) -> dict:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    manifest_path = output_dir / "candidate_manifest.json"
    if not force and any(
        path.exists()
        for path in (notebook_path, metadata_path, manifest_path)
    ):
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    notebook = build_notebook()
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
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "base_candidate": "candidate_duck_memory",
        "base_public_score": 30.23,
        "mechanism": (
            "one level-1 fork after eight actions, one level-1 RESET retry "
            "after 140 actions, and the minimal one-action/hypothesis contract"
        ),
        "default_switches": {
            "ARC3_HYPOTHESIS_PROBE": "1",
            "EXPOSE_RESET": "1",
            "ARC3_HP_EARLY_FORK": "1",
            "ARC3_HP_EARLY_FORK_ACTIONS": "8",
            "ARC3_HP_EARLY_FORK_RETRY": "1",
            "ARC3_HP_LEVEL1_RETRY": "1",
            "ARC3_HP_LEVEL1_RETRY_ACTIONS": "140",
            "ARC3_HP_MAX_PER_LEVEL": "2",
            "ARC3_HP_CARRY_CHECKPOINT": "1",
            "ARC3_HP_PROBE_FEEDBACK": "1",
            "ARC3_HP_MAX_PROMPT_CHARS": "3500",
            "ARC3_HP_MAX_CARRY_CHARS": "250",
            "ARC3_HP_CONTEXT_DRAIN": "0",
            "ARC3_HP_NO_PROGRESS_ACTIONS": "1000000000",
            "ARC3_HP_REPEAT_ACTIONS": "0",
            "ARC3_HP_NEW_LEVEL": "0",
            "ARC3_HP_EVIDENCE": "0",
            "ARC3_HP_REPEAT_GUARD": "0",
            "ARC3_HP_CYCLE_TRIGGER": "0",
            "ARC3_HP_ACTION_EFFECTS": "0",
        },
        "matched_controls": {
            "probe_off": "ARC3_HYPOTHESIS_PROBE=0",
            "fork_off": "ARC3_HP_EARLY_FORK=0",
            "retry_off": "ARC3_HP_LEVEL1_RETRY=0",
        },
        "trigger_policy": {
            "early_fork": True,
            "early_fork_actions": 8,
            "early_fork_retry_after_failure": True,
            "level1_retry": True,
            "level1_retry_actions": 140,
            "level1_retry_max_per_game": 1,
            "max_probes_per_level": 2,
            "context_drain": False,
            "no_progress_probe": False,
            "cycle_trigger": False,
            "repeat_guard": False,
            "action_effects": False,
            "grid_evidence": False,
        },
        "files": {
            "notebook": {
                "path": str(notebook_path),
                "sha256": sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path),
                "sha256": sha256(metadata_path),
            },
            "probe_module": {
                "path": str(PROBE_MODULE),
                "sha256": sha256(PROBE_MODULE),
            },
            "state_evidence_module": {
                "path": str(EVIDENCE_MODULE),
                "sha256": sha256(EVIDENCE_MODULE),
            },
        },
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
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
