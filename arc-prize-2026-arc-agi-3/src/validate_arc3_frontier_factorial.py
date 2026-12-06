"""Validate the four local ARC3 frontier factorial arms."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc3_frontier_controller_candidate import (
    EPISODIC_MODULE,
    PREDICTION_MODULE,
    RUNTIME_MODULE,
)
from src.build_arc3_frontier_factorial import ARMS, OUTPUT_ROOT


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


def compiles(text: str, filename: str) -> bool:
    try:
        compile(text, filename, "exec")
    except SyntaxError:
        return False
    return True


def embedded_exact(notebook: dict, filename: str, path: Path) -> bool:
    prefix = f"%%writefile /kaggle/{filename}\n"
    matches = [
        text
        for text in (source(cell) for cell in notebook.get("cells", []))
        if text.startswith(prefix)
    ]
    return (
        len(matches) == 1
        and matches[0].split("\n", 1)[1]
        == path.read_text(encoding="utf-8")
    )


def validate_arm(arm: str) -> dict:
    definition = ARMS[arm]
    directory = OUTPUT_ROOT / arm
    notebook_path = directory / f"candidate_duck_frontier_arm_{arm}.ipynb"
    metadata_path = directory / "kernel-metadata.json"
    manifest_path = directory / "candidate_manifest.json"
    required = [notebook_path, metadata_path, manifest_path]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError("missing factorial files: " + ", ".join(missing))
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    all_source = "\n".join(source(cell) for cell in notebook.get("cells", []))
    activation = next(
        text
        for text in (source(cell) for cell in notebook.get("cells", []))
        if "ARC3_FRONTIER_CONTROLLER_STATUS" in text
    )
    switch_checks = {
        key: (
            f'os.environ.setdefault("{key}", "{expected}")'
            in activation
        )
        for key, expected in definition["switches"].items()
    }
    checks = {
        "private_kernel": metadata.get("is_private") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "rtx_pro_6000": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "correct_competition": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "correct_code_file": metadata.get("code_file")
        == notebook_path.name,
        "switches_match_arm": all(switch_checks.values()),
        "conditional_activation_present": all(
            marker in activation
            for marker in (
                "_PREDICTION_ENABLED",
                "_EPISODIC_ENABLED",
                "_RUNTIME_ENABLED",
                "disabled_by_config",
            )
        ),
        "episodic_module_exact": embedded_exact(
            notebook,
            "arc3_episodic_controller.py",
            EPISODIC_MODULE,
        ),
        "prediction_module_exact": embedded_exact(
            notebook,
            "arc3_prediction_gate.py",
            PREDICTION_MODULE,
        ),
        "runtime_module_exact": embedded_exact(
            notebook,
            "arc3_runtime_postprocess.py",
            RUNTIME_MODULE,
        ),
        "activation_compiles": compiles(activation, f"<{arm}-activation>"),
        "embedded_modules_compile": all(
            compiles(path.read_text(encoding="utf-8"), f"<{arm}-{path.name}>")
            for path in (
                EPISODIC_MODULE,
                PREDICTION_MODULE,
                RUNTIME_MODULE,
            )
        ),
        "frontier_graph_present": "def frontier_graph(" in all_source,
        "queue_barrier_policy_present": (
            'os.environ.setdefault("ARC3_QUEUE_BARRIER_POLICY", "hud_only")'
            in activation
        ),
        "sandbox_cleanup_always_installed": (
            "_runtime.install_sandbox_process_cleanup()" in activation
        ),
        "base_fork_retry_present": (
            "install_hypothesis_probe(" in all_source
            and "ARC3_HP_LEVEL1_RETRY" in all_source
        ),
        "no_submission_call": not re.search(
            r"competitions?\s+submit|kaggle\s+competitions",
            all_source,
            re.IGNORECASE,
        ),
        "no_credentials": not re.search(
            r"KAGGLE_(?:USERNAME|KEY)|access_token",
            all_source,
            re.IGNORECASE,
        ),
        "manifest_arm": manifest.get("arm") == arm,
        "manifest_switches": manifest.get("switches")
        == definition["switches"],
        "notebook_hash": manifest.get("files", {})
        .get("notebook", {})
        .get("sha256")
        == sha256(notebook_path),
        "metadata_hash": manifest.get("files", {})
        .get("metadata", {})
        .get("sha256")
        == sha256(metadata_path),
    }
    failed = [name for name, passed in checks.items() if not passed]
    return {
        "arm": arm,
        "candidate": str(directory),
        "checks": checks,
        "switch_checks": switch_checks,
        "failed": failed,
        "ok": not failed,
        "notebook_sha256": sha256(notebook_path),
    }


def validate() -> dict:
    arms = {
        arm: validate_arm(arm)
        for arm in ARMS
    }
    expected_switches = {
        arm: ARMS[arm]["switches"]
        for arm in ARMS
    }
    pairs = {
        "control_vs_evidence": (
            ARMS["control"]["switches"]["ARC3_EPISODIC_MEMORY"],
            ARMS["evidence"]["switches"]["ARC3_EPISODIC_MEMORY"],
        ),
        "control_vs_guards": (
            ARMS["control"]["switches"]["ARC3_RUNTIME_POSTPROCESS"],
            ARMS["guards"]["switches"]["ARC3_RUNTIME_POSTPROCESS"],
        ),
        "evidence_vs_full": (
            ARMS["evidence"]["switches"]["ARC3_RUNTIME_POSTPROCESS"],
            ARMS["full"]["switches"]["ARC3_RUNTIME_POSTPROCESS"],
        ),
        "guards_vs_full": (
            ARMS["guards"]["switches"]["ARC3_EPISODIC_MEMORY"],
            ARMS["full"]["switches"]["ARC3_EPISODIC_MEMORY"],
        ),
    }
    matched_pairs = {
        name: values[0] != values[1]
        for name, values in pairs.items()
    }
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "schema_version": 1,
        "arms": arms,
        "expected_switches": expected_switches,
        "matched_single_factor_pairs": matched_pairs,
        "ok": (
            all(item["ok"] for item in arms.values())
            and all(matched_pairs.values())
        ),
        "ready_for_local_matrix": True,
        "ready_for_remote_dev": False,
        "remote_dev_blocker": (
            "No arm has matched remote passes; explicit user approval is "
            "required before any kernel push."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        default=(
            ROOT
            / "research"
            / "ARC3_FRONTIER_FACTORIAL_READINESS.json"
        ),
    )
    args = parser.parse_args()
    report = validate()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
