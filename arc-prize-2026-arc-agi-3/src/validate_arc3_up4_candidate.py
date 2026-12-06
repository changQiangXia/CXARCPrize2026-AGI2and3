"""Static validation for the ARC3 visual-upscale candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CANDIDATE = ROOT / "kaggle_kernels" / "candidate_duck_memory_up4"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


def validate(candidate: Path = DEFAULT_CANDIDATE) -> dict:
    notebook_path = candidate / "candidate_duck_memory_up4.ipynb"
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
    joined = "\n".join(source(cell) for cell in notebook.get("cells", []))
    checks = {
        "private_kernel": metadata.get("is_private") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "rtx_pro_6000": metadata.get("machine_shape") == "NvidiaRtxPro6000",
        "correct_competition": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "correct_code_file": metadata.get("code_file") == notebook_path.name,
        "memory_installed": "install_solved_level_memory(" in joined,
        "upscale_toggle_present": (
            "MULTIMODAL_UPSCALE': os.getenv(" in joined
            and '"ARC3_MULTIMODAL_UPSCALE", "4"' in joined
        ),
        "no_hardcoded_upscale10": "'MULTIMODAL_UPSCALE': '10'" not in joined,
        "no_extra_policy_mechanism": (
            "ARC3_PREDICTION_GATE" not in joined
            and "replace the slot priority" not in joined
            and "stagnation_batch_guard.patch" not in joined
        ),
        "no_competition_submit_call": not re.search(
            r"competitions?\s+submit|kaggle\s+competitions",
            joined,
            re.IGNORECASE,
        ),
        "notebook_hash_matches": manifest.get("files", {})
        .get("notebook", {})
        .get("sha256")
        == sha256(notebook_path),
        "no_credentials": not re.search(
            r"(?:KAGGLE_KEY|KAGGLE_API_TOKEN|api[_-]?key)"
            r"\s*[:=]\s*['\"][^'\"]+['\"]",
            joined,
            re.IGNORECASE,
        ),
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
