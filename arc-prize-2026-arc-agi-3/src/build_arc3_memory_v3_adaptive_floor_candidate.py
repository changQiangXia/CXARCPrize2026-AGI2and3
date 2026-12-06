"""Build original memory-v3 + startup + adaptive context/image budget only."""

from __future__ import annotations

import argparse
import copy
import hashlib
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
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc3_memory_v3_startup_hardened"
CONTROL_NOTEBOOK = CONTROL_DIR / "arc3_memory_v3_startup_hardened.ipynb"
CONTROL_NOTEBOOK_SHA256 = (
    "fb16f76667f120f566e6419095739a24156989d22e465e7f68fd41721a73e5e1"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_memory_v3_adaptive_floor"
NOTEBOOK_NAME = "arc3_memory_v3_adaptive_floor.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-memory-v3-adaptive-floor"
KERNEL_TITLE = "ARC3 Memory V3 Adaptive Floor"
ADAPTIVE_MODULE = ROOT / "src" / "arc3_adaptive_context_budget.py"
CIRCUIT_MODULE = ROOT / "src" / "arc3_composite_circuit_breaker.py"


def _source(cell: dict[str, Any]) -> str:
    return source(cell)


def _find_unique(cells: list[dict[str, Any]], predicate) -> int:
    matches = [
        index for index, cell in enumerate(cells) if predicate(_source(cell))
    ]
    if len(matches) != 1:
        raise RuntimeError(f"expected one match, found {len(matches)}")
    return matches[0]


def _replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"expected one replacement marker: {before!r}")
    return text.replace(before, after, 1)


