"""Build H60 with a structured, state-preserving rolling-summary request."""

from __future__ import annotations

import argparse
import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_adaptive_floor_semantic_replacement_candidate import (
    _semantic_replacement_activation_source,
)
from src.build_arc3_composite_candidate import lines, sha256, source
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    RTX_DOCKER_IMAGE,
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = (
    ROOT / "kaggle_kernels" / "arc3_adaptive_floor_semantic_replacement"
)
CONTROL_NOTEBOOK = (
    CONTROL_DIR / "arc3_adaptive_floor_semantic_replacement.ipynb"
)
CONTROL_NOTEBOOK_SHA256 = (
    "cd49f7231af26aece2735dcb0f089795fbc8bcc4ecd6d75b66d71542c008edcf"
)
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "arc3_adaptive_floor_structured_summary"
)
NOTEBOOK_NAME = "arc3_adaptive_floor_structured_summary.ipynb"
KERNEL_ID = (
    "intoxicatinglips/arc3-memory-v3-adaptive-floor-structured-summary"
)
KERNEL_TITLE = "ARC3 Memory V3 Adaptive Floor Structured Summary"

PATCH_BEFORE = """        request_text = (
            "\\n".join([*context_lines, "", SUMMARY_REQUEST_PROMPT])
            if context_lines
            else SUMMARY_REQUEST_PROMPT
        )
"""
PATCH_AFTER = """        summary_prompt_prefix = os.environ.get(
            "ARC3_SUMMARY_PROMPT_PREFIX", ""
        ).strip()
        summary_instruction = (
            f"{summary_prompt_prefix}\\n\\n{SUMMARY_REQUEST_PROMPT}"
            if summary_prompt_prefix
            else SUMMARY_REQUEST_PROMPT
        )
        request_text = (
            "\\n".join([*context_lines, "", summary_instruction])
            if context_lines
            else summary_instruction
        )
"""

SUMMARY_PROMPT_PREFIX = """Summary continuation contract:
- State the current level and exact action number.
- Record verified mechanics together with the action evidence that established each one.
- Record refuted or unsafe alternatives and why they failed.
- Preserve unresolved hypotheses, including competing interpretations.
- Preserve the active plan and the next 1-3 concrete probes or actions.
- Preserve counters, cooldowns, visible time or action budget, irreversible state, and the last executed action/outcome.
- Separate observations from assumptions and do not invent facts.
- Do not emit tool calls or code blocks; this is context state, not an action request."""

COMPACT_SUMMARY_PROMPT_PREFIX = """Summary continuation contract:
- Return 7-10 concise bullets and no narrative wrapper.
- State current level/action; verified mechanics with evidence; refuted alternatives; unresolved hypotheses; active plan and next probes; counters/cooldowns/budget/irreversible state; and observation versus assumption.
- Do not repeat a fact in multiple bullets.
- Omit raw board dumps, long reasoning, and anything recomputable from the current frame.
- BREVITY OVERRIDE: ignore the generic instruction that length does not matter. Keep the entire summary under 900 characters; cover every field before elaborating.
- Do not emit tool calls or code blocks; this is context state, not an action request."""

HANDOFF_SUMMARY_PROMPT_PREFIX = """Summary continuation contract:
- Return exactly seven labeled bullets in this fixed order: CURRENT, VERIFIED, REFUTED, OPEN, PLAN, BUDGET, LIMITS.
- CURRENT: current level/action; last executed action or call; whether progress, reset, no-op, or failure occurred.
- VERIFIED: mechanics established by explicit action evidence, retaining decisive coordinates, counters, and object identities.
- REFUTED: failed, blocked, unsafe, or no-op alternatives and the evidence that rejected each one.
- OPEN: unresolved competing hypotheses, including the most useful discriminating observation.
- PLAN: the active plan and next 1-3 concrete probes/actions with the expected observable effect.
- BUDGET: remaining time/action budget, cooldowns, irreversible state, and latest outcome.
- LIMITS: separate observation from assumption; omit recomputable board dumps, repetition, tool calls, and code.
- Keep the entire summary at or below 900 characters. Cover every field before elaborating."""

