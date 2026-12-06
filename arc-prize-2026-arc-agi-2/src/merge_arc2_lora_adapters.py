"""Merge compatible ARC2 LoRA adapters with a deterministic weighted average."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Mapping, Sequence

import torch
from safetensors.torch import load_file, save_file


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def weighted_average(
    states: Sequence[Mapping[str, torch.Tensor]],
    weights: Sequence[float] | None = None,
) -> dict[str, torch.Tensor]:
    if not states:
        raise ValueError("at least one adapter state is required")
    if weights is None:
        weights = [1.0] * len(states)
    if len(weights) != len(states) or any(weight <= 0 for weight in weights):
        raise ValueError("weights must be positive and match adapter count")
    keys = set(states[0])
    if any(set(state) != keys for state in states[1:]):
        raise ValueError("adapter key sets differ")
    total = float(sum(weights))
    merged = {}
    for key in sorted(keys):
        reference = states[0][key]
        if reference.dtype.is_floating_point is False:
            raise ValueError(f"adapter tensor is not floating point: {key}")
        for state in states[1:]:
            tensor = state[key]
            if tensor.shape != reference.shape or tensor.dtype != reference.dtype:
                raise ValueError(
                    f"adapter signature differs for {key}: "
                    f"{tuple(tensor.shape)}/{tensor.dtype} vs "
                    f"{tuple(reference.shape)}/{reference.dtype}"
                )
        value = torch.zeros_like(reference, dtype=torch.float32)
        for state, weight in zip(states, weights, strict=True):
            value.add_(
                state[key].to(dtype=torch.float32),
                alpha=weight / total,
            )
        merged[key] = value.to(dtype=reference.dtype).contiguous().cpu()
    return merged


def merge(
    adapters: Sequence[Path],
    output_dir: Path,
    weights: Sequence[float] | None = None,
) -> dict:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise RuntimeError(f"output directory is not empty: {output_dir}")
    adapter_files = [adapter / "adapter_model.safetensors" for adapter in adapters]
    missing = [str(path) for path in adapter_files if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"missing adapter files: {missing}")
    states = [load_file(path) for path in adapter_files]
    merged = weighted_average(states, weights)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "adapter_model.safetensors"
    temporary = output_path.with_suffix(".tmp")
    save_file(merged, temporary)
    os.replace(temporary, output_path)
    manifest = {
        "schema_version": 1,
        "method": "weighted_lora_average",
        "sources": [
            {
                "adapter": str(adapter.resolve()),
                "adapter_file": str(adapter_file.resolve()),
                "sha256": _sha256(adapter_file),
                "weight": (
                    float(weights[index])
                    if weights is not None
                    else 1.0
                ),
            }
            for index, (adapter, adapter_file) in enumerate(
                zip(adapters, adapter_files, strict=True)
            )
        ],
        "output": str(output_path.resolve()),
        "bytes": output_path.stat().st_size,
        "sha256": _sha256(output_path),
        "tensor_count": len(merged),
        "parameter_count": int(
            sum(tensor.numel() for tensor in merged.values())
        ),
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--adapter", type=Path, action="append", required=True)
    parser.add_argument("--weights")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    weights = None
    if args.weights:
        weights = [float(item) for item in args.weights.split(",")]
    print(
        json.dumps(
            merge(
                [adapter.resolve() for adapter in args.adapter],
                args.output_dir.resolve(),
                weights,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
