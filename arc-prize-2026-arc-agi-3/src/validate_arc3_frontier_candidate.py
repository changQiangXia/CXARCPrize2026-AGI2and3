"""Validate the local ARC3 frontier-controller candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "research" / "work" / "dprime-base" / "ARC3-Inference"
if str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))

DEFAULT_CANDIDATE = (
    ROOT / "kaggle_kernels" / "candidate_duck_memory_fork_retry_frontier"
)
NOTEBOOK_NAME = "candidate_duck_memory_fork_retry_frontier.ipynb"
EPISODIC_MODULE = ROOT / "src" / "arc3_episodic_controller.py"
PREDICTION_MODULE = ROOT / "src" / "arc3_prediction_gate.py"
RUNTIME_MODULE = ROOT / "src" / "arc3_runtime_postprocess.py"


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


def validate(candidate: Path) -> dict:
    candidate = candidate.resolve()
    notebook_path = candidate / NOTEBOOK_NAME
    metadata_path = candidate / "kernel-metadata.json"
    manifest_path = candidate / "candidate_manifest.json"
    required = [
        notebook_path,
        metadata_path,
        manifest_path,
        EPISODIC_MODULE,
        PREDICTION_MODULE,
        RUNTIME_MODULE,
    ]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError("missing required files: " + ", ".join(missing))

    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    cells = notebook.get("cells", [])
    all_source = "\n".join(source(cell) for cell in cells)

    def embedded_once(filename: str, path: Path) -> bool:
        prefix = f"%%writefile /kaggle/{filename}\n"
        matches = [
            text
            for text in (source(cell) for cell in cells)
            if text.startswith(prefix)
        ]
        return (
            len(matches) == 1
            and matches[0].split("\n", 1)[1]
            == path.read_text(encoding="utf-8")
        )

    activation_sources = [
        text
        for text in (source(cell) for cell in cells)
        if "ARC3_FRONTIER_CONTROLLER_STATUS" in text
    ]
    checks = {
        "private_kernel": metadata.get("is_private") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "correct_competition": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "correct_code_file": metadata.get("code_file") == NOTEBOOK_NAME,
        "rtx_pro_6000": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "no_competition_submit_call": not re.search(
            r"competitions?\s+submit|kaggle\s+competitions",
            all_source,
            re.IGNORECASE,
        ),
        "no_credentials": not re.search(
            r"KAGGLE_(?:USERNAME|KEY)|access_token",
            all_source,
            re.IGNORECASE,
        ),
        "base_fork_retry_present": (
            "install_hypothesis_probe(" in all_source
            and "ARC3_HP_LEVEL1_RETRY" in all_source
            and "level1_retry_actions" in all_source
        ),
        "episodic_module_embedded_exactly": embedded_once(
            "arc3_episodic_controller.py",
            EPISODIC_MODULE,
        ),
        "prediction_module_embedded_exactly": embedded_once(
            "arc3_prediction_gate.py",
            PREDICTION_MODULE,
        ),
        "runtime_module_embedded_exactly": embedded_once(
            "arc3_runtime_postprocess.py",
            RUNTIME_MODULE,
        ),
        "activation_compiles": (
            len(activation_sources) == 1
            and compiles(activation_sources[0], "<activation>")
        ),
        "embedded_modules_compile": all(
            compiles(path.read_text(encoding="utf-8"), f"<{path.name}>")
            for path in (
                EPISODIC_MODULE,
                PREDICTION_MODULE,
                RUNTIME_MODULE,
            )
        ),
        "episodic_install_present": (
            "_episodic.install(" in all_source
            and "ARC3_EPISODIC_MEMORY" in all_source
        ),
        "prediction_install_present": (
            "_prediction.install(" in all_source
            and "ARC3_PREDICTION_GATE" in all_source
        ),
        "runtime_install_present": (
            "_runtime.install(" in all_source
            and "ARC3_RUNTIME_POSTPROCESS" in all_source
        ),
        "sandbox_pipe_cleanup_present": (
            "install_sandbox_process_cleanup" in all_source
            and "sandbox_process_cleanup" in all_source
        ),
        "sandbox_cleanup_always_installed": (
            "_runtime.install_sandbox_process_cleanup()" in all_source
        ),
        "evidence_ledger_present": (
            "class EpisodicStore" in all_source
            and "events.jsonl" in all_source
            and "evidence_id" in all_source
        ),
        "history_tools_present": all(
            marker in all_source
            for marker in (
                "def history_search(",
                "def inspect_frame(",
                "def read_pixels(",
                "def state_action_lookup(",
                "def scene_profile(",
                "def frontier_graph(",
            )
        ),
        "phase_aware_state_action_lookup": (
            "phase_observations" in all_source
            and "phase_confidence" in all_source
        ),
        "verified_fact_requires_real_evidence": (
            'if kind == "VERIFIED" and (' in all_source
            and "valid_evidence" in all_source
            and "rejected += 1" in all_source
        ),
        "playbook_level_invalidation": (
            'inactive_reason"] = "level_changed"' in all_source
            or '"inactive_reason": "level_changed"' in all_source
        ),
        "playbook_reset_invalidation": (
            "reset_experiment_boundary" in all_source
            and "note_reset(" in all_source
        ),
        "single_exploratory_action_allowed": (
            "A single exploratory action may omit predictions"
            in all_source
        ),
        "multi_action_prediction_required": (
            "prediction required for a multi-action queue" in all_source
        ),
        "queue_barrier_policy_explicit": (
            'os.environ.setdefault("ARC3_QUEUE_BARRIER_POLICY", "hud_only")'
            in all_source
        ),
        "queue_stops_on_mismatch_and_hud": (
            "prediction mismatch at action" in all_source
            and "prediction-gated queue stopped" in all_source
        ),
        "reversible_repeat_latch": (
            "override_armed" in all_source
            and "repeat_guard_overrides" in all_source
        ),
        "repeat_latch_uses_visible_guard": (
            'return ("known_noop", detail)' in all_source
            and "_action_guard_hook" in all_source
        ),
        "noop_repeat_guard_enabled": (
            'os.environ.setdefault("ARC3_NOOP_REPEAT_GUARD", "1")'
            in all_source
        ),
        "repeat_state_guard_enabled": (
            'os.environ.setdefault("ARC3_REPEAT_STATE_GUARD", "1")'
            in all_source
        ),
        "first_action_guard_enabled": (
            'os.environ.setdefault("ARC3_FIRST_ACTION_GUARD", "1")'
            in all_source
        ),
        "first_action_deadline": (
            'os.environ.setdefault("ARC3_FIRST_ACTION_DEADLINE_SECONDS", "1800")'
            in all_source
        ),
        "no_action_turn_breaker": (
            'os.environ.setdefault("ARC3_MAX_NO_ACTION_TURNS", "2")'
            in all_source
        ),
        "level1_guards_preserved": (
            'os.environ.setdefault("ARC3_GUARDS_FROM_LEVEL", "2")'
            in all_source
        ),
        "install_status_artifact": (
            "/kaggle/working/frontier_controller_install.json"
            in all_source
        ),
        "episodic_store_artifact": (
            "/kaggle/working/episodic_store" in all_source
        ),
        "episodic_metrics_artifact": (
            "/kaggle/working/episodic_metrics" in all_source
        ),
        "self_test_required": (
            "prediction gate self-test failed" in all_source
        ),
        "notebook_hash_matches": manifest.get("files", {})
        .get("notebook", {})
        .get("sha256")
        == sha256(notebook_path),
        "metadata_hash_matches": manifest.get("files", {})
        .get("metadata", {})
        .get("sha256")
        == sha256(metadata_path),
        "episodic_hash_matches": manifest.get("files", {})
        .get("episodic_module", {})
        .get("sha256")
        == sha256(EPISODIC_MODULE),
        "prediction_hash_matches": manifest.get("files", {})
        .get("prediction_module", {})
        .get("sha256")
        == sha256(PREDICTION_MODULE),
        "runtime_hash_matches": manifest.get("files", {})
        .get("runtime_module", {})
        .get("sha256")
        == sha256(RUNTIME_MODULE),
    }
    failed = [name for name, passed in checks.items() if not passed]
    return {
        "candidate": str(candidate),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_local_ab": not failed,
        "ready_for_remote_dev": False,
        "remote_dev_blocker": (
            "No matched public-game passes exist for this frontier stack."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, default=DEFAULT_CANDIDATE)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = validate(args.candidate)
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
