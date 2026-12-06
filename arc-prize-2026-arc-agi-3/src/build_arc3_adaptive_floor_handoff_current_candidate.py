"""Build H64: H63 with deterministic CURRENT summary repair."""

from __future__ import annotations

import argparse
import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import lines, sha256, source
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    RTX_DOCKER_IMAGE,
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc3_adaptive_floor_handoff_summary"
CONTROL_NOTEBOOK = (
    CONTROL_DIR / "arc3_adaptive_floor_handoff_summary.ipynb"
)
CONTROL_NOTEBOOK_SHA256 = (
    "3551411ad6d6a11199a588e25b9ece3ee26d1c2b62ec0cc1b7140ef8329280fa"
)
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "arc3_adaptive_floor_handoff_current"
)
NOTEBOOK_NAME = "arc3_adaptive_floor_handoff_current.ipynb"
KERNEL_ID = (
    "intoxicatinglips/arc3-memory-v3-adaptive-floor-handoff-current"
)
KERNEL_TITLE = "ARC3 Memory V3 Adaptive Floor Handoff Current"
SIMULATION = (
    ROOT
    / "research"
    / "ARC3_SUMMARY_CURRENT_NORMALIZER_SIMULATION_20261029.json"
)
TOOL_AGENT_ANCHOR = (
    '        text = _normalize_message_content(message.get("content", "")).strip()\n'
    '        if message.get("tool_calls"):\n'
)
MESSAGE_ANCHOR = "def _message_is_summary(message: dict[str, Any]) -> bool:\n"

NORMALIZER_SOURCE = r'''
_ARC3_CURRENT_LINE = re.compile(
    r"(?im)^(\s*[-*]?\s*CURRENT:\s*)(.*)$"
)
_ARC3_STATUS_ASSIGNMENT = re.compile(
    r"(?i)\bstatus\s*=\s*[A-Z_]+(?:\s*\([^)]*\))?"
)
_ARC3_SAME_PROGRESS = re.compile(
    r"(?i)\b(?:level[- ]progress|progress)\s*[:=]?\s*"
    r"(?:completed|successful|success|advanced)\b"
)
_ARC3_ADVANCED_NEGATION = re.compile(
    r"(?i)\b(?:still on the same level|level not completed|not completed)\b"
)


def _arc3_summary_status(summary: dict[str, Any] | None) -> str | None:
    if not isinstance(summary, dict) or summary.get("stale"):
        return None
    if summary.get("run_complete"):
        return "GAME_WON"
    if summary.get("level_transition") or summary.get("level_completed"):
        return "LEVEL_ADVANCED"
    if summary.get("game_over"):
        return "LEVEL_RESET"
    try:
        executed = int(summary.get("executed_count") or 0)
    except (TypeError, ValueError):
        executed = 0
    return "SAME_LEVEL" if executed else "UNKNOWN"


def _arc3_summary_current_header(
    summary: dict[str, Any] | None,
) -> str | None:
    if not isinstance(summary, dict) or summary.get("stale"):
        return None
    level = summary.get("level")
    step = summary.get("end_action_num", summary.get("action_num"))
    status = _arc3_summary_status(summary)
    if level is None or step is None or status is None:
        return None
    try:
        level = int(level)
        step = int(step)
    except (TypeError, ValueError):
        return None
    actions = summary.get("executed_actions")
    last = str(actions[-1]) if isinstance(actions, list) and actions else "unknown"
    return (
        f"CURRENT: level {level}, step {step}, "
        f"status={status}, last={last}."
    )


def _arc3_normalize_summary_current(
    text: str,
    summary: dict[str, Any] | None,
) -> str:
    if not isinstance(text, str) or not text:
        return text
    header = _arc3_summary_current_header(summary)
    if header is None or not isinstance(summary, dict):
        return text
    try:
        level = int(summary["level"])
        step = int(
            summary.get("end_action_num", summary.get("action_num"))
        )
    except (KeyError, TypeError, ValueError):
        return text
    status = _arc3_summary_status(summary)
    if status is None:
        return text
    match = _ARC3_CURRENT_LINE.search(text)
    if match is None:
        return f"{header}\n{text}"
    line = match.group(2).strip()
    if status == "LEVEL_ADVANCED":
        line = _ARC3_ADVANCED_NEGATION.sub("status=LEVEL_ADVANCED", line)
    elif status == "SAME_LEVEL":
        line = _ARC3_SAME_PROGRESS.sub(f"status={status}", line)
    line = _ARC3_STATUS_ASSIGNMENT.sub(f"status={status}", line)
    prefixes = []
    if not re.search(rf"\blevel\s*[:=]?\s*{level}\b", line, re.I):
        prefixes.append(f"level {level}")
    if not re.search(rf"\bstep\s*[:=]?\s*{step}\b", line, re.I):
        prefixes.append(f"step {step}")
    if not re.search(rf"\bstatus\s*=\s*{re.escape(status)}\b", line, re.I):
        prefixes.append(f"status={status}")
    if prefixes:
        line = "; ".join(prefixes) + "; " + line
    return text[: match.start(2)] + line + text[match.end(2) :]

'''.strip()


