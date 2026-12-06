"""Build H66: pure summary/current stack on startup-hardened memory-v3."""

from __future__ import annotations

import argparse
import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_adaptive_floor_structured_summary_candidate import (
    HANDOFF_SUMMARY_PROMPT_PREFIX,
)
from src.build_arc3_composite_candidate import lines, sha256, source
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    RTX_DOCKER_IMAGE,
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc3_summary_current_safe"
CONTROL_NOTEBOOK = CONTROL_DIR / "arc3_summary_current_safe.ipynb"
CONTROL_NOTEBOOK_SHA256 = (
    "0586936636b1690765947aa885bd2417ad1c3466b74f90b96e89822699019709"
)
BASE_DIR = ROOT / "kaggle_kernels" / "arc3_memory_v3_startup_hardened"
BASE_NOTEBOOK = BASE_DIR / "arc3_memory_v3_startup_hardened.ipynb"
BASE_NOTEBOOK_SHA256 = (
    "fb16f76667f120f566e6419095739a24156989d22e465e7f68fd41721a73e5e1"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_pure_summary_current"
NOTEBOOK_NAME = "arc3_pure_summary_current.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-memory-v3-pure-summary-current"
KERNEL_TITLE = "ARC3 Memory V3 Pure Summary Current"


def _activation_source() -> str:
    return (
        "# Activate only the summary/current stack on startup-hardened "
        "memory-v3.\n"
        "import os as _pure_summary_os\n\n"
        "_pure_summary_os.environ.update({\n"
        '    "ARC3_CALIBRATE_TEXT_TOKENS": "1",\n'
        '    "ARC3_IMAGE_TOKEN_ESTIMATE": "1",\n'
        '    "ARC3_STUB_DEAD_REASONING": "1",\n'
        '    "ARC3_SUMMARY_INTERVAL_TOKENS": "8192",\n'
        '    "ARC3_SUMMARY_TURN_CONTEXT": "1",\n'
        '    "ARC3_DRAIN_STOP_AT_SUMMARIES": "1",\n'
        '    "ARC3_SUMMARY_REPLACES_HISTORY": "1",\n'
        '    "ARC3_SUMMARY_ENABLE_THINKING": "0",\n'
        '    "ARC3_SUMMARY_MAX_GEN": "12288",\n'
        '    "ARC3_SUMMARY_PROMPT_PREFIX": '
        + repr(HANDOFF_SUMMARY_PROMPT_PREFIX)
        + ",\n"
        "})\n\n"
        "print(\n"
        '    "ARC3_PURE_SUMMARY_STATUS",\n'
        "    {\n"
        '        "adaptive_context": False,\n'
        '        "handoff_prompt": True,\n'
        '        "current_normalizer": True,\n'
        '        "summary_replaces_history": True,\n'
        '        "summary_interval_tokens": 8192,\n'
        "    },\n"
        "    flush=True,\n"
        ")\n"
    )


def _remove_cells(cells: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[int]]:
    markers = (
        "%%writefile /kaggle/arc3_composite_circuit_breaker.py\n",
        "# Capture exact original memory-v3 methods for fallback.",
        "%%writefile /kaggle/arc3_adaptive_context_budget.py\n",
        "ARC3_DEADAPTED_SUMMARY_STATUS",
    )
    indexes = []
    for marker in markers:
        matches = [
            index
            for index, cell in enumerate(cells)
            if marker in source(cell)
        ]
        if len(matches) != 1:
            raise RuntimeError(f"expected one cell containing {marker!r}")
        indexes.append(matches[0])
    if indexes != list(range(min(indexes), max(indexes) + 1)):
        raise RuntimeError(f"adaptive cells are not contiguous: {indexes}")
    start = min(indexes)
    end = max(indexes) + 1
    return cells[:start] + cells[end:], indexes


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            "de-adapted control hash changed: "
            f"{sha256(CONTROL_NOTEBOOK)}"
        )
    if sha256(BASE_NOTEBOOK) != BASE_NOTEBOOK_SHA256:
        raise RuntimeError(
            "startup-hardened base hash changed: "
            f"{sha256(BASE_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    cells, removed_indexes = _remove_cells(cells)
    insert_index = min(removed_indexes)
    cells.insert(
        insert_index,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(_activation_source()),
        },
    )
    title = source(cells[0])
    marker = "# ARC3 Memory V3 Summary Current Safe"
    if title.count(marker) != 1:
        raise RuntimeError("expected one H65 title marker")
    cells[0]["source"] = lines(
        title.replace(
            marker,
            "# ARC3 Memory V3 Pure Summary Current",
            1,
        )
        + (
            "\nThis candidate removes the adaptive module, adaptive install "
            "cell, and adaptive circuit breaker entirely. It adds only the "
            "H57 length patch, H63 summary prompt patch, H64 CURRENT patch, "
            "and a pure summary env activation cell on startup-hardened "
            "memory-v3.\n"
        )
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


def _assert_base_cells_preserved(
    notebook: dict[str, Any],
) -> list[int]:
    base = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    base_sources = [source(cell) for cell in base["cells"]]
    candidate_sources = [source(cell) for cell in notebook["cells"]]
    extras = []
    base_index = 1
    for index, text in enumerate(candidate_sources):
        if index == 0:
            continue
        if base_index < len(base_sources) and text == base_sources[base_index]:
            base_index += 1
        else:
            extras.append(index)
    if base_index != len(base_sources):
        raise RuntimeError(
            f"startup-hardened base cells were not all preserved: {base_index}"
        )
    if len(extras) != 4:
        raise RuntimeError(f"expected four pure-summary extras: {extras}")
    return extras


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
    extras = _assert_base_cells_preserved(notebook)
    if len(notebook["cells"]) != len(control["cells"]) - 3:
        raise RuntimeError("pure summary must remove three adaptive cell surfaces")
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
        "# ARC3 Memory V3 Pure Summary Current\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Base:\n"
        "  `intoxicatinglips/arc3-memory-v3-startup-hardened`\n"
        f"- Base notebook SHA-256: `{BASE_NOTEBOOK_SHA256}`\n"
        "- Adaptive module, install cell, and circuit breaker removed entirely\n"
        "- Added only summary/CURRENT source patches and one env activation cell\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "This replaces H65 for promotion. H65 remains an intermediate ablation "
        "that disabled the adaptive controller while retaining its dead code "
        "surfaces.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "source_control": {
            "kernel": "intoxicatinglips/arc3-memory-v3-summary-current-safe",
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "policy_base": {
            "kernel": "intoxicatinglips/arc3-memory-v3-startup-hardened",
            "notebook_sha256": BASE_NOTEBOOK_SHA256,
        },
        "change": {
            "name": "pure_summary_current_stack",
            "adaptive_module_cells_removed": True,
            "circuit_breaker_cells_removed": True,
            "added_extra_cell_indexes": extras,
            "env": {
                "ARC3_SUMMARY_INTERVAL_TOKENS": "8192",
                "ARC3_SUMMARY_TURN_CONTEXT": "1",
                "ARC3_DRAIN_STOP_AT_SUMMARIES": "1",
                "ARC3_SUMMARY_REPLACES_HISTORY": "1",
                "ARC3_SUMMARY_ENABLE_THINKING": "0",
                "ARC3_SUMMARY_MAX_GEN": "12288",
                "ARC3_STUB_DEAD_REASONING": "1",
            },
        },
        "preserved": {
            "startup_hardening": True,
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
            "Pure de-adapted summary/current candidate only. No remote dev or "
            "score exists."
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
                "added_extra_cell_indexes": manifest["change"][
                    "added_extra_cell_indexes"
                ],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
