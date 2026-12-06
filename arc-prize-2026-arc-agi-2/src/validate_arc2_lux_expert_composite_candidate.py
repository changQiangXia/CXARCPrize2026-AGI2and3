"""Validate the Lux half-cost expert composite candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from src.build_arc2_lux_expert_composite_candidate import (
    KERNEL_ID,
    KERNEL_TITLE,
    build_notebook,
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(
            "kaggle_kernels/candidate_arc2_lux_expert_composite"
        ),
    )
    args = parser.parse_args()
    output = args.output_dir
    notebook_path = output / "source.ipynb"
    metadata_path = output / "kernel-metadata.json"
    manifest_path = output / "candidate_manifest.json"
    notebook, checks = build_notebook()
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    joined = "\n".join(
        "".join(cell.get("source", []))
        for cell in notebook["cells"]
    )
    result = {
        "candidate": str(output.resolve()),
        "kernel_id": metadata.get("id"),
        "notebook_sha256": _sha(notebook_path),
        "metadata_sha256": _sha(metadata_path),
        "manifest_sha256": _sha(manifest_path),
        "checks": {
            **checks,
            "candidate_builder_matches": (
                notebook_path.read_text(encoding="utf-8")
                == json.dumps(notebook, ensure_ascii=False)
            ),
            "kernel_id_exact": metadata.get("id") == KERNEL_ID,
            "kernel_title_exact": metadata.get("title") == KERNEL_TITLE,
            "kaggle_gpu_enabled": metadata.get("enable_gpu") is True,
            "internet_disabled": metadata.get("enable_internet") is False,
            "private": metadata.get("is_private") is True,
            "competition_exact": (
                metadata.get("competition_sources")
                == ["arc-prize-2026-arc-agi-2"]
            ),
            "half_cost": (
                'os.getenv("ARC_N_TRAIN_AUG", "8")' in joined
                and 'os.getenv("ARC_N_EVAL_AUG", "1")' in joined
            ),
            "independent_b_pass": (
                "ARC_LORA_SEED=137" in joined
                and "run_name='.b'" in joined
            ),
            "all_expert_files_once": all(
                joined.count(f"%%writefile {name}\n") == 1
                for name in (
                    "astra_bridge.py",
                    "connector_assembly_expert.py",
                    "arc2_code_pack_expert.py",
                )
            ),
            "attempt1_guard": (
                "selected_a=select_all(decA.decoded_results)[0]" in joined
            ),
            "no_embedded_credentials": (
                "KAGGLE_API_TOKEN" not in joined
                and "KAGGLE_KEY" not in joined
            ),
            "manifest_notebook_hash": (
                manifest.get("files", {}).get("notebook", {}).get("sha256")
                == _sha(notebook_path)
            ),
            "manifest_metadata_hash": (
                manifest.get("files", {}).get("metadata", {}).get("sha256")
                == _sha(metadata_path)
            ),
            "authorization_closed": all(
                value is False
                for value in manifest.get("authorization", {}).values()
            ),
        },
    }
    result["ok"] = all(result["checks"].values())
    print(json.dumps(result, indent=2, sort_keys=True))
    if not result["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
