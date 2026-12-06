"""Build a safe-arbiter challenger that prunes duplicate resume context."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
BASE_DIR = (
    ROOT
    / "kaggle_kernels"
    / "arc3_agi_boys_tree_effect_safe_arbiter"
)
BASE_NOTEBOOK = (
    BASE_DIR / "arc3_agi_boys_tree_effect_safe_arbiter.ipynb"
)
BASE_NOTEBOOK_SHA256 = (
    "6ede3ffd7af3b8fdedd8c3787d03e94861ff56154794f2f607feee9e9ae9a1cc"
)
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "arc3_agi_boys_safe_arbiter_resume_prune"
)
NOTEBOOK_NAME = "arc3_agi_boys_safe_arbiter_resume_prune.ipynb"
KERNEL_ID = (
    "intoxicatinglips/"
    "arc3-agi-boys-safe-arbiter-resume-prune"
)
KERNEL_TITLE = "ARC3 AGI Boys Safe Arbiter Resume Prune"
OLD_TITLE = "ARC3 AGI Boys Tree Effect Safe Arbiter"
SETUP_CELL_INDEX = 5
SETUP_ANCHOR = "    'ARC3_FRAME_DIFF_HINT': '1',\n"
SETUP_INSERT = "    'ARC3_PRUNE_CONTROL_CONTEXT': '1',\n"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(value: str) -> list[str]:
    return value.splitlines(keepends=True)


def build_notebook() -> dict[str, Any]:
    if _sha256(BASE_NOTEBOOK) != BASE_NOTEBOOK_SHA256:
        raise RuntimeError("safe-arbiter base notebook hash changed")
    notebook = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])

    title = _source(cells[0])
    if title.count(OLD_TITLE) != 1:
        raise RuntimeError("expected exactly one safe-arbiter title")
    cells[0]["source"] = _lines(
        title.replace(OLD_TITLE, KERNEL_TITLE, 1)
    )

    setup = _source(cells[SETUP_CELL_INDEX])
    if setup.count(SETUP_ANCHOR) != 1:
        raise RuntimeError("cannot locate setup prompt-switch anchor")
    cells[SETUP_CELL_INDEX]["source"] = _lines(
        setup.replace(
            SETUP_ANCHOR,
            SETUP_ANCHOR + SETUP_INSERT,
            1,
        )
    )
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(
        (BASE_DIR / "kernel-metadata.json").read_text(encoding="utf-8")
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


def build(
    output_dir: Path = OUTPUT_DIR,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    paths = {
        "notebook": output_dir / NOTEBOOK_NAME,
        "metadata": output_dir / "kernel-metadata.json",
        "readme": output_dir / "README.md",
        "manifest": output_dir / "candidate_manifest.json",
    }
    if not force and any(path.exists() for path in paths.values()):
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    notebook = build_notebook()
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    paths["notebook"].write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    paths["metadata"].write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    paths["readme"].write_text(
        "# ARC3 Safe Arbiter Resume Prune\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `arc3_agi_boys_tree_effect_safe_arbiter`\n"
        f"- Control notebook SHA-256: `{BASE_NOTEBOOK_SHA256}`\n"
        "- Single treatment: `ARC3_PRUNE_CONTROL_CONTEXT=1`\n"
        "- Drops internally tagged resume control messages and their duplicate "
        "unchanged board images before history commit; trailing user openers "
        "are removed only for conversation-alternation repair and regenerated "
        "on the next invocation\n"
        "- Retains assistant reasoning, tool calls, tool results, and executed "
        "action summaries\n"
        "- Status: component evidence complete; dev NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "promotion_status": "component_validated_not_dev_ready",
        "validation": "validation.json",
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "control": {
            "candidate": BASE_DIR.name,
            "notebook_sha256": BASE_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "prune_resume_control_context",
            "changed_cells": [0, SETUP_CELL_INDEX],
            "environment": {
                "ARC3_PRUNE_CONTROL_CONTEXT": "1",
            },
            "mechanism": (
                "Remove tagged scheduling-resume messages and their repeated "
                "unchanged board images when committing model history. The "
                "harness also trims trailing user openers for alternation "
                "repair; later invocations regenerate those openers. Assistant "
                "messages, tool calls, tool results, and earlier user messages "
                "remain."
            ),
            "evidence": (
                "research/ARC3_RESUME_CONTEXT_REPLAY_20261031.json"
            ),
            "public_evidence": (
                "research/ARC3_RESUME_PRUNE_PUBLIC_EVIDENCE_20261031.md"
            ),
            "slow_game_replay": {
                "games": ["r11l", "re86", "vc33"],
                "requests": 258,
                "resume_requests": 77,
                "resume_control_messages": 1402,
                "resume_images": 1402,
                "control_character_share": 0.13222,
                "estimated_prompt_token_saving": 0.09009,
                "prompts_over_100k_before": 48,
                "prompts_over_100k_after": 20,
                "noncontrol_message_loss": 0,
                "orphan_tool_messages_before": 0,
                "orphan_tool_messages_after": 0,
                "assistant_tool_calls_retained": 5012,
                "trailing_user_openers_removed": 115,
            },
            "why_substantive": (
                "The three slowest terminal games accumulated over one "
                "thousand redundant resume messages and images. In r11l, "
                "estimated prompt-token savings reach 15.0% and no logged "
                "prompt remains above 100k tokens after transformation."
            ),
            "claim_boundary": (
                "Offline request-log replay establishes removable context "
                "pressure, not unchanged production actions or score."
            ),
        },
        "claim_boundary": (
            "This is a runtime-latency component candidate. It must not be "
            "pushed until a matched local or remote comparison shows that "
            "pruning does not reduce task quality."
        ),
    }
    paths["manifest"].write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return {
        "output_dir": str(output_dir),
        "kernel_id": KERNEL_ID,
        "notebook_sha256": _sha256(paths["notebook"]),
        "metadata_sha256": _sha256(paths["metadata"]),
    }


def main() -> None:
    print(json.dumps(build(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
