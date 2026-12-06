"""LoRA adaptation of a local Qwen checkpoint for ARC-AGI-3 action proposals.

This is a deliberately bounded game-held-out experiment. It trains from an
existing pretrained checkpoint, never from random initialization, and exports a
small adapter for later inference-time evaluation.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import time
from pathlib import Path

from src.benchmark_arc3_qwen_planner import (
    DEFAULT_EVENTS,
    DEFAULT_MODEL,
    Case,
    load_cases,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "models" / "arc3_qwen3_1_7b_action_lora_v1"
DEFAULT_REPORT = ROOT / "research" / "ARC3_QWEN_ACTION_LORA_TRAIN_V1.json"
SYSTEM_PROMPT = (
    "You are a concise ARC-AGI-3 action planner. "
    "Return only the requested JSON object."
)


def _conversation(case: Case, *, answer: str | None) -> list[dict[str, str]]:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": case.prompt},
    ]
    if answer is not None:
        messages.append(
            {"role": "assistant", "content": json.dumps({"action": answer})}
        )
    return messages


def _encode_example(tokenizer, case: Case, max_length: int):
    import torch

    prefix = tokenizer.apply_chat_template(
        _conversation(case, answer=None),
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )
    full = tokenizer.apply_chat_template(
        _conversation(case, answer=case.target_action),
        tokenize=False,
        add_generation_prompt=False,
        enable_thinking=False,
    )
    prefix_ids = tokenizer(
        prefix, add_special_tokens=False, truncation=True, max_length=max_length
    )["input_ids"]
    full_ids = tokenizer(
        full, add_special_tokens=False, truncation=True, max_length=max_length
    )["input_ids"]
    if len(full_ids) <= len(prefix_ids):
        raise RuntimeError("The assistant target was truncated away")
    labels = [-100] * len(prefix_ids) + full_ids[len(prefix_ids) :]
    return torch.tensor(full_ids, dtype=torch.long), torch.tensor(
        labels, dtype=torch.long
    )


def _collate(tokenizer, examples, max_length: int):
    import torch

    encoded = [_encode_example(tokenizer, case, max_length) for case in examples]
    width = max(len(ids) for ids, _ in encoded)
    input_ids, labels, masks = [], [], []
    pad_id = tokenizer.pad_token_id
    for ids, target in encoded:
        padding = width - len(ids)
        input_ids.append(torch.cat([ids, torch.full((padding,), pad_id, dtype=torch.long)]))
        labels.append(torch.cat([target, torch.full((padding,), -100, dtype=torch.long)]))
        masks.append(torch.cat([torch.ones(len(ids), dtype=torch.long), torch.zeros(padding, dtype=torch.long)]))
    return {
        "input_ids": torch.stack(input_ids).to("cuda"),
        "attention_mask": torch.stack(masks).to("cuda"),
        "labels": torch.stack(labels).to("cuda"),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events-dir", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--train-games", nargs="*")
    parser.add_argument(
        "--holdout-games",
        nargs="*",
        default=["sk48", "ka59", "ls20", "re86", "bp35"],
    )
    parser.add_argument("--train-per-game", type=int, default=120)
    parser.add_argument("--eval-per-game", type=int, default=20)
    parser.add_argument("--epochs", type=float, default=2.0)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--gradient-accumulation", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument("--weight-decay", type=float, default=0.01)
    parser.add_argument("--max-length", type=int, default=3072)
    parser.add_argument("--seed", type=int, default=20261030)
    parser.add_argument("--lora-rank", type=int, default=16)
    parser.add_argument("--lora-alpha", type=int, default=32)
    parser.add_argument("--lora-dropout", type=float, default=0.05)
    parser.add_argument("--gradient-checkpointing", action="store_true")
    parser.add_argument("--allow-empty-eval", action="store_true")
    args = parser.parse_args()

    import torch
    from peft import LoraConfig, TaskType, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.manual_seed(args.seed)
    random.seed(args.seed)
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True

    all_games = {
        path.name.split("-", 1)[0]
        for path in args.events_dir.glob("*.jsonl")
    }
    holdout_games = set(args.holdout_games)
    train_games = set(args.train_games or (all_games - holdout_games))
    if train_games & holdout_games:
        raise ValueError("Training and holdout game sets overlap")

    train_cases = load_cases(
        args.events_dir,
        per_game=args.train_per_game,
        seed=args.seed,
        games=train_games,
    )
    eval_cases = load_cases(
        args.events_dir,
        per_game=args.eval_per_game,
        seed=args.seed + 1,
        games=holdout_games,
    )
    if not train_cases or (not eval_cases and not args.allow_empty_eval):
        raise RuntimeError("Training or held-out case set is empty")

    tokenizer = AutoTokenizer.from_pretrained(args.model_dir, local_files_only=True)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        args.model_dir,
        local_files_only=True,
        torch_dtype=torch.bfloat16,
        low_cpu_mem_usage=True,
    )
    if args.gradient_checkpointing:
        model.gradient_checkpointing_enable(
            gradient_checkpointing_kwargs={"use_reentrant": False}
        )
        model.enable_input_require_grads()
    config = LoraConfig(
        task_type=TaskType.CAUSAL_LM,
        r=args.lora_rank,
        lora_alpha=args.lora_alpha,
        lora_dropout=args.lora_dropout,
        bias="none",
        target_modules=[
            "q_proj",
            "k_proj",
            "v_proj",
            "o_proj",
            "gate_proj",
            "up_proj",
            "down_proj",
        ],
    )
    model = get_peft_model(model, config)
    model.to("cuda")
    model.train()

    effective_batch = args.batch_size * args.gradient_accumulation
    steps_per_epoch = math.ceil(len(train_cases) / effective_batch)
    total_steps = max(1, math.ceil(steps_per_epoch * args.epochs))
    trainable = [param for param in model.parameters() if param.requires_grad]
    optimizer = torch.optim.AdamW(
        trainable,
        lr=args.learning_rate,
        weight_decay=args.weight_decay,
        betas=(0.9, 0.95),
    )
    scheduler = torch.optim.lr_scheduler.LambdaLR(
        optimizer,
        lambda step: min(1.0, (step + 1) / max(1, int(0.03 * total_steps))),
    )

    started = time.time()
    history = []
    optimizer.zero_grad(set_to_none=True)
    optimizer_step = 0
    for epoch in range(math.ceil(args.epochs)):
        epoch_cases = list(train_cases)
        random.Random(args.seed + epoch).shuffle(epoch_cases)
        epoch_loss = 0.0
        batches_in_epoch = 0
        for offset in range(0, len(epoch_cases), effective_batch):
            chunk = epoch_cases[offset : offset + effective_batch]
            if args.epochs < epoch + 1:
                remaining = args.epochs - epoch
                chunk = chunk[: max(1, int(len(chunk) * remaining))]
            for batch_offset in range(0, len(chunk), args.batch_size):
                batch = chunk[batch_offset : batch_offset + args.batch_size]
                tensors = _collate(tokenizer, batch, args.max_length)
                with torch.autocast(device_type="cuda", dtype=torch.bfloat16):
                    output = model(**tensors)
                    loss = output.loss / args.gradient_accumulation
                loss.backward()
                epoch_loss += float(loss.detach()) * args.gradient_accumulation
                batches_in_epoch += 1
            if batches_in_epoch % args.gradient_accumulation == 0:
                torch.nn.utils.clip_grad_norm_(trainable, 1.0)
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad(set_to_none=True)
                optimizer_step += 1
                if optimizer_step % 10 == 0:
                    print(
                        f"train step {optimizer_step}/{total_steps} "
                        f"loss={epoch_loss / max(1, batches_in_epoch):.4f}",
                        flush=True,
                    )
        if batches_in_epoch % args.gradient_accumulation:
            torch.nn.utils.clip_grad_norm_(trainable, 1.0)
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad(set_to_none=True)
            optimizer_step += 1
        row = {
            "epoch": epoch + 1,
            "mean_loss": epoch_loss / max(1, batches_in_epoch),
            "batches": batches_in_epoch,
            "optimizer_steps": optimizer_step,
            "elapsed_seconds": time.time() - started,
        }
        history.append(row)
        print(row, flush=True)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(args.output_dir, safe_serialization=True)
    tokenizer.save_pretrained(args.output_dir)
    report = {
        "schema_version": 1,
        "created_by": "train_arc3_qwen_action_lora",
        "base_checkpoint": str(args.model_dir),
        "adapter": str(args.output_dir),
        "training_policy": (
            "LoRA adaptation from an existing pretrained Qwen3-1.7B checkpoint; "
            "no from-scratch training and no synthetic environment labels."
        ),
        "train_games": sorted(train_games),
        "holdout_games": sorted(holdout_games),
        "train_cases": len(train_cases),
        "holdout_cases_for_training_screen": len(eval_cases),
        "seed": args.seed,
        "epochs": args.epochs,
        "effective_batch": effective_batch,
        "max_length": args.max_length,
        "trainable_parameters": sum(param.numel() for param in trainable),
        "total_parameters": sum(param.numel() for param in model.parameters()),
        "history": history,
        "elapsed_seconds": time.time() - started,
        "claim_boundary": (
            "Action imitation on public traces only. Complete-game performance "
            "and hidden-test transfer remain unmeasured."
        ),
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
