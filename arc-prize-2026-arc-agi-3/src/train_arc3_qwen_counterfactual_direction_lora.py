"""Game-disjoint LoRA training for counterfactual direction selection."""

from __future__ import annotations

import argparse
import collections
import gc
import hashlib
import json
import math
import random
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "datasets" / "arc3_counterfactual_direction_v1"
DEFAULT_MODEL = ROOT / "models" / "arc3_qwen3_1_7b_action_advisor_final_merged"
DEFAULT_OUTPUT = ROOT / "models" / "arc3_qwen_counterfactual_direction_lora"
DEFAULT_REPORT = (
    ROOT / "research" / "ARC3_QWEN_COUNTERFACTUAL_DIRECTION_LORA_CV.json"
)
DEFAULT_ZERO_SHOT = (
    ROOT / "research" / "ARC3_QWEN_COUNTERFACTUAL_DIRECTION_ZERO_SHOT.json"
)
SYSTEM_PROMPT = (
    "You are a concise ARC-AGI-3 action planner. "
    "Return only the requested JSON object."
)


def _load_records(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def make_game_folds(
    records: list[dict[str, Any]],
    n_splits: int,
) -> dict[str, int]:
    counts = collections.Counter(record["game"] for record in records)
    loads = [0] * n_splits
    assignment = {}
    for game, count in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
        fold = min(range(n_splits), key=lambda index: (loads[index], index))
        assignment[game] = fold
        loads[fold] += count
    return assignment


def _encode_example(
    tokenizer: Any,
    record: dict[str, Any],
    target: str,
    max_length: int,
) -> tuple[Any, Any]:
    import torch

    prompt_messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": record["prompt"]},
    ]
    prefix = tokenizer.apply_chat_template(
        prompt_messages,
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )
    full = tokenizer.apply_chat_template(
        [
            *prompt_messages,
            {
                "role": "assistant",
                "content": json.dumps({"action": target}),
            },
        ],
        tokenize=False,
        add_generation_prompt=False,
        enable_thinking=False,
    )
    prefix_ids = tokenizer(
        prefix,
        add_special_tokens=False,
        truncation=True,
        max_length=max_length,
    )["input_ids"]
    full_ids = tokenizer(
        full,
        add_special_tokens=False,
        truncation=True,
        max_length=max_length,
    )["input_ids"]
    if len(full_ids) <= len(prefix_ids):
        raise RuntimeError("assistant target was truncated away")
    labels = [-100] * len(prefix_ids) + full_ids[len(prefix_ids) :]
    return (
        torch.tensor(full_ids, dtype=torch.long),
        torch.tensor(labels, dtype=torch.long),
    )


def _choose_target(record: dict[str, Any], epoch: int) -> str:
    positives = sorted(record["positive_actions"])
    digest = hashlib.sha256(record["record_id"].encode()).hexdigest()
    offset = int(digest[:8], 16)
    return positives[(offset + epoch) % len(positives)]


def _evaluate(
    model: Any,
    tokenizer: Any,
    records: list[dict[str, Any]],
    *,
    batch_size: int,
    max_length: int,
) -> list[dict[str, Any]]:
    import torch

    model.eval()
    action_ids = {
        action: int(tokenizer.encode(action, add_special_tokens=False)[0])
        for action in ("UP", "DOWN", "LEFT", "RIGHT", "SPACE")
    }
    prompts = []
    for record in records:
        rendered = tokenizer.apply_chat_template(
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": record["prompt"]},
            ],
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=False,
        )
        prompts.append(rendered + '{"action":"')
    rows = []
    for offset in range(0, len(records), batch_size):
        batch_records = records[offset : offset + batch_size]
        inputs = tokenizer(
            prompts[offset : offset + batch_size],
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=max_length,
        ).to("cuda")
        with torch.inference_mode():
            logits = model(**inputs).logits[:, -1].float()
        for row_index, record in enumerate(batch_records):
            valid = list(record["valid_actions"])
            valid_ids = [action_ids[action] for action in valid]
            probabilities = torch.softmax(
                logits[row_index, valid_ids],
                dim=-1,
            )
            order = probabilities.argsort(descending=True).tolist()
            actions = [valid[index] for index in order]
            values = probabilities[order].tolist()
            rows.append(
                {
                    "record_id": record["record_id"],
                    "game": record["game"],
                    "level": record["level"],
                    "positive_actions": record["positive_actions"],
                    "valid_actions": valid,
                    "prediction": actions[0],
                    "top2": actions[:2],
                    "probabilities": dict(zip(actions, values)),
                    "margin": (
                        values[0] - values[1]
                        if len(values) > 1
                        else 1.0
                    ),
                }
            )
    return rows


