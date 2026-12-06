"""Build adaptive-floor v1 with an early-level image floor of six."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import lines, sha256, source
from src.build_arc3_memory_v3_adaptive_floor_candidate import (
    _adaptive_activation_source,
)
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    RTX_DOCKER_IMAGE,
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc3_memory_v3_adaptive_floor"
CONTROL_NOTEBOOK = CONTROL_DIR / "arc3_memory_v3_adaptive_floor.ipynb"
CONTROL_NOTEBOOK_SHA256 = (
    "696f82dd71b34a79c4a77317e20ca06f39e13976e7b4e028008bcdc950910c26"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_adaptive_floor_early6"
NOTEBOOK_NAME = "arc3_adaptive_floor_early6.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-memory-v3-adaptive-floor-early6"
KERNEL_TITLE = "ARC3 Memory V3 Adaptive Floor Early6"
EARLY_IMAGE_MODULE = ROOT / "src" / "arc3_adaptive_early_image_floor.py"


def _replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"expected one replacement marker: {before!r}")
    return text.replace(before, after, 1)


def _early_activation_source() -> str:
    text = _adaptive_activation_source()
    text = _replace_once(
        text,
        "import arc3_adaptive_context_budget as _floor_budget\n"
        "import arc3_composite_circuit_breaker as _floor_breaker\n",
        "import arc3_adaptive_context_budget as _floor_budget\n"
        "import arc3_adaptive_early_image_floor as _floor_early_image\n"
        "import arc3_composite_circuit_breaker as _floor_breaker\n",
    )
    text = _replace_once(
        text,
        "try:\n"
        "    _FLOOR_CONFIG = _floor_budget.AdaptiveContextConfig.from_env(\n"
        "        base_budget_tokens=_FLOOR_BASE_BUDGET,\n"
        "    )\n",
        "try:\n"
        "    _FLOOR_EARLY_IMAGE_STATUS = "
        "_floor_early_image.install()\n"
        "except Exception as _floor_early_exc:\n"
        "    _FLOOR_EARLY_IMAGE_STATUS = {\n"
        '        "installed": False,\n'
        '        "reason": f"activation_error: {_floor_early_exc!r}",\n'
        '        "fail_open": True,\n'
        "    }\n"
        "try:\n"
        "    _FLOOR_CONFIG = _floor_budget.AdaptiveContextConfig.from_env(\n"
        "        base_budget_tokens=_FLOOR_BASE_BUDGET,\n"
        "    )\n",
    )
    text = _replace_once(
        text,
        'print("ARC3_ADAPTIVE_CONTEXT_STATUS", _FLOOR_STATUS, flush=True)\n',
        'print("ARC3_ADAPTIVE_CONTEXT_STATUS", _FLOOR_STATUS, flush=True)\n'
        'print(\n'
        '    "ARC3_ADAPTIVE_EARLY6_STATUS",\n'
        "    _FLOOR_EARLY_IMAGE_STATUS,\n"
        "    flush=True,\n"
        ")\n",
    )
    return text


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            "adaptive-floor control hash changed: "
            f"{sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    title = source(cells[0])
    title = _replace_once(
        title,
        "# ARC3 Memory V3 Adaptive Floor",
        "# ARC3 Memory V3 Adaptive Floor Early6",
    )
    title += (
        "\nThis treatment keeps the exact adaptive-floor controller and adds "
        "one guard: during levels 1-3, image scale cannot fall below 6. From "
        "level 4 onward the original image floor of 4 remains available.\n"
    )
    cells[0]["source"] = lines(title)

    activation_index = next(
        index
        for index, cell in enumerate(cells)
        if "_floor_budget.install(" in source(cell)
        and "ARC3_ADAPTIVE_CONTEXT_STATUS" in source(cell)
    )
    early_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": lines(
            "%%writefile /kaggle/arc3_adaptive_early_image_floor.py\n"
            + EARLY_IMAGE_MODULE.read_text(encoding="utf-8")
        ),
    }
    cells.insert(activation_index, early_cell)
    cells[activation_index + 1]["source"] = lines(
        _early_activation_source() + "\n"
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
        raise RuntimeError("early6 must add exactly one cell")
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
        "# ARC3 Memory V3 Adaptive Floor Early6\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `intoxicatinglips/arc3-memory-v3-adaptive-floor` v1\n"
        "- Control notebook SHA-256:\n"
        f"  `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Single treatment: image scale floor `6` through level `3`\n"
        "- From level `4` onward, the original floor `4` remains available\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "Evidence: only three games used image=4 before level 4; two were "
        "regressions and one improved. No observed winner used image=4 before "
        "level 4.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "kernel": "intoxicatinglips/arc3-memory-v3-adaptive-floor",
            "version": 1,
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "early_level_image_floor_6",
            "module_sha256": sha256(EARLY_IMAGE_MODULE),
            "early_levels": [1, 2, 3],
            "early_image_floor": 6,
            "late_image_floor_unchanged": 4,
            "impacted_games": {
                "total": 3,
                "regressions": ["r11l-495a7899", "sc25-635fd71a"],
                "improvement": ["re86-8af5384d"],
                "observed_winners_impacted": 0,
            },
        },
        "preserved": {
            "adaptive_floor_module_exact": True,
            "solved_memory_exact": True,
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
            "Telemetry exposure evidence only. No remote dev or score exists "
            "for the early6 candidate."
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