def _adaptive_activation_source() -> str:
    return r'''
# Install only the bounded per-agent context/image controller.
import json as _floor_json
import os as _floor_os
import sys as _floor_sys
from pathlib import Path as _FloorPath

_floor_os.environ.update({
    "ARC3_ADAPTIVE_CONTEXT_BUDGET": "1",
    "ARC3_ADAPTIVE_CONTEXT_MIN_TOKENS": "65536",
    "ARC3_ADAPTIVE_CONTEXT_MAX_TOKENS": "118272",
    "ARC3_ADAPTIVE_CONTEXT_INITIAL_TOKENS": "106496",
    "ARC3_ADAPTIVE_CONTEXT_STEP_TOKENS": "8192",
    "ARC3_ADAPTIVE_DRAIN_MIN_TOKENS": "24576",
    "ARC3_ADAPTIVE_DRAIN_MAX_TOKENS": "58368",
    "ARC3_ADAPTIVE_DRAIN_RATIO": "0.49",
    "ARC3_ADAPTIVE_CONTEXT_ADJUST_TURNS": "2",
    "ARC3_ADAPTIVE_CACHE_HIT_LOW": "0.50",
    "ARC3_ADAPTIVE_CACHE_HIT_HEALTHY": "0.70",
    "ARC3_ADAPTIVE_CONTEXT_PROGRESS_TOKEN_HORIZON": "220000",
    "ARC3_ADAPTIVE_CONTEXT_PROGRESS_TURN_HORIZON": "8",
    "ARC3_ADAPTIVE_IMAGE_MIN_SCALE": "4",
    "ARC3_ADAPTIVE_IMAGE_MAX_SCALE": "10",
    "ARC3_ADAPTIVE_IMAGE_INITIAL_SCALE": "10",
    "ARC3_ADAPTIVE_IMAGE_SHARE_HIGH": "0.17",
    "ARC3_ADAPTIVE_IMAGE_SHARE_LOW": "0.10",
    "ARC3_ADAPTIVE_IMAGE_HIGH_SHARE_TURNS": "2",
    "ARC3_ADAPTIVE_IMAGE_DOWNGRADES_PER_LEVEL": "2",
    "ARC3_ADAPTIVE_IMAGE_RESTORE_COOLDOWN_TURNS": "4",
    "ARC3_ADAPTIVE_MAX_BUDGET_CHANGES_PER_LEVEL": "8",
    "ARC3_CALIBRATE_TEXT_TOKENS": "1",
    "ARC3_IMAGE_TOKEN_ESTIMATE": "1",
})

_floor_sys.path.insert(0, "/kaggle")
import arc3_adaptive_context_budget as _floor_budget
import arc3_composite_circuit_breaker as _floor_breaker
import inference.agent.tool_agent as _floor_tool_agent
from inference.agent import vision_context as _floor_vision

_FLOOR_STATUS_PATH = _FloorPath(
    "/kaggle/working/adaptive_context_budget_status.json"
)
_FLOOR_TELEMETRY_DIR = _FloorPath(
    "/kaggle/working/adaptive_context_budget"
)
_FLOOR_BASE_BUDGET = max(
    1024,
    int(_floor_os.environ.get("LOCAL_ANALYZER_CONTEXT_WINDOW", 131072))
    - int(_floor_os.environ.get("LOCAL_ANALYZER_MAX_OUTPUT", 12288))
    - 512,
)
try:
    _FLOOR_CONFIG = _floor_budget.AdaptiveContextConfig.from_env(
        base_budget_tokens=_FLOOR_BASE_BUDGET,
    )
    _FLOOR_STATUS = _floor_budget.install(
        _floor_tool_agent.ToolAgent,
        _floor_vision,
        base_budget_tokens=_FLOOR_BASE_BUDGET,
        telemetry_dir=_FLOOR_TELEMETRY_DIR,
        status_path=_FLOOR_STATUS_PATH,
        config=_FLOOR_CONFIG,
        tool_agent_module=_floor_tool_agent,
        split_image_tokens=getattr(
            _floor_tool_agent,
            "_split_messages_for_estimate",
            None,
        ),
    )
except Exception as _floor_exc:
    _FLOOR_STATUS = {
        "installed": False,
        "enabled": True,
        "reason": f"activation_error: {_floor_exc!r}",
        "fail_open": True,
    }
try:
    _FLOOR_STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
    _FLOOR_STATUS_PATH.write_text(
        _floor_json.dumps(_FLOOR_STATUS, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
except Exception:
    pass
print("ARC3_ADAPTIVE_CONTEXT_STATUS", _FLOOR_STATUS, flush=True)

_FLOOR_BREAKER_STATUS = _floor_breaker.install(
    _floor_tool_agent.ToolAgent,
    _CB_BASE_METHODS,
    status_path=_FloorPath(
        "/kaggle/working/adaptive_floor_circuit_breaker_status.json"
    ),
)
print(
    "ARC3_ADAPTIVE_FLOOR_BREAKER_STATUS",
    _FLOOR_BREAKER_STATUS,
    flush=True,
)
'''.strip()


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            "startup-hardened control hash changed: "
            f"{sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    title = _source(cells[0])
    title = _replace_once(
        title,
        "# ARC3 Memory V3 Startup Hardened",
        "# ARC3 Memory V3 Adaptive Floor",
    )
    title += (
        "\nThis treatment adds only a bounded per-agent adaptive context/"
        "image/drain controller to the exact startup-hardened memory-v3 "
        "control. No top3 prior, evidence loop, episodic memory, staged retry, "
        "no-op guard, runtime/phase guard, tool-risk control, or other "
        "gameplay mechanism is enabled.\n"
    )
    cells[0]["source"] = lines(title)

    memory_index = _find_unique(
        cells,
        lambda text: "SOLVED_LEVEL_MEMORY_STATUS" in text
        and "install_solved_level_memory(" in text,
    )
    insertions = [
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(
                "%%writefile /kaggle/arc3_composite_circuit_breaker.py\n"
                + CIRCUIT_MODULE.read_text(encoding="utf-8")
            ),
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(
                "# Capture exact original memory-v3 methods for fallback.\n"
                "import sys as _floor_capture_sys\n"
                '_floor_capture_sys.path.insert(0, "/kaggle")\n'
                "import arc3_composite_circuit_breaker as _floor_capture_breaker\n"
                "import inference.agent.tool_agent as _floor_capture_agent\n"
                "_CB_BASE_METHODS = _floor_capture_breaker.capture_methods(\n"
                "    _floor_capture_agent.ToolAgent\n"
                ")\n"
                'print("FLOOR_CAPTURED_METHODS", sorted(_CB_BASE_METHODS), '
                "flush=True)\n"
            ),
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(
                "%%writefile /kaggle/arc3_adaptive_context_budget.py\n"
                + ADAPTIVE_MODULE.read_text(encoding="utf-8")
            ),
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(_adaptive_activation_source() + "\n"),
        },
    ]
    for offset, cell in enumerate(insertions, start=1):
        cells.insert(memory_index + offset, cell)
    notebook["cells"] = cells
    metadata = notebook.setdefault("metadata", {}).setdefault("kaggle", {})
    metadata["isGpuEnabled"] = True
    metadata["isInternetEnabled"] = False
    metadata["accelerator"] = "nvidiaRtxPro6000"
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(
        (CONTROL_DIR / "kernel-metadata.json").read_text(encoding="utf-8")
    )
    metadata["id"] = KERNEL_ID
    metadata["title"] = KERNEL_TITLE
    metadata["code_file"] = NOTEBOOK_NAME
    metadata["docker_image"] = RTX_DOCKER_IMAGE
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

    control_notebook = json.loads(
        CONTROL_NOTEBOOK.read_text(encoding="utf-8")
    )
    notebook = build_notebook()
    if len(notebook["cells"]) != len(control_notebook["cells"]) + 4:
        raise RuntimeError("adaptive floor must add exactly four cells")
    if _memory_source(notebook) != _memory_source(control_notebook):
        raise RuntimeError("solved-memory module changed")
    if _policy_spans(notebook) != _policy_spans(control_notebook):
        raise RuntimeError("gameplay policy spans changed")
    if _extract_uncompressed_writefile_hash(
        notebook,
        "/kaggle/harness-changes.patch",
    ) != _extract_uncompressed_writefile_hash(
        control_notebook,
        "/kaggle/harness-changes.patch",
    ):
        raise RuntimeError("harness patch changed")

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
        "# ARC3 Memory V3 Adaptive Floor\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `intoxicatinglips/arc3-memory-v3-startup-hardened`\n"
        "- Original gameplay base: memory-v3, public `30.23`\n"
        "- Single treatment: bounded adaptive context/image/drain controller\n"
        "- No top3, evidence loop, episodic memory, retry, no-op guard, "
        "runtime/phase guard, tool-risk control, or learned model\n"
        "- Circuit breaker restores exact captured memory-v3 methods\n\n"
        "No remote run or competition submission is authorized.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "kernel": "intoxicatinglips/arc3-memory-v3-startup-hardened",
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "base": {
            "memory_v3_submission_ref": "57567132",
            "memory_v3_public_score": 30.23,
            "memory_module_sha256": hashlib.sha256(
                _memory_source(notebook).encode("utf-8")
            ).hexdigest(),
            "harness_patch_sha256": _extract_uncompressed_writefile_hash(
                notebook,
                "/kaggle/harness-changes.patch",
            ),
        },
        "single_treatment": {
            "name": "adaptive_context_image_drain",
            "module_sha256": sha256(ADAPTIVE_MODULE),
            "budget_tokens": [65_536, 118_272],
            "initial_budget_tokens": 106_496,
            "image_scale": [4, 10],
            "drain_tokens": [24_576, 58_368],
            "hard_action_stop": False,
            "hard_token_stop": False,
        },
        "preserved": {
            "solved_memory_exact": True,
            "harness_patch_exact": True,
            "gameplay_policy_spans_exact": True,
            "startup_hardening_inherited": True,
        },
        "circuit_breaker": {
            "captured_methods": "exact memory-v3 before adaptive install",
            "fallback_target": "memory-v3 plus inherited startup hardening",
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
            "Original memory-v3 plus startup hardening and adaptive context/"
            "image budget only. No remote score exists."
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
