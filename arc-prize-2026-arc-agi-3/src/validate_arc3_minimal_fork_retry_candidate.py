"""Static validation for the minimal level-1 fork/retry candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_memory_fork_retry_minimal"
)
NOTEBOOK = CANDIDATE_DIR / "candidate_duck_memory_fork_retry_minimal.ipynb"
METADATA = CANDIDATE_DIR / "kernel-metadata.json"
MANIFEST = CANDIDATE_DIR / "candidate_manifest.json"
MODULE = ROOT / "src" / "arc3_level1_retry_probe.py"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def validate(
    candidate_dir: Path = CANDIDATE_DIR,
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    notebook_path = candidate_dir / NOTEBOOK.name
    metadata_path = candidate_dir / METADATA.name
    manifest_path = candidate_dir / MANIFEST.name
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    notebook_text = "\n".join(source(cell) for cell in notebook["cells"])
    module_marker = "%%writefile /kaggle/arc3_hypothesis_probe.py\n"
    module_cells = [
        cell
        for cell in notebook["cells"]
        if source(cell).startswith(module_marker)
    ]
    module_source = (
        source(module_cells[0])[len(module_marker) :]
        if len(module_cells) == 1
        else ""
    )
    activations = [
        source(cell)
        for cell in notebook["cells"]
        if "HYPOTHESIS_PROBE_STATUS" in source(cell)
        and "install_hypothesis_probe(" in source(cell)
    ]
    activation = activations[0] if len(activations) == 1 else ""
    defaults = manifest.get("default_switches", {})
    checks = {
        "correct_competition": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "correct_code_file": metadata.get("code_file") == notebook_path.name,
        "private_kernel": bool(metadata.get("is_private")),
        "gpu_enabled": bool(metadata.get("enable_gpu")),
        "internet_disabled": not bool(metadata.get("enable_internet")),
        "rtx_pro_6000": metadata.get("machine_shape") == "NvidiaRtxPro6000",
        "notebook_hash_matches": manifest["files"]["notebook"]["sha256"]
        == sha256(notebook_path),
        "metadata_hash_matches": manifest["files"]["metadata"]["sha256"]
        == sha256(metadata_path),
        "probe_module_hash_matches": manifest["files"]["probe_module"]["sha256"]
        == sha256(MODULE),
        "probe_module_embedded_exactly": module_source
        == MODULE.read_text(encoding="utf-8"),
        "activation_once": len(activations) == 1,
        "base_is_scored_memory": manifest.get("base_public_score") == 30.23,
        "fork_exact_eight": defaults.get("ARC3_HP_EARLY_FORK_ACTIONS")
        == "8",
        "retry_exact_140": defaults.get("ARC3_HP_LEVEL1_RETRY_ACTIONS")
        == "140",
        "fork_enabled": defaults.get("ARC3_HP_EARLY_FORK") == "1",
        "retry_enabled": defaults.get("ARC3_HP_LEVEL1_RETRY") == "1",
        "carry_checkpoint_enabled": defaults.get(
            "ARC3_HP_CARRY_CHECKPOINT"
        )
        == "1",
        "probe_feedback_enabled": defaults.get("ARC3_HP_PROBE_FEEDBACK")
        == "1",
        "prompt_cap_explicit": defaults.get("ARC3_HP_MAX_PROMPT_CHARS")
        == "3500",
        "carry_cap_explicit": defaults.get("ARC3_HP_MAX_CARRY_CHARS")
        == "250",
        "one_shot_retry": "level1_retry_max_per_game" not in manifest
        or manifest.get("trigger_policy", {}).get(
            "level1_retry_max_per_game"
        )
        == 1,
        "context_drain_disabled": defaults.get("ARC3_HP_CONTEXT_DRAIN")
        == "0",
        "no_progress_disabled": defaults.get(
            "ARC3_HP_NO_PROGRESS_ACTIONS"
        )
        == "1000000000",
        "repeat_probe_disabled": defaults.get("ARC3_HP_REPEAT_ACTIONS")
        == "0",
        "cycle_trigger_disabled": defaults.get("ARC3_HP_CYCLE_TRIGGER")
        == "0",
        "evidence_disabled": defaults.get("ARC3_HP_EVIDENCE") == "0",
        "repeat_guard_disabled": defaults.get("ARC3_HP_REPEAT_GUARD")
        == "0",
        "action_effects_disabled": defaults.get("ARC3_HP_ACTION_EFFECTS")
        == "0",
        "fork_retry_code_present": (
            'reason = "early_fork"' in module_source
            and 'reason = "early_fork_retry"' in module_source
            and 'reason = "level1_retry"' in module_source
        ),
        "reset_contract_present": (
            "requires exactly one RESET" in module_source
            and "level1_retry_reset_executed" in module_source
        ),
        "no_submission_call": "competition_submit" not in notebook_text,
        "no_credentials": not any(
            marker in notebook_text
            for marker in ("KAGGLE_KEY", "KAGGLE_API_TOKEN", "kaggle.json")
        ),
    }
    compile_error = None
    activation_compile_error = None
    try:
        compile(module_source, "<minimal-probe-module>", "exec")
        checks["module_compiles"] = True
    except SyntaxError as exc:
        checks["module_compiles"] = False
        compile_error = str(exc)
    try:
        compile(activation, "<minimal-probe-activation>", "exec")
        checks["activation_compiles"] = True
    except SyntaxError as exc:
        checks["activation_compiles"] = False
        activation_compile_error = str(exc)
    failed = [name for name, ok in checks.items() if not ok]
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(candidate_dir),
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_local_ab": not failed,
        "ready_for_remote_dev": False,
        "remote_dev_blocker": (
            "No matching production-model passes or explicit user approval."
        ),
        "module_compile_error": compile_error,
        "activation_compile_error": activation_compile_error,
    }
    target = (
        output
        or ROOT
        / "research"
        / "ARC3_MINIMAL_FORK_RETRY_CANDIDATE_READINESS.json"
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, default=CANDIDATE_DIR)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = validate(args.candidate, output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
