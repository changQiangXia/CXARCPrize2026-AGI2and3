"""Build H79: deferred rule-only memory plus the action-loop stack."""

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
CONTROL_DIR = (
    ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_rule_only_memory"
)
CONTROL_NOTEBOOK = (
    CONTROL_DIR / "arc3_length_stub_scoring_rule_only_memory.ipynb"
)
CONTROL_NOTEBOOK_SHA256 = (
    "d72ac18d43c5cfca6efc372b6d702f4dbd87bfcb8edfedb796be96b020fb75b9"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_rule_only_memory_action_loop"
NOTEBOOK_NAME = "arc3_rule_only_memory_action_loop.ipynb"
KERNEL_ID = (
    "intoxicatinglips/arc3-rule-only-memory-scoring-action-loop"
)
KERNEL_TITLE = "ARC3 Rule Only Memory Scoring Action Loop"


def _activation_source() -> str:
    return (
        source(CONTROL_NOTEBOOK_CELLS[22])
        + '_length_stub_os.environ["ARC3_STEP_VERIFICATION_HINT"] = "1"\n'
        + '_length_stub_os.environ["ARC3_AUTO_FRAME_DIFF"] = "1"\n'
        + 'print(\n'
        + '    "ARC3_RULE_ONLY_ACTION_LOOP_STATUS",\n'
        + '    {"step_verification": True, "auto_frame_diff": True},\n'
        + "    flush=True,\n"
        + ")\n"
    )


CONTROL_NOTEBOOK_CELLS = json.loads(
    CONTROL_NOTEBOOK.read_text(encoding="utf-8")
)["cells"]


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            "H77 control hash changed: "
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
            f"unexpected H77 activation cells: {activation_matches}"
        )
    title = source(cells[0])
    marker = "# ARC3 Memory V3 Length Stub Scoring Rule Only Memory"
    if title.count(marker) != 1:
        raise RuntimeError("expected one H77 title marker")
    cells[0]["source"] = lines(
        title.replace(
            marker,
            "# ARC3 Rule Only Memory Scoring Action Loop",
            1,
        )
        + (
            "\nThis deferred finalist hypothesis combines H77 rule-only memory "
            "with H73 plan-effect verification and H74 automatic frame diff. "
            "Every component must pass independently before it is tested.\n"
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
        raise RuntimeError("H79 must not add or remove cells")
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
        "# ARC3 Rule Only Memory Scoring Action Loop\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `intoxicatinglips/arc3-memory-v3-length-stub-scoring-rule-only-memory`\n"
        f"- Control SHA-256: `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Deferred combination of H77 + H73 + H74\n"
        "- Every component must pass independently before this stack is tested\n"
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
                "intoxicatinglips/arc3-memory-v3-length-stub-scoring-rule-only-memory"
            ),
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "combination": {
            "components": ["H77", "H73", "H74"],
            "env": {
                "ARC3_SLM_FULL_LEVELS": "0",
                "ARC3_STEP_VERIFICATION_HINT": "1",
                "ARC3_AUTO_FRAME_DIFF": "1",
            },
            "sequencing": (
                "deferred until all three component candidates pass independent "
                "matched safety gates"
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
        "ready_for_dev_request": False,
        "claim_boundary": (
            "Deferred composite hypothesis. All components must pass before "
            "this stack is tested."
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
                "ready_for_dev_request": False,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