def _metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"states": 0}
    by_game = collections.defaultdict(list)
    for row in rows:
        by_game[row["game"]].append(row)
    per_game = {}
    deltas = []
    for game, game_rows in sorted(by_game.items()):
        top1 = sum(
            row["prediction"] in row["positive_actions"]
            for row in game_rows
        ) / len(game_rows)
        random_hit = sum(
            len(row["positive_actions"]) / len(row["valid_actions"])
            for row in game_rows
        ) / len(game_rows)
        per_game[game] = {
            "states": len(game_rows),
            "top1": top1,
            "random_hit": random_hit,
            "delta": top1 - random_hit,
        }
        deltas.append(top1 - random_hit)
    wins = sum(delta > 1e-12 for delta in deltas)
    losses = sum(delta < -1e-12 for delta in deltas)
    return {
        "states": len(rows),
        "games": len(by_game),
        "top1": sum(
            row["prediction"] in row["positive_actions"] for row in rows
        )
        / len(rows),
        "top2_recall": sum(
            bool(set(row["top2"]) & set(row["positive_actions"]))
            for row in rows
        )
        / len(rows),
        "random_hit": sum(
            len(row["positive_actions"]) / len(row["valid_actions"])
            for row in rows
        )
        / len(rows),
        "mean_game_delta": sum(deltas) / len(deltas),
        "game_win_tie_loss": {
            "win": wins,
            "tie": len(deltas) - wins - losses,
            "loss": losses,
        },
        "per_game": per_game,
    }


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
                    _encode_example(
                        tokenizer,
                        record,
                        _choose_target(record, epoch),
                        args.max_length,
                    )
                    for record in batch
                ]
                width = max(len(ids) for ids, _ in encoded)
                input_ids, labels, masks = [], [], []
                for ids, target in encoded:
                    padding = width - len(ids)
                    input_ids.append(
                        torch.cat(
                            [
                                ids,
                                torch.full(
                                    (padding,),
                                    tokenizer.pad_token_id,
                                    dtype=torch.long,
                                ),
                            ]
                        )
                    )
                    labels.append(
                        torch.cat(
                            [
                                target,
                                torch.full(
                                    (padding,),
                                    -100,
                                    dtype=torch.long,
                                ),
                            ]
                        )
                    )
                    masks.append(
                        torch.cat(
                            [
                                torch.ones(len(ids), dtype=torch.long),
                                torch.zeros(padding, dtype=torch.long),
                            ]
                        )
                    )
                tensors = {
                    "input_ids": torch.stack(input_ids).to("cuda"),
                    "attention_mask": torch.stack(masks).to("cuda"),
                    "labels": torch.stack(labels).to("cuda"),
                }
                with torch.autocast(device_type="cuda", dtype=torch.bfloat16):
                    loss = model(**tensors).loss / args.gradient_accumulation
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
    adapter_dir = args.output_dir / (
        "final" if fold == 99 else f"fold_{fold}"
    )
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
                "Final all-data LoRA adaptation after game-disjoint CV. "
                "No hidden data and no from-scratch model training."
            ),
            "fold": fold_report,
            "adapter": str(adapter_dir),
            "in_sample_predictions": _metrics(predictions) if predictions else None,
            "claim_boundary": (
                "Final adapter selected only after game-disjoint CV. In-sample "
                "metrics are diagnostic and are not held-out evidence."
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
        zero_shot_rows = {
            row["record_id"]: row for row in zero_shot["rows"]
        }
    oof_rows = []
    fold_reports = []
    adapters = []
    for fold in range(args.folds):
        test_records = [
            record
            for record in records
            if fold_by_game[record["game"]] == fold
        ]
        train_records = [
            record
            for record in records
            if fold_by_game[record["game"]] != fold
        ]
        predictions, report, adapter_dir = _fit_fold(
            train_records,
            test_records,
            args,
            fold,
        )
        oof_rows.extend(predictions)
        fold_reports.append(report)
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
            "LoRA adaptation from an existing merged Qwen3-1.7B advisor; "
            "game-disjoint folds; no from-scratch model training."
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
            "Immediate counterfactual board-change action ranking only. "
            "Complete-game score and hidden-test transfer remain unmeasured."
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
    parser.add_argument("--max-length", type=int, default=3072)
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
                        "train_states": fold["train_states"],
                        "test_states": fold["test_states"],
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
