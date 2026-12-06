"""Audit deployment metadata for the de-adapted summary rescue candidates."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_RESCUE_DEPLOYMENT_AUDIT.json"
CANDIDATES = {
    "H66": (
        ROOT / "kaggle_kernels" / "arc3_pure_summary_current",
        "arc3_pure_summary_current.ipynb",
    ),
    "H67": (
        ROOT / "kaggle_kernels" / "arc3_pure_summary_current_compaction",
        "arc3_pure_summary_current_compaction.ipynb",
    ),
    "H68": (
        ROOT / "kaggle_kernels" / "arc3_pure_summary_current_bounded",
        "arc3_pure_summary_current_bounded.ipynb",
    ),
    "H69": (
        ROOT / "kaggle_kernels" / "arc3_pure_summary_current_balanced",
        "arc3_pure_summary_current_balanced.ipynb",
    ),
    "H70": (
        ROOT / "kaggle_kernels" / "arc3_length_stub_safe",
        "arc3_length_stub_safe.ipynb",
    ),
    "H71": (
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_prompt",
        "arc3_length_stub_scoring_prompt.ipynb",
    ),
    "H72": (
        ROOT / "kaggle_kernels" / "arc3_balanced_summary_scoring_prompt",
        "arc3_balanced_summary_scoring_prompt.ipynb",
    ),
    "H73": (
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_step_verify",
        "arc3_length_stub_scoring_step_verify.ipynb",
    ),
    "H74": (
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_auto_diff",
        "arc3_length_stub_scoring_auto_diff.ipynb",
    ),
    "H75": (
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_action_loop",
        "arc3_length_stub_scoring_action_loop.ipynb",
    ),
    "H76": (
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_memory_off",
        "arc3_length_stub_scoring_memory_off.ipynb",
    ),
    "H77": (
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_rule_only_memory",
        "arc3_length_stub_scoring_rule_only_memory.ipynb",
    ),
    "H78": (
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_memory_no_reasoning",
        "arc3_length_stub_scoring_memory_no_reasoning.ipynb",
    ),
    "H79": (
        ROOT / "kaggle_kernels" / "arc3_rule_only_memory_action_loop",
        "arc3_rule_only_memory_action_loop.ipynb",
    ),
    "H80": (
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_noop_guard",
        "arc3_length_stub_scoring_noop_guard.ipynb",
    ),
    "H81": (
        ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_composite",
        "arc3_adaptive_toolkit_composite.ipynb",
    ),
    "H82": (
        ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_cyclebreaker",
        "arc3_adaptive_toolkit_cyclebreaker.ipynb",
    ),
    "H83": (
        ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_repeat_guard",
        "arc3_adaptive_toolkit_repeat_guard.ipynb",
    ),
    "H84": (
        ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_click_guard",
        "arc3_adaptive_toolkit_click_guard.ipynb",
    ),
    "H85": (
        ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_effect_table",
        "arc3_adaptive_toolkit_effect_table.ipynb",
    ),
    "H86": (
        ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_auto_evidence",
        "arc3_adaptive_toolkit_auto_evidence.ipynb",
    ),
}
EXPECTED_COMPETITION = ["arc-prize-2026-arc-agi-3"]
EXPECTED_DATASETS = [
    "dfranzen/pennyroyal-v253",
    "dfranzen/taaf-kaggle-source-bundle-copy",
]
EXPECTED_MODELS = [
    "dfranzen/intel-qwen3.8-flash-next-w4a16-autoround/Transformers/default/1",
    "dfranzen/albucino-qwen3-8-flash-next-drafter/Transformers/default/1",
]
SECRET_PATTERNS = (
    re.compile(r"KGAT_[A-Za-z0-9_-]{20,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
)


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def audit_candidate(
    candidate_dir: Path,
    notebook_name: str,
) -> dict[str, Any]:
    metadata_path = candidate_dir / "kernel-metadata.json"
    manifest_path = candidate_dir / "candidate_manifest.json"
    notebook_path = candidate_dir / notebook_name
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    code = "\n".join(
        _source(cell)
        for cell in notebook.get("cells", [])
        if cell.get("cell_type") == "code"
    )
    checks = {
        "competition_sources_exact": metadata.get("competition_sources")
        == EXPECTED_COMPETITION,
        "dataset_sources_exact": metadata.get("dataset_sources")
        == EXPECTED_DATASETS,
        "kernel_sources_empty": metadata.get("kernel_sources") == [],
        "model_sources_exact": metadata.get("model_sources")
        == EXPECTED_MODELS,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "tpu_disabled": metadata.get("enable_tpu") is False,
        "internet_disabled": metadata.get("enable_internet") is False,
        "private_kernel": metadata.get("is_private") is True,
        "rtx_profile": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "byod_digest_pinned": str(metadata.get("docker_image", "")).startswith(
            "gcr.io/kaggle-private-byod/python@sha256:"
        ),
        "code_file_exact": metadata.get("code_file") == notebook_name,
        "no_submit_command": (
            "competitions submit" not in code
            and "competition_submit(" not in code
        ),
        "no_external_download_command": not any(
            token in code for token in ("curl http", "wget http")
        ),
        "no_secret_pattern": not any(
            pattern.search(code) for pattern in SECRET_PATTERNS
        ),
        "gateway_wait_3600s": "timeout_s: float = 3600.0" in code,
        "game_list_retry_5": "range(1, 6)" in code,
        "start_reset_retry_4": "GW_ATTEMPTS = 4" in code,
        "keepalive_540s": "'ARC3_KEEPALIVE_SECONDS': '540'" in code,
        "server_startup_3300s": (
            '"ARC3_SERVER_STARTUP_TIMEOUT_S", "3300"' in code
        ),
        "manifest_authorization_disabled": all(
            value is False
            for value in manifest["authorization"].values()
        ),
        "manifest_notebook_path_exact": Path(
            manifest["files"]["notebook"]["path"]
        ).resolve()
        == notebook_path.resolve(),
    }
    failed = [name for name, passed in checks.items() if not passed]
    return {
        "candidate_dir": str(candidate_dir),
        "notebook_sha256": manifest["files"]["notebook"]["sha256"],
        "metadata": {
            key: metadata.get(key)
            for key in (
                "competition_sources",
                "dataset_sources",
                "kernel_sources",
                "model_sources",
                "machine_shape",
                "enable_gpu",
                "enable_tpu",
                "enable_internet",
                "is_private",
                "docker_image",
            )
        },
        "checks": checks,
        "failed": failed,
        "ok": not failed,
    }


def build_report() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "expected": {
            "competition_sources": EXPECTED_COMPETITION,
            "dataset_sources": EXPECTED_DATASETS,
            "model_sources": EXPECTED_MODELS,
        },
        "candidates": {
            name: audit_candidate(candidate_dir, notebook_name)
            for name, (candidate_dir, notebook_name) in CANDIDATES.items()
        },
        "claim_boundary": (
            "Static deployment audit only. It does not prove Kaggle worker "
            "admission or a successful scored rerun."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = build_report()
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not all(item["ok"] for item in report["candidates"].values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