HANDOFF_STATUS_SUMMARY_PROMPT_PREFIX = HANDOFF_SUMMARY_PROMPT_PREFIX.replace(
    "- CURRENT: current level/action; last executed action or call; whether progress, reset, no-op, or failure occurred.",
    "- CURRENT: current level/action; last executed action or call; whether progress, reset, no-op, or failure occurred. Copy level, action number, and level-progress status only from the newest runtime/user update; if it says the same level, do not call it progress.",
)

STRICT_HANDOFF_SUMMARY_PROMPT_PREFIX = """Summary continuation contract:
- Return exactly seven labeled bullets in this fixed order: CURRENT, VERIFIED, REFUTED, OPEN, PLAN, BUDGET, LIMITS.
- CURRENT must contain `level=<n>, action=<n>, status=<SAME_LEVEL|LEVEL_ADVANCED|GAME_OVER|NO_ACTION|UNKNOWN>, last=<action/call>`, copied only from the newest runtime/user update. Write `unknown` when absent; never infer progress from an intended plan or earlier reasoning.
- VERIFIED: mechanics established by explicit action evidence, retaining decisive coordinates, counters, and identities.
- REFUTED: failed, blocked, unsafe, or no-op alternatives with evidence. If none exist, write `none observed`; do not invent one.
- OPEN: unresolved competing hypotheses and the most discriminating observation.
- PLAN: next 1-3 concrete probes/actions and their expected observable effect.
- BUDGET: remaining time/action budget, cooldowns, irreversible state, and latest outcome; write `unknown` for missing values.
- LIMITS: separate observation from assumption; omit recomputable board dumps, repetition, tool calls, and code.
- Keep the entire summary at or below 900 characters. Cover every field before elaborating."""


def _replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"expected one replacement marker: {before!r}")
    return text.replace(before, after, 1)


def _source_patch_cell_source() -> str:
    return (
        "# Add a structured prefix to rolling-summary requests.\n"
        "from pathlib import Path as _structured_summary_pathlib\n"
        "_structured_summary_path = (\n"
        "    BUNDLE_DIR\n"
        '    / "src/ARC3-Inference/inference/agent/tool_agent.py"\n'
        ")\n"
        "_structured_summary_text = _structured_summary_pathlib(\n"
        "    _structured_summary_path\n"
        ').read_text(encoding="utf-8")\n'
        "_structured_summary_before = "
        + repr(PATCH_BEFORE)
        + "\n"
        "_structured_summary_after = "
        + repr(PATCH_AFTER)
        + "\n"
        "if _structured_summary_text.count(_structured_summary_before) != 1:\n"
        "    raise RuntimeError(\n"
        '        "expected one rolling-summary request construction"\n'
        "    )\n"
        "_structured_summary_pathlib(_structured_summary_path).write_text(\n"
        "    _structured_summary_text.replace(\n"
        "        _structured_summary_before,\n"
        "        _structured_summary_after,\n"
        "        1,\n"
        "    ),\n"
        '    encoding="utf-8",\n'
        ")\n"
        'print("ARC3_STRUCTURED_SUMMARY_PATCH_APPLIED", flush=True)\n'
    )


def _structured_summary_activation_source() -> str:
    text = _semantic_replacement_activation_source()
    text = _replace_once(
        text,
        '    "ARC3_SUMMARY_MAX_GEN": "12288",\n',
        '    "ARC3_SUMMARY_MAX_GEN": "12288",\n'
        '    "ARC3_SUMMARY_PROMPT_PREFIX": '
        + repr(SUMMARY_PROMPT_PREFIX)
        + ",\n",
    )
    text = _replace_once(
        text,
        'print(\n    "ARC3_SEMANTIC_REPLACEMENT_STATUS",',
        'print(\n    "ARC3_STRUCTURED_SUMMARY_STATUS",\n'
        '    {"installed": True, "fields": 7},\n'
        "    flush=True,\n"
        ")\n"
        'print(\n    "ARC3_SEMANTIC_REPLACEMENT_STATUS",',
    )
    return text


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            "semantic-replacement control hash changed: "
            f"{sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    title = source(cells[0])
    title = _replace_once(
        title,
        "# ARC3 Memory V3 Adaptive Floor Semantic Replacement",
        "# ARC3 Memory V3 Adaptive Floor Structured Summary",
    )
    title += (
        "\nThis treatment keeps H60's summary-replaces-history policy and adds "
        "one summary-prompt prefix. The prefix requires current level/action, "
        "verified mechanics with evidence, refutations, unresolved hypotheses, "
        "the active plan and next probes, operational counters/budgets, and a "
        "clear observation-versus-assumption split.\n"
    )
    cells[0]["source"] = lines(title)
    length_patch_index = next(
        index
        for index, cell in enumerate(cells)
        if "ARC3_LENGTH_NUDGE_PATCH_APPLIED" in source(cell)
    )
    cells.insert(
        length_patch_index + 1,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(_source_patch_cell_source()),
        },
    )
    activation_index = next(
        index
        for index, cell in enumerate(cells)
        if "_floor_budget.install(" in source(cell)
        and "ARC3_SEMANTIC_REPLACEMENT_STATUS" in source(cell)
    )
    cells[activation_index]["source"] = lines(
        _structured_summary_activation_source() + "\n"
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
            "docker_image": RTX_DOCKER_IMAGE,
        }
    )
    return metadata


