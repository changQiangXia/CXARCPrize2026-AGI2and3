"""Build H80: H71 plus the overridable exact no-op repeat guard."""

from __future__ import annotations

import argparse
import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import lines, sha256, source
from src.build_arc3_length_stub_scoring_prompt_candidate import (
    _activation_source as _h71_activation_source,
)
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    RTX_DOCKER_IMAGE,
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_prompt"
CONTROL_NOTEBOOK = CONTROL_DIR / "arc3_length_stub_scoring_prompt.ipynb"
CONTROL_NOTEBOOK_SHA256 = (
    "97c9e8d6cac67e4969eb32fce562bae3783684c6c3c88c0676e94904d8a85fe8"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_noop_guard"
NOTEBOOK_NAME = "arc3_length_stub_scoring_noop_guard.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-memory-v3-length-stub-scoring-noop-guard"
KERNEL_TITLE = "ARC3 Memory V3 Length Stub Scoring Noop Guard"


def _activation_source() -> str:
    return (
        _h71_activation_source()
        + '_length_stub_os.environ["ARC3_NOOP_REPEAT_GUARD"] = "1"\n'
        + 'print(\n'
        + '    "ARC3_NOOP_REPEAT_GUARD_STATUS",\n'
        + '    {"enabled": True, "identity_border": 0, "overridable": True},\n'
        + "    flush=True,\n"
        + ")\n"
    )


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            "H71 control hash changed: "
            f"{sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    activation_matches = [
        index
        for index, cell in enumerate(cells)
        if "ARC3_SCORING_PROMPT_STATUS" in source(cell)
    ]
    if activation_matches != [22]:
        raise RuntimeError(
            f"unexpected H71 activation cells: {activation_matches}"
        )
    title = source(cells[0])
    marker = "# ARC3 Memory V3 Length Stub Scoring Prompt"
    if title.count(marker) != 1:
        raise RuntimeError("expected one H71 title marker")
    cells[0]["source"] = lines(
        title.replace(
            marker,
            "# ARC3 Memory V3 Length Stub Scoring Noop Guard",
            1,
        )
        + (
            "\nThis treatment preserves H71 and enables the existing exact "
            "whole-frame state/action no-op guard. A refused action can be "
            "immediately re-issued once, preventing a self-sealing hard block.\n"
        )
    )
    cells[22]["source"] = lines(_activation_source())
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
    if len(notebook["cells"]) != len(control["cells"]):
        raise RuntimeError("H80 must not add or remove cells")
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
        "# ARC3 Memory V3 Length Stub Scoring Noop Guard\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt`\n"
        f"- Control SHA-256: `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Treatment: `ARC3_NOOP_REPEAT_GUARD=1`\n"
        "- Identity uses the exact whole 64x64 frame; border cropping remains 0\n"
        "- A blocked action is overridable by immediate re-issue\n"
        "- Guard refusal starts from level 2 via ARC3_GUARDS_FROM_LEVEL=2\n"
        "- No push, remote dev, or competition submission is authorized\n",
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
                "intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt"
            ),
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "overridable_exact_noop_repeat_guard",
            "env": "ARC3_NOOP_REPEAT_GUARD",
            "value": "1",
            "state_identity_border": 0,
            "guards_from_level": 2,
            "override": "immediate re-issue executes once",
            "activation_cell": 22,
            "local_exposure": {
                "actions": 68682,
                "exact_noop_rate": 0.114368,
                "positive_score_noop_rate": 0.060644,
                "zero_score_noop_rate": 0.157886,
                "repeated_state_action_rate": 0.096823,
                "repeated_noop_state_action_rate": 0.033080,
                "actionable_repeated_noop": 387,
                "actionable_repeated_noop_rate": 0.005635,
                "actionable_positive_rate": 0.012591,
                "actionable_zero_rate": 0.0,
            },
        },
        "preserved": {
            "scoring_and_pacing_prompt": True,
            "length_retry_patch": True,
            "dead_reasoning_stub": True,
            "summary_disabled": True,
            "adaptive_disabled": True,
            "harness_patch_exact": True,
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
            "Single exact no-op guard switch on H71. Observational cycle rates "
            "are exposure evidence, not a score result."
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
