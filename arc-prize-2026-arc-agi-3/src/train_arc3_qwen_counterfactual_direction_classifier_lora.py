"""Game-disjoint listwise LoRA training for effective direction ranking."""

from __future__ import annotations

import argparse
import gc
import json
import math
import random
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.eval_arc3_qwen_counterfactual_direction import SYSTEM_PROMPT
from src.train_arc3_qwen_counterfactual_direction_lora import (
    _evaluate,
    _load_records,
    _metrics,
    make_game_folds,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "datasets" / "arc3_counterfactual_direction_v1"
DEFAULT_MODEL = ROOT / "models" / "arc3_qwen3_1_7b_action_advisor_final_merged"
DEFAULT_OUTPUT = ROOT / "models" / "arc3_qwen_counterfactual_direction_classifier_lora"
DEFAULT_REPORT = (
    ROOT / "research" / "ARC3_QWEN_COUNTERFACTUAL_DIRECTION_CLASSIFIER_CV.json"
)
DEFAULT_ZERO_SHOT = (
    ROOT / "research" / "ARC3_QWEN_COUNTERFACTUAL_DIRECTION_ZERO_SHOT.json"
)


def _encode_prompt(
    tokenizer: Any,
    record: dict[str, Any],
    max_length: int,
) -> Any:
    rendered = tokenizer.apply_chat_template(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": record["prompt"]},
        ],
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )
    encoded = tokenizer(
        rendered + '{"action":"',
        add_special_tokens=False,
        truncation=True,
        max_length=max_length,
    )
    if not encoded["input_ids"]:
        raise RuntimeError("empty prompt encoding")
    return encoded["input_ids"]


