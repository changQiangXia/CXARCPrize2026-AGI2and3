from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path


INPUT_ROOT = Path("/kaggle/input")
OUTPUT_PATH = Path("/kaggle/working/asset_mount_probe.json")

DATASETS = {
    "pennyroyal": "pennyroyal-v253",
    "source_bundle": "taaf-kaggle-source-bundle-copy",
}

MODELS = {
    "target": "intel-qwen3.8-flash-next-w4a16-autoround",
    "drafter": "albucino-qwen3-8-flash-next-drafter",
}


def candidate_paths(kind: str, owner: str, slug: str) -> list[Path]:
    paths = [
        INPUT_ROOT / slug,
        INPUT_ROOT / kind / owner / slug,
        INPUT_ROOT / "datasets" / owner / slug,
        INPUT_ROOT / "models" / owner / slug,
    ]
    return list(dict.fromkeys(paths))


def first_existing(paths: list[Path]) -> Path | None:
    for path in paths:
        if path.exists():
            return path
    return None


def summarize_tree(root: Path) -> dict[str, object]:
    file_count = 0
    total_bytes = 0
    sample: list[str] = []
    for current, dirnames, filenames in os.walk(root):
        dirnames.sort()
        filenames.sort()
        for filename in filenames:
            path = Path(current) / filename
            file_count += 1
            try:
                total_bytes += path.stat().st_size
            except OSError:
                pass
            if len(sample) < 12:
                sample.append(str(path.relative_to(root)))
    return {
        "path": str(root),
        "file_count": file_count,
        "total_bytes": total_bytes,
        "sample_files": sample,
    }


def find_model_instance(model_root: Path) -> Path | None:
    exact = model_root / "Transformers" / "default" / "1"
    if exact.exists():
        return exact
    matches = sorted(model_root.glob("*/default/1"))
    return matches[0] if matches else None


probe: dict[str, object] = {
    "started_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "input_exists": INPUT_ROOT.exists(),
    "input_entries": sorted(path.name for path in INPUT_ROOT.iterdir()) if INPUT_ROOT.exists() else [],
}

if shutil.which("nvidia-smi"):
    result = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
        text=True,
        capture_output=True,
    )
    probe["nvidia_smi"] = {
        "returncode": result.returncode,
        "stdout": result.stdout.strip(),
        "stderr": result.stderr.strip(),
    }

dataset_results: dict[str, object] = {}
for label, slug in DATASETS.items():
    root = first_existing(candidate_paths("datasets", "dfranzen", slug))
    dataset_results[label] = (
        summarize_tree(root)
        if root is not None
        else {"error": "not found", "candidates": [str(path) for path in candidate_paths("datasets", "dfranzen", slug)]}
    )
probe["datasets"] = dataset_results

model_results: dict[str, object] = {}
for label, slug in MODELS.items():
    candidates = candidate_paths("models", "dfranzen", slug)
    root = first_existing(candidates)
    instance = find_model_instance(root) if root is not None else None
    model_results[label] = (
        summarize_tree(instance)
        if instance is not None
        else {"error": "model instance not found", "candidates": [str(path) for path in candidates]}
    )
probe["models"] = model_results

probe["completed_at_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
OUTPUT_PATH.write_text(json.dumps(probe, indent=2), encoding="utf-8")
print(json.dumps(probe, indent=2))
