"""Build H81: H71 plus the public 31.21 adaptive planning toolkit."""

from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import lines, sha256, source
from src.build_arc3_length_stub_scoring_prompt_candidate import (
    _activation_source as _h71_activation_source,
)
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    ORIGINAL_CANDIDATE,
    ORIGINAL_NOTEBOOK_SHA256,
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
PUBLIC_NOTEBOOK = (
    ROOT
    / "research"
    / "public_arc3"
    / "laimerbotrolenk_lb-score-31-21-v2"
    / "v002__scriptVersionId-361078328"
    / "source.ipynb"
)
PUBLIC_NOTEBOOK_SHA256 = (
    "7b7f3f45271cc94bc0794ae555c226d87a6d8d064cefa5379d9eed9c46039090"
)
TOOLS_SOURCE_SHA256 = (
    "ae8ecffb0d1d984f4b9c58b1b0ecbfdcfbfabee652899406b1e902212429441f"
)
RUNTIME_SOURCE_SHA256 = (
    "ef5d6d73e029cdbde45275cd9b7c49b05729ae3b67b4421e23c938551b36d767"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_composite"
NOTEBOOK_NAME = "arc3_adaptive_toolkit_composite.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-adaptive-toolkit-composite"
KERNEL_TITLE = "ARC3 Adaptive Toolkit Composite"


def _public_sources() -> tuple[str, str]:
    if sha256(PUBLIC_NOTEBOOK) != PUBLIC_NOTEBOOK_SHA256:
        raise RuntimeError(
            "public 31.21 notebook hash changed: "
            f"{sha256(PUBLIC_NOTEBOOK)}"
        )
    notebook = json.loads(PUBLIC_NOTEBOOK.read_text(encoding="utf-8"))
    candidates = [
        source(cell)
        for cell in notebook["cells"]
        if cell.get("cell_type") == "code"
        and "ADAPTIVE_TOOLS_SOURCE = " in source(cell)
        and "ADAPTIVE_RUNTIME_SOURCE = " in source(cell)
    ]
    if len(candidates) != 1:
        raise RuntimeError(
            f"expected one adaptive-source cell, found {len(candidates)}"
        )
    assignments: dict[str, str] = {}
    for node in ast.parse(candidates[0]).body:
        if not (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        ):
            continue
        assignments[node.targets[0].id] = node.value.value
    tool_source = assignments.get("ADAPTIVE_TOOLS_SOURCE")
    runtime_source = assignments.get("ADAPTIVE_RUNTIME_SOURCE")
    if tool_source is None or runtime_source is None:
        raise RuntimeError("public adaptive source constants are missing")
    tool_hash = hashlib.sha256(tool_source.encode("utf-8")).hexdigest()
    runtime_hash = hashlib.sha256(runtime_source.encode("utf-8")).hexdigest()
    if tool_hash != TOOLS_SOURCE_SHA256:
        raise RuntimeError(f"adaptive tools source changed: {tool_hash}")
    if runtime_hash != RUNTIME_SOURCE_SHA256:
        raise RuntimeError(f"adaptive runtime source changed: {runtime_hash}")
    return tool_source, runtime_source


def _activation_source() -> str:
    return (
        _h71_activation_source()
        + "\nfrom pathlib import Path as _AdaptivePath\n"
        + "import arc3_adaptive_runtime as _adaptive_runtime\n"
        + "_ADAPTIVE_TOOLS_SOURCE = _AdaptivePath(\n"
        + '    "/kaggle/arc3_adaptive_tools.py"\n'
        + ").read_text(encoding=\"utf-8\")\n"
        + "try:\n"
        + "    _ADAPTIVE_TOOLKIT_STATUS = _adaptive_runtime.install(\n"
        + "        _ADAPTIVE_TOOLS_SOURCE\n"
        + "    )\n"
        + "except Exception as _adaptive_exc:\n"
        + "    _ADAPTIVE_TOOLKIT_STATUS = {\n"
        + '        "installed": False,\n'
        + '        "reason": f"activation_error: {_adaptive_exc!r}",\n'
        + '        "fail_open": True,\n'
        + "    }\n"
        + 'print(\n'
        + '    "ARC3_ADAPTIVE_TOOLKIT_STATUS",\n'
        + "    _ADAPTIVE_TOOLKIT_STATUS,\n"
        + "    flush=True,\n"
        + ")\n"
    )


def _writefile_cell(path: str, content: str) -> dict[str, Any]:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": lines(f"%%writefile {path}\n{content}"),
    }


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            f"H71 control hash changed: {sha256(CONTROL_NOTEBOOK)}"
        )
    tool_source, runtime_source = _public_sources()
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
        title.replace(marker, "# ARC3 Adaptive Toolkit Composite", 1)
        + (
            "\nThis treatment preserves H71 and adds the Reusable planning "
            "toolkit from the public ARC3 adaptive notebook: component click "
            "geometry, bounded A*/uniform-cost search, BFS routing, exact XOR "
            "toggle solving, observation-indexed model checks, and a verified "
            "executor that stops at the first prediction mismatch. Persistent "
            "JSON notes survive context trimming within the current game. The "
            "installer is fail-open to H71 while dev telemetry records whether "
            "activation succeeded.\n"
        )
    )
    cells[22:22] = [
        _writefile_cell("/kaggle/arc3_adaptive_tools.py", tool_source),
        _writefile_cell(
            "/kaggle/arc3_adaptive_runtime.py",
            runtime_source,
        ),
    ]
    cells[24]["source"] = lines(_activation_source())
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
    original = json.loads(ORIGINAL_CANDIDATE.read_text(encoding="utf-8"))
    tool_source, runtime_source = _public_sources()
    notebook = build_notebook()
    if len(notebook["cells"]) != len(control["cells"]) + 2:
        raise RuntimeError("H81 must add exactly two module cells")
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
        "# ARC3 Adaptive Toolkit Composite\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt`\n"
        f"- Control SHA-256: `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Added: public 31.21 reusable planning/verification toolkit\n"
        "- Added behavior: persistent per-game JSON notes\n"
        "- Added tools: board/scene, BFS route, A*/UCS, XOR toggle, model "
        "check, first-mismatch verified executor\n"
        "- Preserved: original 30.23 memory, harness, gameplay policy, "
        "startup hardening, length retry, dead-reasoning stub, and scoring "
        "prompt\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "Public score observations for the source notebook: v1 `30.58`, "
        "v2 `31.21`, current v3 `28.09`. The toolkit is treated as a "
        "substantive baseline mechanism, not as a stable score guarantee.\n",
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
        "public_source": {
            "kernel": "laimerbotrolenk/lb-score-31-21",
            "notebook": str(PUBLIC_NOTEBOOK),
            "notebook_sha256": PUBLIC_NOTEBOOK_SHA256,
            "tools_source_sha256": TOOLS_SOURCE_SHA256,
            "runtime_source_sha256": RUNTIME_SOURCE_SHA256,
            "scores": {"v1": 30.58, "v2": 31.21, "v3": 28.09},
        },
        "single_treatment": {
            "name": "adaptive_planning_toolkit",
            "module_paths": [
                "/kaggle/arc3_adaptive_tools.py",
                "/kaggle/arc3_adaptive_runtime.py",
            ],
            "activation_cell": 24,
            "tools": [
                "board",
                "scene",
                "route",
                "bounded_search",
                "solve_toggle",
                "check_model",
                "follow_plan",
                "notes",
            ],
            "memory_limit_bytes": 16384,
            "verified_executor_max_actions": 6,
            "fail_open": True,
        },
        "preserved": {
            "scoring_and_pacing_prompt": True,
            "length_retry_patch": True,
            "dead_reasoning_stub": True,
            "startup_hardening": True,
            "summary_disabled": True,
            "adaptive_context_disabled": True,
            "solved_memory_exact": True,
            "scored_memory_byte_exact": (
                _memory_source(notebook) == _memory_source(original)
            ),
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
            "Public toolkit integration and local component verification only. "
            "No remote dev or hidden-score evidence exists for H81."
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