def _fit_fold(
    train_records: list[dict[str, Any]],
    test_records: list[dict[str, Any]],
    args: argparse.Namespace,
    fold: int,
) -> tuple[list[dict[str, Any]], dict[str, Any], Path]:
    import torch
    from peft import LoraConfig, TaskType, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.manual_seed(args.seed + fold)
    random.seed(args.seed + fold)
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True
    tokenizer = AutoTokenizer.from_pretrained(
        args.model_dir,
        local_files_only=True,
    )
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        args.model_dir,
        local_files_only=True,
        torch_dtype=torch.bfloat16,
        low_cpu_mem_usage=True,
    )
    model.config.use_cache = False
    if args.gradient_checkpointing:
        model.gradient_checkpointing_enable(
            gradient_checkpointing_kwargs={"use_reentrant": False}
        )
        model.enable_input_require_grads()
    peft_config = LoraConfig(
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
    model = get_peft_model(model, peft_config)
    model.to("cuda")
    model.train()
    trainable = [parameter for parameter in model.parameters() if parameter.requires_grad]
    optimizer = torch.optim.AdamW(
        trainable,
        lr=args.learning_rate,
        weight_decay=args.weight_decay,
        betas=(0.9, 0.95),
    )
    action_ids = {
        action: int(tokenizer.encode(action, add_special_tokens=False)[0])
        for action in ("UP", "DOWN", "LEFT", "RIGHT", "SPACE")
    }
    effective_batch = args.batch_size * args.gradient_accumulation
    steps_per_epoch = max(1, math.ceil(len(train_records) / effective_batch))
    total_steps = max(1, math.ceil(steps_per_epoch * args.epochs))
    scheduler = torch.optim.lr_scheduler.LambdaLR(
        optimizer,
        lambda step: min(
            1.0,
            (step + 1) / max(1, int(0.05 * total_steps)),
        ),
    )
    history = []
    started = time.time()
    optimizer_step = 0
    optimizer.zero_grad(set_to_none=True)
    for epoch in range(math.ceil(args.epochs)):
        ordered = list(train_records)
        random.Random(args.seed + fold * 100 + epoch).shuffle(ordered)
        if args.epochs < epoch + 1:
            ordered = ordered[: max(1, int(len(ordered) * (args.epochs - epoch)))]
        epoch_loss = 0.0
        batches = 0
        for offset in range(0, len(ordered), effective_batch):
            chunk = ordered[offset : offset + effective_batch]
            for batch_offset in range(0, len(chunk), args.batch_size):
                batch = chunk[batch_offset : batch_offset + args.batch_size]
                encoded = [
                    _encode_prompt(tokenizer, record, args.max_length)
                    for record in batch
                ]
                width = max(len(ids) for ids in encoded)
                input_ids, masks = [], []
                for ids in encoded:
                    padding = width - len(ids)
                    input_ids.append(
                        torch.tensor(
                            [tokenizer.pad_token_id] * padding + ids,
                            dtype=torch.long,
                        )
                    )
                    masks.append(
                        torch.tensor(
                            [0] * padding + [1] * len(ids),
                            dtype=torch.long,
                        )
                    )
                tensors = {
                    "input_ids": torch.stack(input_ids).to("cuda"),
                    "attention_mask": torch.stack(masks).to("cuda"),
                }
                with torch.autocast(device_type="cuda", dtype=torch.bfloat16):
                    logits = model(**tensors).logits[:, -1].float()
                losses = []
                for row_index, record in enumerate(batch):
                    valid = list(record["valid_actions"])
                    valid_ids = torch.tensor(
                        [action_ids[action] for action in valid],
                        device="cuda",
                        dtype=torch.long,
                    )
                    positive = set(record["positive_actions"])
                    target = torch.tensor(
                        [
                            1.0 / len(positive) if action in positive else 0.0
                            for action in valid
                        ],
                        device="cuda",
                        dtype=torch.float32,
                    )
                    log_probabilities = torch.log_softmax(
                        logits[row_index, valid_ids],
                        dim=-1,
                    )
                    losses.append(-(target * log_probabilities).sum())
                loss = torch.stack(losses).mean() / args.gradient_accumulation
                loss.backward()
                epoch_loss += float(loss.detach()) * args.gradient_accumulation
                batches += 1
            if batches % args.gradient_accumulation == 0:
                torch.nn.utils.clip_grad_norm_(trainable, 1.0)
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad(set_to_none=True)
                optimizer_step += 1
        if batches % args.gradient_accumulation:
            torch.nn.utils.clip_grad_norm_(trainable, 1.0)
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad(set_to_none=True)
            optimizer_step += 1
        row = {
            "epoch": epoch + 1,
            "mean_loss": epoch_loss / max(1, batches),
            "batches": batches,
            "optimizer_steps": optimizer_step,
            "elapsed_seconds": time.time() - started,
        }
        history.append(row)
        print(f"fold {fold}: {row}", flush=True)
    predictions = _evaluate(
        model,
        tokenizer,
        test_records,
        batch_size=args.eval_batch_size,
        max_length=args.max_length,
    )
    adapter_dir = args.output_dir / ("final" if fold == 99 else f"fold_{fold}")
    adapter_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(adapter_dir, safe_serialization=True)
    tokenizer.save_pretrained(adapter_dir)
    report = {
        "fold": fold,
        "train_games": sorted({record["game"] for record in train_records}),
        "test_games": sorted({record["game"] for record in test_records}),
        "train_states": len(train_records),
        "test_states": len(test_records),
        "history": history,
        "elapsed_seconds": time.time() - started,
    }
    del model, optimizer
    gc.collect()
    torch.cuda.empty_cache()
    return predictions, report, adapter_dir


def train(args: argparse.Namespace) -> dict[str, Any]:
    records = _load_records(args.dataset / "records.jsonl")
    if args.final_all_data:
        predictions, fold_report, adapter_dir = _fit_fold(
            records,
            [],
            args,
            99,
        )
        report = {
            "schema_version": 1,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "dataset": str(args.dataset.resolve()),
            "model_dir": str(args.model_dir.resolve()),
            "training_policy": (
                "Final all-data listwise LoRA adaptation after game-disjoint CV."
            ),
            "fold": fold_report,
            "adapter": str(adapter_dir),
            "in_sample_predictions": _metrics(predictions) if predictions else None,
            "claim_boundary": (
                "In-sample metrics are diagnostic. Game-disjoint CV is the "
                "selection evidence."
            ),
        }
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return report

    fold_by_game = make_game_folds(records, args.folds)
    zero_shot_rows = {}
    if args.zero_shot_report.is_file():
        zero_shot = json.loads(args.zero_shot_report.read_text(encoding="utf-8"))
        zero_shot_rows = {row["record_id"]: row for row in zero_shot["rows"]}
    oof_rows = []
    fold_reports = []
    adapters = []
    for fold in range(args.folds):
        test_records = [
            record for record in records if fold_by_game[record["game"]] == fold
        ]
        train_records = [
            record for record in records if fold_by_game[record["game"]] != fold
        ]
        predictions, fold_report, adapter_dir = _fit_fold(
            train_records,
            test_records,
            args,
            fold,
        )
        oof_rows.extend(predictions)
        fold_reports.append(fold_report)
        adapters.append(str(adapter_dir))
    zero_shot_test_rows = [
        zero_shot_rows[row["record_id"]]
        for row in oof_rows
        if row["record_id"] in zero_shot_rows
    ]
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(args.dataset.resolve()),
        "model_dir": str(args.model_dir.resolve()),
        "training_policy": (
            "Listwise game-disjoint LoRA adaptation from an existing merged "
            "Qwen3-1.7B advisor; no from-scratch training."
        ),
        "fold_by_game": fold_by_game,
        "folds": fold_reports,
        "adapters": adapters,
        "trained_oof": _metrics(oof_rows),
        "zero_shot_matched": (
            _metrics(zero_shot_test_rows) if zero_shot_test_rows else None
        ),
        "oof_rows": oof_rows,
        "claim_boundary": (
            "Immediate counterfactual board-change ranking only. Complete-game "
            "score remains unmeasured."
        ),
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--zero-shot-report", type=Path, default=DEFAULT_ZERO_SHOT)
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--epochs", type=float, default=2.0)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--eval-batch-size", type=int, default=4)
    parser.add_argument("--gradient-accumulation", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=5e-5)
    parser.add_argument("--weight-decay", type=float, default=0.01)
    parser.add_argument("--max-length", type=int, default=6144)
    parser.add_argument("--seed", type=int, default=20261030)
    parser.add_argument("--lora-rank", type=int, default=16)
    parser.add_argument("--lora-alpha", type=int, default=32)
    parser.add_argument("--lora-dropout", type=float, default=0.05)
    parser.add_argument("--gradient-checkpointing", action="store_true")
    parser.add_argument("--final-all-data", action="store_true")
    args = parser.parse_args()
    report = train(args)
    if args.final_all_data:
        print(
            json.dumps(
                {
                    "adapter": report["adapter"],
                    "in_sample_predictions": report["in_sample_predictions"],
                },
                indent=2,
                sort_keys=True,
            )
        )
        return
    print(
        json.dumps(
            {
                "trained_oof": report["trained_oof"],
                "zero_shot_matched": report["zero_shot_matched"],
                "folds": [
                    {
                        "fold": fold["fold"],
                        "test_games": fold["test_games"],
                        "elapsed_seconds": fold["elapsed_seconds"],
                    }
                    for fold in report["folds"]
                ],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
