"""Build exact23 AGI Boys v83 plus startup-only reliability patches."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import nbformat

from src.build_arc3_composite_candidate import lines, source
from src.build_arc3_agi_boys_exact23_candidate import (
    OUTPUT_DIR as CONTROL_DIR,
    NOTEBOOK_NAME as CONTROL_NAME,
    _sanitized_notebook,
)
from src.build_arc3_memory_candidate import _harden_launcher


ROOT = Path(__file__).resolve().parents[1]
CONTROL_NOTEBOOK = CONTROL_DIR / CONTROL_NAME
CONTROL_SHA256 = (
    "b9d357bbda90da8190d4bb778b352db0d40334b816ffcd0f2a1de561775c78a9"
)
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "arc3_agi_boys_v83_exact23_startup_safe"
)
NOTEBOOK_NAME = "arc3_agi_boys_v83_exact23_startup_safe.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-agi-boys-v83-startup-safe"
KERNEL_TITLE = "ARC3 AGI Boys v83 Startup Safe"
METADATA_TEMPLATE = CONTROL_DIR / "kernel-metadata.json"
SETUP_ANCHORS = (
    (
        "SERVER_STARTUP_TIMEOUT = 12 * 60",
        "SERVER_STARTUP_TIMEOUT = int("
        "os.getenv(\"ARC3_SERVER_STARTUP_TIMEOUT_S\", \"3300\"))",
    ),
    (
        "os.environ['ARC3_HTTP_RETRY_INITIAL_SECONDS'] = '900'",
        "os.environ['ARC3_HTTP_RETRY_INITIAL_SECONDS'] = '3300'",
    ),
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(
            f"expected one anchor, found {text.count(before)}: {before[:80]}"
        )
    return text.replace(before, after, 1)


def _benchmark_reliability_prefix() -> str:
    return """
# GW: retry one failed live start RESET before it can close the shared
# scorecard. This branch is submission-only and never runs in offline dev.
import arc_agi

GW_ATTEMPTS = 4
GW_PAUSE_SECONDS = 5.0
_gw_original_make = (
    getattr(arc_agi.Arcade, "_gw_original_make", None)
    or arc_agi.Arcade.make
)

def _gw_make_with_retry(self, game_id, *args, **kwargs):
    env = None
    for attempt in range(1, GW_ATTEMPTS + 1):
        if env is None:
            env = _gw_original_make(self, game_id, *args, **kwargs)
        elif getattr(env, "observation_space", None) is None:
            env.reset()
        if (
            env is not None
            and getattr(env, "observation_space", None) is not None
        ):
            if attempt > 1:
                print(
                    f"[GW] {game_id}: start RESET succeeded on "
                    f"attempt {attempt}",
                    flush=True,
                )
            return env
        print(
            f"[GW] {game_id}: start RESET failed "
            f"(attempt {attempt}/{GW_ATTEMPTS})",
            flush=True,
        )
        if attempt < GW_ATTEMPTS:
            time.sleep(GW_PAUSE_SECONDS)
    return env

if __name__ == "__main__":
    arc_agi.Arcade._gw_original_make = _gw_original_make
    arc_agi.Arcade.make = _gw_make_with_retry
    print(
        f"[GW] start retry installed: attempts={GW_ATTEMPTS}, "
        f"pause={GW_PAUSE_SECONDS:.0f}s",
        flush=True,
    )
"""


def _patched_benchmark(text: str) -> str:
    marker = "print('Starting benchmark...')\n"
    text = _replace_once(
        text,
        marker,
        marker + _benchmark_reliability_prefix(),
    )
    text = _replace_once(
        text,
        "def _wait_for_gateway(base_url: str, timeout_s: float = 600.0)",
        "def _wait_for_gateway(base_url: str, timeout_s: float = 3600.0)",
    )
    old_games = "    bm.games = _competition_games()\n"
    new_games = """    _latest_end = NOTEBOOK_START_EPOCH + (12 + 532) * 60
    if bm.solver.max_runtime_s_per_game is not None:
        bm.solver.max_runtime_s_per_game = min(
            bm.solver.max_runtime_s_per_game,
            max(600.0, _latest_end - time.time()),
        )
    for _gw_attempt in range(1, 6):
        try:
            bm.games = _competition_games()
            break
        except Exception as _gw_exc:
            print(
                f"[GW] competition game list failed "
                f"({_gw_attempt}/5): {type(_gw_exc).__name__}: {_gw_exc}",
                flush=True,
            )
            if _gw_attempt == 5:
                raise
            time.sleep(10)