def _patch_cell_source() -> str:
    before_message = MESSAGE_ANCHOR
    after_message = NORMALIZER_SOURCE + "\n\n\n" + before_message
    after_text = (
        '        text = _normalize_message_content('
        'message.get("content", "")).strip()\n'
        "        text = _arc3_normalize_summary_current(\n"
        "            text, self._last_step_summary\n"
        "        )\n"
        '        if message.get("tool_calls"):\n'
    )
    return (
        "# Repair summary CURRENT state from harness runtime metadata.\n"
        "from pathlib import Path as _summary_current_pathlib\n"
        "_summary_current_path = (\n"
        "    BUNDLE_DIR\n"
        '    / "src/ARC3-Inference/inference/agent/tool_agent.py"\n'
        ")\n"
        "_summary_current_text = _summary_current_pathlib(\n"
        "    _summary_current_path\n"
        ').read_text(encoding="utf-8")\n'
        "_summary_current_message_before = "
        + repr(before_message)
        + "\n"
        "_summary_current_message_after = "
        + repr(after_message)
        + "\n"
        "_summary_current_text_before = "
        + repr(TOOL_AGENT_ANCHOR)
        + "\n"
        "_summary_current_text_after = "
        + repr(after_text)
        + "\n"
        "if _summary_current_text.count(_summary_current_message_before) != 1:\n"
        "    raise RuntimeError(\"expected one summary message marker\")\n"
        "if _summary_current_text.count(_summary_current_text_before) != 1:\n"
        "    raise RuntimeError(\"expected one rolling-summary text marker\")\n"
        "_summary_current_text = _summary_current_text.replace(\n"
        "    _summary_current_message_before,\n"
        "    _summary_current_message_after,\n"
        "    1,\n"
        ")\n"
        "_summary_current_text = _summary_current_text.replace(\n"
        "    _summary_current_text_before,\n"
        "    _summary_current_text_after,\n"
        "    1,\n"
        ")\n"
        "_summary_current_pathlib(_summary_current_path).write_text(\n"
        "    _summary_current_text,\n"
        '    encoding="utf-8",\n'
        ")\n"
        'print("ARC3_SUMMARY_CURRENT_NORMALIZER_APPLIED", flush=True)\n'
    )


def _simulation_evidence() -> dict[str, Any]:
    report = json.loads(SIMULATION.read_text(encoding="utf-8"))
    result = {}
    for panel, payload in report["panels"].items():
        metrics = payload["metrics"]
        result[panel] = {
            "cases": payload["cases"],
            "games": payload["games"],
            "fact_recall_delta": metrics["fact_recall"]["delta"],
            "fact_recall_bootstrap_95": metrics["fact_recall"][
                "bootstrap_95"
            ],
            "field_coverage_delta": metrics["field_coverage_rate"]["delta"],
            "summary_chars_delta": metrics["summary_chars"]["delta"],
            "runtime_consistency": payload["runtime_consistency"],
        }
    return result


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            "handoff-summary control hash changed: "
            f"{sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    title = source(cells[0])
    marker = "# ARC3 Memory V3 Adaptive Floor Handoff Summary"
    if title.count(marker) != 1:
        raise RuntimeError("expected one H63 title marker")
    cells[0]["source"] = lines(
        title.replace(
            marker,
            "# ARC3 Memory V3 Adaptive Floor Handoff Current",
            1,
        )
        + (
            "\nThis treatment keeps H63 exact and adds one deterministic "
            "post-generation repair to the CURRENT summary line. Harness "
            "runtime level, end-action, and progress flags replace inferred "
            "metadata; model-authored non-status evidence is retained.\n"
        )
    )
    summary_patch_index = next(
        index
        for index, cell in enumerate(cells)
        if "ARC3_STRUCTURED_SUMMARY_PATCH_APPLIED" in source(cell)
    )
    cells.insert(
        summary_patch_index + 1,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(_patch_cell_source()),
        },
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
        raise RuntimeError("CURRENT normalizer must add exactly one cell")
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
    evidence = _simulation_evidence()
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
        "# ARC3 Memory V3 Adaptive Floor Handoff Current\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control:\n"
        "  `intoxicatinglips/arc3-memory-v3-adaptive-floor-handoff-summary`\n"
        f"- Control notebook SHA-256: `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Single treatment: deterministic repair of CURRENT summary metadata\n"
        "- H63 prompt, H60 replacement, H59 boundaries, adaptive floor, and "
        "gameplay policy remain exact\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "Simulated on recorded H63 outputs: dev fact recall `+1.95pp`, public "
        "holdout `+5.33pp`; summary length rises by only 16-19 characters and "
        "the 900-character pass rate is unchanged. This is a deterministic "
        "post-processing simulation, not a full-game score.\n",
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
                "arc3-memory-v3-adaptive-floor-handoff-summary"
            ),
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "deterministic_current_summary_header",
            "runtime_fields": [
                "level",
                "end_action_num",
                "level_transition",
                "game_over",
                "run_complete",
                "executed_count",
                "executed_actions",
            ],
            "local_simulation": evidence,
        },
        "preserved": {
            "handoff_summary_control_notebook": True,
            "summary_prompt_exact": True,
            "semantic_replacement_treatment_exact": True,
            "summary_boundaries_exact": True,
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
            "Deterministic simulation on recorded H63 summaries only. No H64 "
            "remote dev or hidden-score improvement exists."
        ),
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    manifest = build(args.output_dir, force=args.force)
    print(
        json.dumps(
            {
                "candidate": manifest["candidate"],
                "notebook_sha256": manifest["files"]["notebook"]["sha256"],
                "notebook_bytes": manifest["upload"]["notebook_bytes"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
