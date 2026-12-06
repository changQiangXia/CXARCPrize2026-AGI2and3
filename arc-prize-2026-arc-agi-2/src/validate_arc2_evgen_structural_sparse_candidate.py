"""Validate the Evgen structural-diversity sparse candidate package."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from src.build_arc2_evgen_structural_sparse_candidate import (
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
            "kaggle_kernels/candidate_arc2_evgen_structural_sparse"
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
            "no_competition_submit_call": (
                "competitions submit" not in joined
            ),
            "no_embedded_credentials": (
                "KAGGLE_API_TOKEN" not in joined
                and "KAGGLE_KEY" not in joined
            ),
            "notebook_under_one_megabyte": (
                notebook_path.stat().st_size < 1_000_000
            ),
            "manifest_notebook_hash": (
                manifest.get("files", {}).get("notebook", {}).get("sha256")
                == _sha(notebook_path)
            ),
            "manifest_metadata_hash": (
                manifest.get("files", {}).get("metadata", {}).get("sha256")
                == _sha(metadata_path)
            ),
            "attempt1_guard_present": (
                "if a1 is not None:" in joined
                and "or np.array_equal(top[0], top[1])" in joined
            ),
            "consensus3_stacked_present": (
                "consensus3_stacked" in joined
                and "_consensus3_choice" in joined
            ),
            "second_pass_tag_supported": (
                '".second" in source' in joined
            ),
            "second_pass_store_wired": (
                "pooled.load_decoded_results(B_DIR,run_name='.second')"
                in joined
            ),
            "all_experts_fail_open": (
                joined.count("except Exception") >= 3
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
