"""Build a single-variable no-op guard branch over the cache-safe candidate."""

from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import (
    compress_writefile_cells,
    lines,
    sha256,
    source,
)
from src.build_arc3_evidence_loop_candidate import (
    EVIDENCE_PROFILE_SETTINGS,
    TREATMENT_OUTPUT,
    build_metadata as build_parent_metadata,
    build_notebook as build_parent_notebook,
)


ROOT = Path(__file__).resolve().parents[1]
PARENT_CANDIDATE = TREATMENT_OUTPUT
OUTPUT = ROOT / "kaggle_kernels" / "candidate_duck_agi_boys_cache_safe_noop_guard"
NOTEBOOK = "candidate_duck_agi_boys_cache_safe_noop_guard.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-agi-boys-cache-safe-noop-guard"
TITLE = "ARC3 AGI Boys Cache-Safe Noop Guard"
STAGE0_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "cache_safe_noop_guard_stage0.json"
)
PUBLIC_EVIDENCE = ROOT / "research" / "ARC3_PUBLIC_SCAN_20261026.md"
GUARD_SOURCE = (
    ROOT
    / "research"
    / "work"
    / "the_agi_boys_patched"
    / "ARC3-Inference"
    / "inference"
    / "agent"
    / "noop_repeat_guard.py"
)

GUARD_PROFILE = dict(EVIDENCE_PROFILE_SETTINGS)
GUARD_PROFILE["ARC3_NOOP_REPEAT_GUARD"] = "1"
GUARD_PROFILE["ARC3_REPEAT_STATE_GUARD"] = "0"
GUARD_PROFILE["ARC3_DEATH_REPEAT_GUARD"] = "0"
GUARD_PROFILE["ARC3_DEATH_LEDGER"] = "0"


def _replace_once(text: str, before: str, after: str, label: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"{label} must occur exactly once")
    return text.replace(before, after, 1)


def build_notebook() -> dict[str, Any]:
    notebook = copy.deepcopy(build_parent_notebook("treatment"))
    cells = notebook["cells"]

    title_index = next(
        (
            index
            for index, cell in enumerate(cells)
            if source(cell).startswith("# ARC3 AGI Boys Cache-Safe Playbook")
        ),
        -1,
    )
    if title_index < 0:
        raise RuntimeError("parent treatment title cell not found")
    cells[title_index]["source"] = lines(
        "# ARC3 AGI Boys Cache-Safe Noop Guard\n\n"
        "This branch is the cache-safe evidence-playbook treatment with exactly "
        "one additional public mechanism: `ARC3_NOOP_REPEAT_GUARD=1`.\n\n"
        "The guard stores only `(level, full-frame state hash, action signature)` "
        "pairs observed to change nothing outside the HUD border. A blocked "
        "action can be immediately reissued once as an explicit override. The "
        "guard applies from level 2, while the death guard and per-snippet "
        "repeat-state guard remain disabled.\n"
    )

    profile_index = next(
        (
            index
            for index, cell in enumerate(cells)
            if "ARC3_COMPOSITE_PROFILE_STATUS" in source(cell)
            and '_profile_os.environ.get("ARC3_COMPOSITE_PROFILE", "agi_cache")'
            in source(cell)
        ),
        -1,
    )
    if profile_index < 0:
        raise RuntimeError("parent treatment profile cell not found")
    profile = _replace_once(
        source(cells[profile_index]),
        '"ARC3_NOOP_REPEAT_GUARD": "0"',
        '"ARC3_NOOP_REPEAT_GUARD": "1"',
        "known-noop guard activation",
    )
    if '"ARC3_REPEAT_STATE_GUARD": "0"' not in profile:
        raise RuntimeError("repeat-state guard must remain disabled")
    if '"ARC3_DEATH_REPEAT_GUARD": "0"' not in profile:
        raise RuntimeError("death repeat guard must remain disabled")
    cells[profile_index]["source"] = lines(profile)
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = build_parent_metadata("treatment")
    metadata["id"] = KERNEL_ID
    metadata["title"] = TITLE
    metadata["code_file"] = NOTEBOOK
    return metadata


