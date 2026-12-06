"""Static validation for the ARC3 prediction-gate candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CANDIDATE = ROOT / "kaggle_kernels" / "candidate_duck_memory_predgate"
GATE_MODULE = ROOT / "src" / "arc3_prediction_gate.py"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


def validate(candidate: Path = DEFAULT_CANDIDATE) -> dict:
    notebook_path = candidate / "candidate_duck_memory_predgate.ipynb"
    metadata_path = candidate / "kernel-metadata.json"
    manifest_path = candidate / "candidate_manifest.json"
    missing = [
        str(path)
        for path in (notebook_path, metadata_path, manifest_path)
        if not path.is_file()
    ]
    if missing:
        raise FileNotFoundError(f"missing candidate files: {missing}")
    notebook = json.loads(notebook_path.read_text())
    metadata = json.loads(metadata_path.read_text())
    manifest = json.loads(manifest_path.read_text())
    cells = notebook.get("cells", [])
    sources = [source(cell) for cell in cells]
    joined = "\n".join(sources)
    module_cells = [
        value
        for value in sources
        if value.startswith("%%writefile /kaggle/arc3_prediction_gate.py\n")
    ]
    module_matches = (
        len(module_cells) == 1
        and module_cells[0].split("\n", 1)[1]
        == GATE_MODULE.read_text()
    )
    checks = {
        "private_kernel": metadata.get("is_private") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "rtx_pro_6000": metadata.get("machine_shape") == "NvidiaRtxPro6000",
        "correct_competition": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "correct_code_file": metadata.get("code_file")
        == notebook_path.name,
        "memory_module_present": (
            "install_solved_level_memory(" in joined
            and "SOLVED_LEVEL_MEMORY_STATUS" in joined
        ),
        "gate_module_embedded_exactly": module_matches,
        "gate_enabled": 'os.environ.setdefault("ARC3_PREDICTION_GATE", "1")'
        in joined,
        "metrics_artifact_configured": (
            "/kaggle/working/prediction_gate_metrics.json" in joined
        ),
        "self_test_fail_closed": (
            "/kaggle/working/prediction_gate_self_test.json" in joined
            and "prediction gate self-test failed" in joined
        ),
        "gate_install_before_requests": joined.find(
            "ARC3_PREDICTION_GATE_STATUS"
        )
        < joined.find("Starting benchmark..."),
        "gate_fails_closed": (
            "prediction gate failed to install" in joined
            and "prediction required" in joined
            and "remaining actions were not executed" in joined
        ),
        "no_competition_submit_call": not re.search(
            r"competitions?\s+submit|kaggle\s+competitions",
            joined,
            re.IGNORECASE,
        ),
        "no_credentials": not re.search(
            r"(?:KAGGLE_KEY|KAGGLE_API_TOKEN|api[_-]?key)"
            r"\s*[:=]\s*['\"][^'\"]+['\"]",
            joined,
            re.IGNORECASE,
        ),
        "manifest_hash_matches": manifest.get("files", {})
        .get("prediction_gate_module", {})
        .get("sha256")
        == sha256(GATE_MODULE),
        "notebook_hash_matches": manifest.get("files", {})
        .get("notebook", {})
        .get("sha256")
        == sha256(notebook_path),
    }
    failed = sorted(name for name, ok in checks.items() if not ok)
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(candidate.resolve()),
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "files": {
            "notebook": {
                "path": str(notebook_path),
                "sha256": sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path),
                "sha256": sha256(metadata_path),
            },
            "prediction_gate_module": {
                "path": str(GATE_MODULE),
                "sha256": sha256(GATE_MODULE),
            },
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, default=DEFAULT_CANDIDATE)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = validate(args.candidate)
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
