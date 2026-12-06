"""Merge a trained ARC3 Qwen LoRA adapter into a standalone inference model."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from src.benchmark_arc3_qwen_planner import DEFAULT_MODEL


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ADAPTER = ROOT / "models" / "arc3_qwen3_1_7b_action_lora_final"
DEFAULT_OUTPUT = ROOT / "models" / "arc3_qwen3_1_7b_action_advisor_final_merged"
DEFAULT_REPORT = ROOT / "research" / "ARC3_QWEN_ACTION_LORA_MERGE_FINAL.json"


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--adapter", type=Path, default=DEFAULT_ADAPTER)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()

    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(args.base_model, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(
        args.base_model,
        local_files_only=True,
        torch_dtype=torch.bfloat16,
        low_cpu_mem_usage=True,
    )
    model = PeftModel.from_pretrained(model, args.adapter, is_trainable=False)
    model = model.merge_and_unload()
    model.eval()
    args.output.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(
        args.output,
        safe_serialization=True,
        max_shard_size="2GB",
    )
    tokenizer.save_pretrained(args.output)

    files = {}
    for path in sorted(args.output.rglob("*")):
        if path.is_file():
            files[str(path.relative_to(args.output))] = {
                "bytes": path.stat().st_size,
                "sha256": file_sha256(path),
            }
    report = {
        "schema_version": 1,
        "created_by": "merge_arc3_qwen_action_lora",
        "base_model": str(args.base_model),
        "adapter": str(args.adapter),
        "merged_model": str(args.output),
        "files": files,
        "claim_boundary": (
            "The merged model is a fixed inference artifact. Its validation is "
            "the recorded game-held-out action screen, not a hidden score."
        ),
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