def _differing_cells() -> list[int]:
    parent = build_parent_notebook("treatment")["cells"]
    candidate = build_notebook()["cells"]
    if len(parent) != len(candidate):
        raise RuntimeError("parent and no-op variant cell counts differ")
    return [
        index
        for index, (left, right) in enumerate(zip(parent, candidate))
        if source(left) != source(right)
    ]


def build(*, force: bool = False) -> dict[str, Any]:
    output = OUTPUT.resolve()
    notebook_path = output / NOTEBOOK
    metadata_path = output / "kernel-metadata.json"
    manifest_path = output / "candidate_manifest.json"
    if not force and any(
        path.exists() for path in (notebook_path, metadata_path, manifest_path)
    ):
        raise RuntimeError(f"candidate output already exists: {output}")

    notebook = compress_writefile_cells(build_notebook())
    metadata = build_metadata()
    differing = _differing_cells()
    if differing != [0, 30]:
        raise RuntimeError(
            "no-op variant must differ from its parent only in title and profile; "
            f"found {differing}"
        )

    output.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(notebook, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )

    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "role": "treatment",
        "candidate": str(output),
        "kernel_id": metadata["id"],
        "kernel_title": metadata["title"],
        "control_candidate": str(PARENT_CANDIDATE.resolve()),
        "control_kernel_id": (
            "intoxicatinglips/arc3-agi-boys-cache-safe-playbook"
        ),
        "default_profile": "agi_cache",
        "single_variable": "ARC3_NOOP_REPEAT_GUARD=0 -> 1",
        "mechanism": (
            "cache-safe evidence playbook plus an overridable exact-state "
            "known-no-op guard"
        ),
        "guard_contract": {
            "enabled": {
                "ARC3_NOOP_REPEAT_GUARD": "1",
            },
            "disabled": {
                "ARC3_DEATH_REPEAT_GUARD": "0",
                "ARC3_DEATH_LEDGER": "0",
                "ARC3_REPEAT_STATE_GUARD": "0",
            },
            "key": (
                "(level, full-frame state hash with "
                "ARC3_STATE_IDENTITY_BORDER=0, action signature)"
            ),
            "recording": (
                "only actions with border-insensitive gameplay_changed=false"
            ),
            "override": (
                "one immediate reissue of the same blocked action executes"
            ),
            "level_scope": (
                "store clears when the level changes and survives death/reset"
            ),
            "minimum_level": 2,
        },
        "profile_overrides": GUARD_PROFILE,
        "difference_contract": {
            "parent": str(PARENT_CANDIDATE.resolve()),
            "differing_cell_indices": differing,
            "allowed_differences": [
                "title and candidate identity",
                "known-noop guard activation",
            ],
            "runtime_cells_identical": True,
        },
        "public_evidence": {
            "report": str(PUBLIC_EVIDENCE),
            "source": "yongjiehshi/arc3-duck-lab-t06",
            "claim": (
                "ARC3_NOOP_REPEAT_GUARD=1 added 16 levels on 25 public "
                "games and replicated"
            ),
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
            "stage0_plan": {
                "path": str(STAGE0_PLAN),
                "sha256": sha256(STAGE0_PLAN),
            },
            "public_evidence": {
                "path": str(PUBLIC_EVIDENCE),
                "sha256": sha256(PUBLIC_EVIDENCE),
            },
            "guard_source": {
                "path": str(GUARD_SOURCE),
                "sha256": sha256(GUARD_SOURCE),
            },
        },
        "telemetry": {
            "stop_reasons": [
                "known_noop",
            ],
            "counters": [
                "known_noop refusals",
                "immediate override executions",
                "contradicting successful reissues",
                "actions per completed level",
            ],
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "upload": {
            "notebook_bytes": notebook_path.stat().st_size,
            "limit_bytes": 1_000_000,
            "below_limit": notebook_path.stat().st_size < 1_000_000,
        },
        "claim_boundary": (
            "Local single-variable branch only. The public replication is "
            "motivation, not hidden-score evidence. No remote run exists."
        ),
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build(force=args.force), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