def build(
    output_dir: Path = OUTPUT_DIR,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    manifest_path = output_dir / "candidate_manifest.json"
    readme_path = output_dir / "README.md"
    if not force and any(
        path.exists()
        for path in (notebook_path, metadata_path, manifest_path, readme_path)
    ):
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    notebook = build_notebook()
    if len(notebook["cells"]) != len(control["cells"]) + 1:
        raise RuntimeError("structured summary must add exactly one cell")
    if _memory_source(notebook) != _memory_source(control):
        raise RuntimeError("solved-memory module changed")
    if _policy_spans(notebook) != _policy_spans(control):
        raise RuntimeError("gameplay policy spans changed")
    if _extract_uncompressed_writefile_hash(
        notebook,
        "/kaggle/harness-changes.patch",
    ) != _extract_uncompressed_writefile_hash(
        control,
        "/kaggle/harness-changes.patch",
    ):
        raise RuntimeError("embedded harness patch changed")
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
        "# ARC3 Memory V3 Adaptive Floor Structured Summary\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control:\n"
        "  `intoxicatinglips/arc3-memory-v3-adaptive-floor-semantic-replacement`\n"
        "- Control notebook SHA-256:\n"
        f"  `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Single treatment: structured summary prompt prefix\n"
        "- H60 summary-replaces-history policy remains exact\n"
        "- No model, scheduler, vision, guard, or gameplay-policy change\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "The prefix forces continuation state into an explicit contract rather\n"
        "than relying on a generic summary to retain the current goal, evidence,\n"
        "refutations, plan, next probes, counters, and budget.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "kernel": (
                "intoxicatinglips/"
                "arc3-memory-v3-adaptive-floor-semantic-replacement"
            ),
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "structured_summary_prompt",
            "target": "ARC3-Inference/inference/agent/tool_agent.py",
            "before": PATCH_BEFORE,
            "after": PATCH_AFTER,
            "env": {
                "ARC3_SUMMARY_PROMPT_PREFIX": SUMMARY_PROMPT_PREFIX,
            },
            "required_fields": [
                "current level/action",
                "verified mechanics with evidence",
                "refuted alternatives",
                "unresolved hypotheses",
                "active plan and next probes",
                "counters/time/action budget/irreversible state",
                "observation versus assumption",
            ],
        },
        "preserved": {
            "semantic_replacement_treatment_exact": True,
            "dead_reasoning_treatment_exact": True,
            "length_nudge_source_patch_exact": True,
            "adaptive_floor_module_exact": True,
            "solved_memory_exact": True,
            "embedded_harness_patch_exact": True,
            "gameplay_policy_spans_exact": True,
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
            "readme": {
                "path": str(readme_path),
                "sha256": sha256(readme_path),
            },
        },
        "upload": {
            "notebook_bytes": notebook_path.stat().st_size,
            "limit_bytes": 1_000_000,
            "below_limit": notebook_path.stat().st_size < 1_000_000,
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "claim_boundary": (
            "Static and behavioral validation only. No remote dev or score "
            "exists for the structured-summary candidate."
        ),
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
