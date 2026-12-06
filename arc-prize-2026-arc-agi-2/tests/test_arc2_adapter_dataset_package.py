from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "kaggle_datasets" / "arc2_nabidnur_sft_rot4_r256"
UPLOAD = ROOT / "kaggle_datasets" / "arc2_nabidnur_sft_rot4_r256_upload"


def test_adapter_dataset_package() -> None:
    metadata = json.loads(
        (DATASET / "dataset-metadata.json").read_text(encoding="utf-8")
    )
    assert metadata["id"] == (
        "intoxicatinglips/arc2-nabidnur-sft-rot4-r256"
    )
    assert metadata["isPrivate"] is True
    adapter = DATASET / "adapter_model.safetensors"
    digest = hashlib.sha256()
    with adapter.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    assert digest.hexdigest() == (
        "e975ff4847fba125b210546ea9090d4466fabab22828dc108eb37b49ac3b8546"
    )
    compressed = UPLOAD / "adapter_model.safetensors.gz"
    digest = hashlib.sha256()
    with compressed.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    assert digest.hexdigest() == (
        "fddba4b90ea045ebe74b22e17fd8b00bc185fc7d0f15698b7da4981b0b3b36ac"
    )
