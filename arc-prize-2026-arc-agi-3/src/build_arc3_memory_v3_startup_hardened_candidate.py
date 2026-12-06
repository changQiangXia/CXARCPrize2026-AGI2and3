"""Build original memory-v3 plus startup-only hardening."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import lines, sha256, source
from src.build_arc3_evidence_loop_candidate import (
    _configure_runtime_resilience,
    _install_scoring_startup_hardening,
    _install_startup_keepalive,
)
from src.build_arc3_memory_candidate import (
    BASE_SHA256,
    HARNESS_PATCH,
    MEMORY_MODULE,
    RTX_DOCKER_IMAGE,
    build_metadata as build_base_metadata,
    build_notebook as build_base_notebook,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_memory_v3_startup_hardened"
NOTEBOOK_NAME = "arc3_memory_v3_startup_hardened.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-memory-v3-startup-hardened"
KERNEL_TITLE = "ARC3 Memory V3 Startup Hardened"
ORIGINAL_CANDIDATE = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_memory"
    / "candidate_duck_memory.ipynb"
)
ORIGINAL_NOTEBOOK_SHA256 = (
    "7aec70b7e32ba81d1cd69c85f3facad8ab158676b79fe1e034f487aa4b7f0faf"
)
ORIGINAL_SCORE = 30.23
ORIGINAL_SUBMISSION_REF = "57567132"


def _cell_sources(notebook: dict[str, Any]) -> list[str]:
    return [source(cell) for cell in notebook.get("cells", [])]


def _setup_policy_span(text: str) -> str:
    start = text.find("setup_env = {")
    end = text.find(
        "os.environ.update({k: str(v) for k,v in setup_env.items()})",
        start,
    )
    if start < 0 or end < 0 or end <= start:
        raise RuntimeError("cannot locate setup_env policy span")
    return text[start:end]


def _policy_spans(notebook: dict[str, Any]) -> dict[str, str]:
    spans = {}
    for index, text in enumerate(_cell_sources(notebook)):
        if "setup_env = {" in text:
            spans["setup_env"] = _setup_policy_span(text)
        if "USE_PRIORITY_SCHEDULING" in text and "setup_env.update" in text:
            start = text.find("if USE_PRIORITY_SCHEDULING:")
            end = text.find(
                "os.environ.update({k: str(v) for k,v in setup_env.items()})",
                start,
            )
            if start >= 0 and end > start:
                spans["scheduler_env"] = text[start:end]
    return spans


def _memory_source(notebook: dict[str, Any]) -> str:
    marker = "%%writefile /kaggle/arc3_solved_level_memory.py\n"
    matches = [
        text[len(marker) :]
        for text in _cell_sources(notebook)
        if text.startswith(marker)
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one solved-memory writefile cell, found {len(matches)}"
        )
    return matches[0]


def build_notebook() -> dict[str, Any]:
    if sha256(ORIGINAL_CANDIDATE) != ORIGINAL_NOTEBOOK_SHA256:
        raise RuntimeError(
            "original scored memory-v3 notebook hash changed: "
            f"{sha256(ORIGINAL_CANDIDATE)}"
        )
    notebook = json.loads(ORIGINAL_CANDIDATE.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    _configure_runtime_resilience(cells)
    _install_startup_keepalive(cells)
    _install_scoring_startup_hardening(cells)
    cells.insert(
        0,
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": lines(
                "# ARC3 Memory V3 Startup Hardened\n\n"
                "This candidate is byte-equivalent to the scored memory-v3 "
                "notebook in its original harness patch, solved-memory module, "
                "model, prompts, ten-stream scheduler, vision settings, guards, "
                "and gameplay configuration. The only behavioral changes are "
                "execution-lifecycle protections: startup preflight, earlier "
                "model page-cache warming, longer analyzer grace, warmup "
                "RESET/retry, health-aware keepalive, gateway/list retries, and "
                "start-RESET retries.\n\n"
                "No adaptive context, evidence loop, episodic memory, top3 "
                "prior, staged retry, no-op guard, learned model, or additional "
                "gameplay policy is enabled.\n"
            ),
        },
    )
    notebook["cells"] = cells
    metadata = notebook.setdefault("metadata", {}).setdefault("kaggle", {})
    metadata["isGpuEnabled"] = True
    metadata["isInternetEnabled"] = False
    metadata["accelerator"] = "nvidiaRtxPro6000"
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = build_base_metadata()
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

    original_notebook = json.loads(ORIGINAL_CANDIDATE.read_text(encoding="utf-8"))
    notebook = build_notebook()
    original_sources = _cell_sources(original_notebook)
    candidate_sources = _cell_sources(notebook)
    if len(candidate_sources) != len(original_sources) + 1:
        raise RuntimeError("startup candidate must add exactly one title cell")
    shifted_diffs = [
        original_index
        for original_index, original in enumerate(original_sources)
        if candidate_sources[original_index + 1] != original
    ]
    allowed_original_diffs = {5, 7, 14, 18, 23}
    disallowed_diffs = sorted(set(shifted_diffs) - allowed_original_diffs)
    if disallowed_diffs:
        raise RuntimeError(
            f"startup candidate changed non-lifecycle cells: {disallowed_diffs}"
        )

    original_memory = _memory_source(original_notebook)
    candidate_memory = _memory_source(notebook)
    if original_memory != candidate_memory:
        raise RuntimeError("solved-memory module changed")
    original_policy = _policy_spans(original_notebook)
    candidate_policy = _policy_spans(notebook)
    if original_policy != candidate_policy:
        raise RuntimeError("gameplay policy environment changed")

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
        "# ARC3 Memory V3 Startup Hardened\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        f"- Original scored kernel: `intoxicatinglips/"
        "arc3-franzen-memory-candidate` version 3\n"
        f"- Original public score: `{ORIGINAL_SCORE}`\n"
        f"- Original submission: `{ORIGINAL_SUBMISSION_REF}`\n"
        f"- Original notebook SHA-256: `{ORIGINAL_NOTEBOOK_SHA256}`\n"
        "- Original solved-memory module and gameplay policy are unchanged\n"
        "- Startup-only changes: preflight, precache scheduling, warmup/keepalive, "
        "gateway/list retry, start-RESET retry\n\n"
        "No remote run or competition submission is authorized.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "base": {
            "kernel": "intoxicatinglips/arc3-franzen-memory-candidate",
            "version": 3,
            "submission_ref": ORIGINAL_SUBMISSION_REF,
            "public_score": ORIGINAL_SCORE,
            "notebook_sha256": ORIGINAL_NOTEBOOK_SHA256,
            "franzen_source_sha256": BASE_SHA256,
            "memory_module_sha256": hashlib.sha256(
                candidate_memory.encode("utf-8")
            ).hexdigest(),
            "harness_patch_sha256": _extract_uncompressed_writefile_hash(
                notebook,
                "/kaggle/harness-changes.patch",
            ),
        },
        "change_contract": {
            "title_cell_added": True,
            "original_cells_changed": shifted_diffs,
            "allowed_original_cells_changed": sorted(allowed_original_diffs),
            "disallowed_cells_changed": disallowed_diffs,
            "solved_memory_exact": original_memory == candidate_memory,
            "gameplay_policy_exact": original_policy == candidate_policy,
            "policy_spans": sorted(original_policy),
        },
        "startup_hardening": {
            "startup_preflight": True,
            "model_precache": "delay=0, threads=12, single start",
            "analyzer_initial_grace_seconds": 3300,
            "server_startup_timeout_seconds": 3300,
            "warmup_reset_attempts": 3,
            "keepalive_reset_seconds": 540,
            "gateway_wait_seconds": 3600,
            "game_list_attempts": 5,
            "start_reset_attempts": 4,
            "docker_image": RTX_DOCKER_IMAGE,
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
            "Original memory-v3 gameplay policy plus startup hardening only. "
            "No remote run or score exists for this exact hardened artifact."
        ),
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def _extract_uncompressed_writefile_hash(
    notebook: dict[str, Any],
    target: str,
) -> str:
    marker = f"%%writefile {target}\n"
    matches = [
        text[len(marker) :]
        for text in _cell_sources(notebook)
        if text.startswith(marker)
    ]
    if len(matches) == 1:
        return hashlib.sha256(matches[0].encode("utf-8")).hexdigest()
    from src.build_arc3_composite_candidate import embedded_file_source

    content, count = embedded_file_source(notebook, target)
    if count != 1:
        raise RuntimeError(f"cannot extract {target}")
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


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