"""
    return _replace_once(text, old_games, new_games)


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_SHA256:
        raise RuntimeError("exact23 control hash changed")
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    notebook = copy.deepcopy(control)
    setup = source(notebook["cells"][4])
    for before, after in SETUP_ANCHORS:
        setup = _replace_once(setup, before, after)
    notebook["cells"][4]["source"] = lines(setup)
    launcher = source(notebook["cells"][12])
    notebook["cells"][12]["source"] = lines(_harden_launcher(launcher))
    benchmark = source(notebook["cells"][20])
    notebook["cells"][20]["source"] = lines(
        _patched_benchmark(benchmark)
    )
    if len(notebook["cells"]) != 23:
        raise RuntimeError("startup-safe control must retain 23 cells")
    nbformat.validate(nbformat.from_dict(notebook))
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(
        METADATA_TEMPLATE.read_text(encoding="utf-8")
    )
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "is_private": True,
            "enable_internet": False,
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
    changed = [
        index
        for index, (left, right) in enumerate(
            zip(control["cells"], notebook["cells"])
        )
        if source(left) != source(right)
    ]
    if changed != [4, 12, 20]:
        raise RuntimeError(f"unexpected changed cells: {changed}")
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(notebook, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    readme_path.write_text(
        f"# {KERNEL_TITLE}\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        f"- Exact23 control: `{CONTROL_DIR.name}`\n"
        f"- Control SHA-256: `{CONTROL_SHA256}`\n"
        "- Public lineage: AGI Boys v83, historical public `35.35`\n"
        "- Changed cells: `4`, `12`, and `20` only\n"
        "- Increase model startup/HTTP grace from `720/900s` to `3300s`\n"
        "- Isolate Kaggle system `sitecustomize` from the serving venv\n"
        "- Replace bundled `libcuda` stubs with the non-empty host driver\n"
        "- Include host NVIDIA/GLVND library paths in the serving runtime\n"
        "- Increase gateway wait from `600s` to `3600s`\n"
        "- Retry game-list collection five times\n"
        "- Retry a failed live start RESET up to four times\n"
        "- Trim per-game runtime against the original submission deadline\n\n"
        "No model, prompt, scheduler formula, memory, vision, action policy, or "
        "harness logic is changed. No push, dev, or scoring submission is "
        "authorized.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": "2026-10-31T08:00:00Z",
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "role": "startup_reliability_treatment",
        "control": {
            "kernel": "intoxicatinglips/arc3-agi-boys-v83-exact23",
            "notebook_sha256": CONTROL_SHA256,
            "cells": 23,
        },
        "public_lineage": {
            "kernel": "romantamrazov/the-agi-boys-i-am-better",
            "version": 83,
            "historical_public_score": 35.35,
        },
        "single_treatment": {
            "name": "startup_reliability_only",
            "changed_cell_indices": [4, 12, 20],
            "server_startup_timeout_seconds": 3300,
            "http_retry_initial_seconds": 3300,
            "serving_gpu_sitecustomize_isolation": True,
            "serving_host_libcuda_replacement": True,
            "serving_host_glvnd_library_paths": True,
            "gateway_wait_seconds": 3600,
            "game_list_attempts": 5,
            "start_reset_attempts": 4,
        },
        "preserved": {
            "cell_count": 23,
            "harness_patch_exact": True,
            "model_exact": True,
            "prompt_exact": True,
            "vision_exact": True,
            "scheduler_exact": True,
            "memory_exact": True,
            "guards_exact": True,
            "gameplay_policy_exact": True,
        },
        "promotion_status": "held_startup_reliability_treatment",
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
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
        "claim_boundary": (
            "Startup reliability only. It changes no healthy-path gameplay "
            "logic, but it has no remote admission or hidden-score evidence."
        ),
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    manifest = build(args.output, force=args.force)
    print(
        json.dumps(
            {
                "candidate": manifest["candidate"],
                "kernel_id": manifest["kernel_id"],
                "notebook_sha256": manifest["files"]["notebook"]["sha256"],
                "changed_cells": manifest["single_treatment"][
                    "changed_cell_indices"
                ],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
