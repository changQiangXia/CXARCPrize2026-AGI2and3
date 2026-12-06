"""Validate the private counterfactual direction model dataset before upload."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = (
    ROOT
    / "models"
    / "arc3_qwen_counterfactual_direction_runtimechars_classifier_merged"
)
MERGE_REPORT = (
    ROOT
    / "research"
    / "ARC3_QWEN_COUNTERFACTUAL_DIRECTION_RUNTIMECHARS_CLASSIFIER_MERGE_FINAL.json"
)
CV_REPORT = (
    ROOT
    / "research"
    / "ARC3_QWEN_COUNTERFACTUAL_DIRECTION_RUNTIMECHARS_CLASSIFIER_CV.json"
)
DEFAULT_OUTPUT = (
    ROOT
    / "research"
    / "ARC3_QWEN_COUNTERFACTUAL_DIRECTION_DATASET_VALIDATION.json"
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate(model_dir: Path, output: Path) -> dict[str, Any]:
    metadata = json.loads(
        (model_dir / "dataset-metadata.json").read_text(encoding="utf-8")
    )
    merge = json.loads(MERGE_REPORT.read_text(encoding="utf-8"))
    cv = json.loads(CV_REPORT.read_text(encoding="utf-8"))
    required = {
        "config.json",
        "generation_config.json",
        "model.safetensors.index.json",
        "model-00001-of-00002.safetensors",
        "model-00002-of-00002.safetensors",
        "tokenizer.json",
        "tokenizer_config.json",
        "special_tokens_map.json",
        "vocab.json",
        "merges.txt",
        "added_tokens.json",
    }
    actual = {
        path.name for path in model_dir.iterdir() if path.is_file()
    }
    file_checks = {}
    for name in sorted(required & actual):
        path = model_dir / name
        report_row = merge.get("files", {}).get(name, {})
        size = path.stat().st_size
        digest = _sha256(path)
        file_checks[name] = {
            "bytes": size,
            "sha256": digest,
            "merge_size_match": report_row.get("bytes") == size,
            "merge_hash_match": report_row.get("sha256") == digest,
        }
    trained = cv["trained_oof"]
    zero_shot = cv["zero_shot_matched"]
    checks = {
        "dataset_id_exact": metadata.get("id")
        == "intoxicatinglips/arc3-qwen-counterfactual-direction-v2",
        "required_files_present": required <= actual,
        "no_symlinks": not any(
            path.is_symlink() for path in model_dir.iterdir()
        ),
        "merge_hashes_match": all(
            row["merge_size_match"] and row["merge_hash_match"]
            for row in file_checks.values()
        ),
        "cv_improves_top1": trained["top1"] > zero_shot["top1"],
        "cv_improves_top2": (
            trained["top2_recall"] > zero_shot["top2_recall"]
        ),
        "cv_game_wins_exceed_losses": (
            trained["game_win_tie_loss"]["win"]
            > trained["game_win_tie_loss"]["loss"]
        ),
        "cv_top1_above_random": trained["top1"] > trained["random_hit"],
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "model_dir": str(model_dir.resolve()),
        "metadata": metadata,
        "required_files": sorted(required),
        "files": file_checks,
        "metrics": {
            "trained_oof": trained,
            "zero_shot_matched": zero_shot,
        },
        "checks": checks,
        "ok": all(checks.values()),
        "claim_boundary": (
            "Dataset packaging and model-selection evidence only. Remote "
            "mounting, complete-game dev, and scoring remain unverified."
        ),
    }
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    report = validate(DEFAULT_MODEL, DEFAULT_OUTPUT)
    print(
        json.dumps(
            {
                "ok": report["ok"],
                "checks": report["checks"],
                "metrics": {
                    "trained_top1": report["metrics"]["trained_oof"]["top1"],
                    "trained_top2": report["metrics"]["trained_oof"][
                        "top2_recall"
                    ],
                },
            },
            indent=2,
            sort_keys=True,
        )
    )
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
