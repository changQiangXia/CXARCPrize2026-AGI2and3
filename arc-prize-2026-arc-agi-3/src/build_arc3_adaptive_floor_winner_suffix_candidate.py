"""Build adaptive-floor v1 plus fail-open winner-suffix replay."""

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
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "arc3_adaptive_floor_winner_suffix"
)
NOTEBOOK_NAME = "arc3_adaptive_floor_winner_suffix.ipynb"
KERNEL_ID = (
    "intoxicatinglips/arc3-memory-v3-adaptive-floor-winner-suffix"
)
KERNEL_TITLE = "ARC3 Memory V3 Adaptive Floor Winner Suffix"
WINNER_SUFFIX_MODULE = ROOT / "src" / "arc3_winner_suffix_replay.py"


def _replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"expected one replacement marker: {before!r}")
    return text.replace(before, after, 1)


def _winner_suffix_activation_source() -> str:
    text = _adaptive_activation_source()
    text = _replace_once(
        text,
        "import arc3_adaptive_context_budget as _floor_budget\n"
        "import arc3_composite_circuit_breaker as _floor_breaker\n",
        "import arc3_adaptive_context_budget as _floor_budget\n"
        "import arc3_composite_circuit_breaker as _floor_breaker\n"
        "import arc3_winner_suffix_replay as _floor_winner_suffix\n",
    )
    marker = (
        "print(\n"
        '    "ARC3_ADAPTIVE_FLOOR_BREAKER_STATUS",\n'
        "    _FLOOR_BREAKER_STATUS,\n"
        "    flush=True,\n"
        ")"
    )
    status = (
        marker
        + "\ntry:\n"
        "    import taaf.game_api as _floor_game_api\n"
        "    _FLOOR_WINNER_SUFFIX_STATUS = "
        "_floor_winner_suffix.install(\n"
        "        _floor_game_api,\n"
        "        status_path=_FloorPath(\n"
        '            "/kaggle/working/winner_suffix_replay.jsonl"\n'
        "        ),\n"
        "    )\n"
        "except Exception as _winner_suffix_exc:\n"
        "    _FLOOR_WINNER_SUFFIX_STATUS = {\n"
        '        "installed": False,\n'
        '        "reason": f"activation_error: {_winner_suffix_exc!r}",\n'
        '        "fail_open": True,\n'
        "    }\n"
        "print(\n"
        '    "ARC3_WINNER_SUFFIX_STATUS",\n'
        "    _FLOOR_WINNER_SUFFIX_STATUS,\n"
        "    flush=True,\n"
        ")\n"
    )
    return _replace_once(text, marker, status)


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
        "# ARC3 Memory V3 Adaptive Floor Winner Suffix",
    )
    title += (
        "\nThis treatment keeps the exact adaptive-floor controller and adds "
        "one fail-open post-processing step: after a partial non-winning run, "
        "replay only the final successful attempt of each completed level on "
        "the same scorecard. The arc_agi scorecard keeps the maximum score "
        "across runs, so a failed replay cannot replace the original result.\n"
    )
    cells[0]["source"] = lines(title)
    activation_index = next(
        index
        for index, cell in enumerate(cells)
        if "_floor_budget.install(" in source(cell)
        and "ARC3_ADAPTIVE_CONTEXT_STATUS" in source(cell)
    )
    module_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": lines(
            "%%writefile /kaggle/arc3_winner_suffix_replay.py\n"
            + WINNER_SUFFIX_MODULE.read_text(encoding="utf-8")
        ),
    }
    cells.insert(activation_index, module_cell)
    cells[activation_index + 1]["source"] = lines(
        _winner_suffix_activation_source() + "\n"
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
        raise RuntimeError("winner suffix must add exactly one cell")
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
        "# ARC3 Memory V3 Adaptive Floor Winner Suffix\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `intoxicatinglips/arc3-memory-v3-adaptive-floor` v1\n"
        "- Control notebook SHA-256:\n"
        f"  `{CONTROL_NOTEBOOK_SHA256}`\n"
        "- Treatment: fail-open exact replay of per-level successful suffixes\n"
        "- Original run remains authoritative through scorecard max aggregation\n"
        "- Replay only non-winning games with RESET and fewer replay actions\n"
        "- Replay action cap: 5000\n"
        "- REJECTED: competition mode permits only one run per game ID; the\n"
        "  second run's RESET returns HTTP 400, so this is offline-only\n"
        "  research and is not eligible for scoring integration\n"
        "- No push, remote dev, or competition submission is authorized\n\n"
        "Public-engine audit: adaptive v1 gained 17.98 summed points, control "
        "gained 8.89, and a third historical run gained 0.57; all replays "
        "matched recorded transitions exactly.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "status": "rejected_not_competition_eligible",
        "eligible_to_integrate": False,
        "rejection_reason": (
            "Competition mode permits one scorecard run per game ID. A second "
            "make() returns an environment, but RESET returns HTTP 400 and "
            "the scorecard retains one run."
        ),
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
            "name": "winner_suffix_replay",
            "module_sha256": sha256(WINNER_SUFFIX_MODULE),
            "status_path": "/kaggle/working/winner_suffix_replay.jsonl",
            "scorecard_aggregation": "max(run.score)",
            "max_replay_actions": 5_000,
            "skip_completed_games": True,
            "requires_reset": True,
            "fail_open": True,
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
            "Rejected for scoring: offline engines support repeated game IDs, "
            "but competition mode rejects the second run."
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
