"""Static safety and construction validator for the adapter-diversity finalist."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.build_arc2_adapter_diversity_candidate import (
    ADAPTER_DATASET,
    OUTPUT_DIR,
    build_notebook,
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def validate(output_dir: Path) -> dict:
    notebook_path = output_dir / "source.ipynb"
    metadata_path = output_dir / "kernel-metadata.json"
    manifest_path = output_dir / "candidate_manifest.json"
    for path in (notebook_path, metadata_path, manifest_path):
        if not path.is_file():
            raise FileNotFoundError(path)
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    expected, construction = build_notebook()
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    sources = [_source(cell) for cell in notebook["cells"]]
    joined = "\n".join(sources)
    checks = {
        **construction,
        "source_cell_count_15": len(notebook["cells"]) == 15,
        "notebook_matches_builder": (
            len(expected["cells"]) == len(notebook["cells"])
            and all(
                _source(left) == _source(right)
                for left, right in zip(
                    expected["cells"],
                    notebook["cells"],
                )
            )
        ),
        "competition_exact": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-2"],
        "private": metadata.get("is_private") is True,
        "offline": metadata.get("enable_internet") is False,
        "gpu_l4": (
            metadata.get("enable_gpu") is True
            and metadata.get("machine_shape") == "NvidiaL4"
        ),
        "adapter_dataset_exact": metadata.get("dataset_sources")
        == [ADAPTER_DATASET],
        "base_model_exact": metadata.get("model_sources")
        == [
            "sorokin/qwen3_4b_grids15_sft139/"
            "Transformers/bfloat16/1"
        ],
        "no_embedded_credentials": not any(
            marker in joined
            for marker in (
                "KAGGLE_API_TOKEN",
                "KAGGLE_KEY",
                "access_token",
            )
        ),
        "no_task_id_dispatch": not any(
            marker in sources[12]
            for marker in (
                "31f7f899",
                "8f3a5a89",
                "task_id ==",
            )
        ),
        "attempt1_pinned": (
            'submission[task_id][index]["attempt_1"] = ranked[0].tolist()'
            in sources[13]
        ),
        "submission_after_astra": (
            sources[13].index("from astra_bridge import run_expert")
            < sources[13].index('with open("submission.json", "w")')
        ),
        "fail_open_adapter": (
            "global adapter load failed; fail open" in sources[6]
        ),
        "fail_open_astra": (
            "Astra expert fail-open" in sources[13]
        ),
        "dev_panel_exercises_diversity": (
            'ARC_COMMIT_TASKS="31f7f899,8f3a5a89,6e453dd6"'
            in sources[8]
        ),
        "adapter_bundle_predecompressed_once": (
            "adapter_model.safetensors.gz" in sources[8]
            and "ARC_GLOBAL_ADAPTER_FILE=adapter_file" in sources[8]
        ),
        "adapter_bundle_digest_pinned": (
            "e975ff4847fba125b210546ea9090d4466"
            "fabab22828dc108eb37b49ac3b8546" in sources[8]
            and "ARC_GLOBAL_ADAPTER_FILE" in sources[6]
        ),
        "adapter_platform_expansion_fallback": (
            "Using platform-expanded adapter" in sources[8]
            and "1057197744" in sources[8]
        ),
        "valid_selector_module": (
            "def select_all(" in sources[12]
            and "adapter_secondary" in sources[12]
        ),
    }
    return {
        "ok": all(checks.values()),
        "checks": checks,
        "kernel_id": metadata.get("id"),
        "notebook_sha256": _sha(notebook_path),
        "metadata_sha256": _sha(metadata_path),
        "notebook_bytes": notebook_path.stat().st_size,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    report = validate(args.output_dir.resolve())
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
