"""Train the short global ARC2 meta-SFT LoRA pilot."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

import torch
from datasets import Dataset
from safetensors.torch import load_file, save_file

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"
if str(WORK) not in sys.path:
    sys.path.insert(0, str(WORK))

from arc_solver import (  # noqa: E402
    FastLanguageModel,
    QwenDataCollatorForCompletionOnlyLM,
    UnslothFixedTrainer,
    UnslothTrainingArguments,
    get_peft_model_state_dict,
    set_peft_model_state_dict,
)


MODEL = ROOT / "models" / "qwen3_4b_grids15_sft139"
DATASET = ROOT / "research" / "arc2_global_meta_sft" / "train.jsonl"
DEFAULT_OUTPUT = ROOT / "models" / "arc2_global_meta_sft_rank256"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def train(
    output_dir: Path,
    *,
    max_steps: int,
    learning_rate: float,
    init_adapter: Path | None = None,
    seed: int = 42,
) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    if any(output_dir.iterdir()):
        raise RuntimeError("global SFT output directory is not empty")
    rows = [
        json.loads(line)
        for line in DATASET.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not rows:
        raise RuntimeError("global SFT dataset is empty")
    if max_steps > len(rows):
        raise RuntimeError("max_steps exceeds one-epoch sample count")
    dataset = Dataset.from_list(
        [{"text": row["text"]} for row in rows]
    )
    max_seq_length = 8192
    peft_params = dict(
        r=256,
        target_modules=[
            "q_proj",
            "k_proj",
            "v_proj",
            "o_proj",
            "gate_proj",
            "up_proj",
            "down_proj",
            "embed_tokens",
            "lm_head",
        ],
        lora_alpha=32,
        lora_dropout=0.0,
        bias="none",
        use_gradient_checkpointing=False,
        random_state=seed,
        use_rslora=True,
        loftq_config=None,
    )
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=str(MODEL),
        full_finetuning=False,
        load_in_4bit=False,
        local_files_only=True,
        use_gradient_checkpointing=False,
        max_seq_length=max_seq_length,
    )
    model = FastLanguageModel.get_peft_model(model, **peft_params)
    if init_adapter is not None:
        adapter_path = init_adapter / "adapter_model.safetensors"
        if not adapter_path.is_file():
            raise FileNotFoundError(f"missing initial adapter: {adapter_path}")
        expected = get_peft_model_state_dict(model, adapter_name="default")
        initial = load_file(adapter_path)
        expected_signatures = {
            name: (tuple(tensor.shape), tensor.dtype)
            for name, tensor in expected.items()
        }
        actual_signatures = {
            name: (tuple(tensor.shape), tensor.dtype)
            for name, tensor in initial.items()
        }
        if expected_signatures != actual_signatures:
            raise RuntimeError(
                "initial adapter keys, shapes or dtypes do not match"
            )
        set_peft_model_state_dict(
            model,
            initial,
            adapter_name="default",
        )
    for name, parameter in model.named_parameters():
        if parameter.dtype == torch.float32:
            parameter.data = parameter.data.to(torch.bfloat16)
    model = FastLanguageModel.for_training(model)

    collator = QwenDataCollatorForCompletionOnlyLM(
        tokenizer=tokenizer,
        mlm=False,
    )
    arguments = UnslothTrainingArguments(
        per_device_train_batch_size=1,
        gradient_accumulation_steps=1,
        num_train_epochs=1,
        max_steps=max_steps,
        warmup_steps=max(5, max_steps // 20),
        max_grad_norm=1.0,
        learning_rate=learning_rate,
        optim="adamw_torch",
        weight_decay=0.0,
        lr_scheduler_type="cosine",
        seed=seed,
        data_seed=seed,
        report_to="none",
        save_strategy="no",
        eval_strategy="no",
        logging_strategy="steps",
        logging_steps=10,
        fp16=False,
        bf16=True,
        dataloader_num_workers=0,
        gradient_checkpointing=False,
        remove_unused_columns=True,
    )
    trainer = UnslothFixedTrainer(
        model=model,
        tokenizer=tokenizer,
        data_collator=collator,
        train_dataset=dataset,
        dataset_text_field="text",
        max_seq_length=max_seq_length,
        args=arguments,
    )
    start = time.time()
    stats = trainer.train()
    elapsed = time.time() - start
    model = trainer.accelerator.unwrap_model(
        model,
        keep_fp32_wrapper=False,
    )
    state = get_peft_model_state_dict(
        model,
        adapter_name="default",
    )
    cpu_state = {
        name: tensor.detach().cpu().contiguous()
        for name, tensor in state.items()
    }
    adapter_path = output_dir / "adapter_model.safetensors"
    save_file(cpu_state, adapter_path)
    parameter_count = sum(
        tensor.numel() for tensor in cpu_state.values()
    )
    manifest = {
        "schema_version": 1,
        "model": str(MODEL),
        "dataset": str(DATASET),
        "dataset_sha256": _sha256(DATASET),
        "samples": len(rows),
        "max_steps": max_steps,
        "learning_rate": learning_rate,
        "init_adapter": str(init_adapter.resolve()) if init_adapter else None,
        "init_adapter_sha256": (
            _sha256(init_adapter / "adapter_model.safetensors")
            if init_adapter
            else None
        ),
        "seed": seed,
        "lora_rank": 256,
        "lora_alpha": 32,
        "target_modules": peft_params["target_modules"],
        "global_step": int(stats.global_step),
        "training_loss": float(stats.training_loss),
        "elapsed_seconds": elapsed,
        "train_samples_per_second": float(stats.metrics.get("train_samples_per_second", 0.0)),
        "adapter_path": str(adapter_path),
        "adapter_bytes": adapter_path.stat().st_size,
        "adapter_sha256": _sha256(adapter_path),
        "adapter_parameter_count": parameter_count,
        "adapter_tensor_count": len(cpu_state),
        "gpu_peak_memory_mb": int(torch.cuda.max_memory_allocated() // 1024**2),
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-steps", type=int, default=256)
    parser.add_argument("--learning-rate", type=float, default=3e-5)
    parser.add_argument("--init-adapter", type=Path)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    env_updates = {
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "HF_DATASETS_OFFLINE": "1",
        "UNSLOTH_DISABLE_STATISTICS": "1",
        "OMP_NUM_THREADS": "12",
        "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
    }
    os.environ.update(env_updates)
    print(
        json.dumps(
            train(
                args.output.resolve(),
                max_steps=args.max_steps,
                learning_rate=args.learning_rate,
                init_adapter=(
                    args.init_adapter.resolve()
                    if args.init_adapter is not None
                    else None
                ),
                seed=args.seed,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
