"""Matched local Qwen proxy for the tree-advisor prompt intervention.

Both arms use the same checkpoint, tokenizer, board prompt, parser, and greedy
decoding. The treatment changes only the advisory line inserted immediately
before the output-format instruction.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from src.arc3_qwen_action_advisor import _normalize_action


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "datasets" / "arc3_public_noop_direction_v1"
DEFAULT_OOF = (
    ROOT / "research" / "ARC3_COUNTERFACTUAL_DIRECTION_EFFECT_TREES_V4_CV.json"
)
DEFAULT_MODEL = ROOT / "external" / "models" / "qwen3_1_7b"
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_TREE_PROMPT_PROXY_QWEN_20261030.json"
)
ACTIONS = ("UP", "DOWN", "LEFT", "RIGHT", "SPACE")
JSON_RE = re.compile(r"\{.*?\}", re.DOTALL)
ACTION_RE = re.compile(r"\b(UP|DOWN|LEFT|RIGHT|SPACE)\b", re.IGNORECASE)


def _records(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in (path / "records.jsonl").read_text(
            encoding="utf-8"
        ).splitlines()
        if line.strip()
    ]


def _parse_action(text: str, valid_actions: list[str]) -> str:
    match = JSON_RE.search(text)
    if match:
        try:
            payload = json.loads(match.group(0))
            action = _normalize_action(payload.get("action"))
            if action in valid_actions:
                return action
        except (TypeError, ValueError, json.JSONDecodeError):
            pass
    match = ACTION_RE.search(text)
    action = match.group(1).upper() if match else ""
    return action if action in valid_actions else ""


def _safe_top2(record: dict[str, Any], row: dict[str, Any]) -> list[str]:
    last = (
        _normalize_action(record["recent_actions"][-1])
        if record.get("recent_actions")
        else ""
    )
    ranked = sorted(
        record["valid_actions"],
        key=lambda action: (
            -float(row["probabilities"][action]),
            record["valid_actions"].index(action),
        ),
    )
    return [action for action in ranked if action != last][:2]


def _treatment_prompt(prompt: str, actions: list[str]) -> str:
    ordered = ", then ".join(actions)
    line = (
        "Local counterfactual direction prior "
        "(low-frequency private prior; may be wrong): "
        f"prefer {ordered}. Ignore it if stronger observed evidence points "
        "elsewhere."
    )
    marker = "Return only JSON:"
    if marker not in prompt:
        raise ValueError("prompt output instruction changed")
    return prompt.replace(marker, line + "\n\n" + marker, 1)


def _metrics(rows: list[dict[str, Any]], arm: str) -> dict[str, Any]:
    by_game = defaultdict(list)
    for row in rows:
        by_game[row["game"]].append(row)
    output = {}
    for game, game_rows in sorted(by_game.items()):
        output[game] = {
            "states": len(game_rows),
            "accuracy": statistics.mean(
                row[f"{arm}_action"] in row["positive_actions"]
                for row in game_rows
            ),
            "invalid": sum(not row[f"{arm}_action"] for row in game_rows),
            "top2_adherence": (
                statistics.mean(
                    row[f"{arm}_action"] in row["advice_actions"]
                    for row in game_rows
                )
                if arm == "treatment"
                else None
            ),
        }
    return {
        "states": len(rows),
        "games": len(by_game),
        "sample_accuracy": statistics.mean(
            row[f"{arm}_action"] in row["positive_actions"]
            for row in rows
        ),
        "game_macro_accuracy": statistics.mean(
            game["accuracy"] for game in output.values()
        ),
        "invalid": sum(not row[f"{arm}_action"] for row in rows),
        "top2_adherence": (
            statistics.mean(
                row[f"{arm}_action"] in row["advice_actions"]
                for row in rows
            )
            if arm == "treatment"
            else None
        ),
        "per_game": output,
    }


def _bootstrap_ci(
    rows: list[dict[str, Any]],
    *,
    seed: int = 20261030,
    repeats: int = 10000,
) -> list[float]:
    by_game = defaultdict(list)
    for row in rows:
        by_game[row["game"]].append(
            int(row["treatment_action"] in row["positive_actions"])
            - int(row["base_action"] in row["positive_actions"])
        )
    game_means = np.asarray(
        [statistics.mean(by_game[game]) for game in sorted(by_game)],
        dtype=float,
    )
    rng = np.random.default_rng(seed)
    sampled = rng.choice(
        game_means,
        size=(repeats, len(game_means)),
        replace=True,
    ).mean(axis=1)
    return [float(value) for value in np.quantile(sampled, [0.025, 0.975])]


def _batched(items: list[Any], size: int):
    for start in range(0, len(items), size):
        yield items[start : start + size]


def _generate_arm(
    model: Any,
    tokenizer: Any,
    records: list[dict[str, Any]],
    prompts: list[str],
    *,
    arm: str,
    batch_size: int,
    max_new_tokens: int,
) -> list[dict[str, Any]]:
    output = []
    total_batches = (len(records) + batch_size - 1) // batch_size
    started = time.monotonic()
    for batch_index, indices in enumerate(
        _batched(list(range(len(records))), batch_size),
        start=1,
    ):
        texts = []
        for index in indices:
            messages = [
                {
                    "role": "system",
                    "content": (
                        "You are a precise ARC-AGI-3 action selector. "
                        "Return only the requested JSON object."
                    ),
                },
                {"role": "user", "content": prompts[index]},
            ]
            try:
                rendered = tokenizer.apply_chat_template(
                    messages,
                    tokenize=False,
                    add_generation_prompt=True,
                    enable_thinking=False,
                )
            except TypeError:
                rendered = tokenizer.apply_chat_template(
                    messages,
                    tokenize=False,
                    add_generation_prompt=True,
                )
            texts.append(rendered)
        encoded = tokenizer(
            texts,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=4096,
        )
        encoded = {
            name: value.to("cuda")
            for name, value in encoded.items()
        }
        prefix = encoded["input_ids"].shape[1]
        with torch.inference_mode():
            generated = model.generate(
                **encoded,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                num_beams=1,
                pad_token_id=tokenizer.pad_token_id,
                eos_token_id=tokenizer.eos_token_id,
                use_cache=True,
            )
        for index, sequence in zip(indices, generated):
            raw = tokenizer.decode(
                sequence[prefix:],
                skip_special_tokens=True,
            ).strip()
            record = records[index]
            output.append(
                {
                    "record_id": record["record_id"],
                    "game": record["game"],
                    "action": _parse_action(raw, record["valid_actions"]),
                    "raw": raw[:300],
                }
            )
        if batch_index == 1 or batch_index % 10 == 0 or batch_index == total_batches:
            elapsed = time.monotonic() - started
            print(
                json.dumps(
                    {
                        "arm": arm,
                        "batch": batch_index,
                        "batches": total_batches,
                        "elapsed_seconds": round(elapsed, 2),
                    }
                ),
                flush=True,
            )
    return output


def run(args: argparse.Namespace) -> dict[str, Any]:
    records = _records(args.dataset)
    oof = json.loads(args.oof.read_text(encoding="utf-8"))
    oof_rows = {row["record_id"]: row for row in oof["oof_rows"]}
    records = [record for record in records if record["record_id"] in oof_rows]
    advice_actions = {
        record["record_id"]: _safe_top2(record, oof_rows[record["record_id"]])
        for record in records
    }
    base_prompts = [record["prompt"] for record in records]
    treatment_prompts = [
        _treatment_prompt(prompt, advice_actions[record["record_id"]])
        for prompt, record in zip(base_prompts, records)
    ]

    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)
    tokenizer = AutoTokenizer.from_pretrained(
        args.model,
        local_files_only=True,
    )
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "left"
    model = AutoModelForCausalLM.from_pretrained(
        args.model,
        local_files_only=True,
        torch_dtype=torch.bfloat16,
        device_map={"": 0},
        low_cpu_mem_usage=True,
        attn_implementation="sdpa",
    )
    model.eval()
    generation_config = model.generation_config
    generation_config.do_sample = False
    generation_config.temperature = None
    generation_config.top_p = None
    generation_config.top_k = None

    started = time.monotonic()
    base_outputs = _generate_arm(
        model,
        tokenizer,
        records,
        base_prompts,
        arm="base",
        batch_size=args.batch_size,
        max_new_tokens=args.max_new_tokens,
    )
    treatment_outputs = _generate_arm(
        model,
        tokenizer,
        records,
        treatment_prompts,
        arm="treatment",
        batch_size=args.batch_size,
        max_new_tokens=args.max_new_tokens,
    )
    elapsed = time.monotonic() - started
    base_by_id = {row["record_id"]: row for row in base_outputs}
    treatment_by_id = {row["record_id"]: row for row in treatment_outputs}
    rows = []
    for record in records:
        record_id = record["record_id"]
        rows.append(
            {
                "record_id": record_id,
                "game": record["game"],
                "positive_actions": record["positive_actions"],
                "valid_actions": record["valid_actions"],
                "advice_actions": advice_actions[record_id],
                "base_action": base_by_id[record_id]["action"],
                "treatment_action": treatment_by_id[record_id]["action"],
                "base_raw": base_by_id[record_id]["raw"],
                "treatment_raw": treatment_by_id[record_id]["raw"],
            }
        )
    base_metrics = _metrics(rows, "base")
    treatment_metrics = _metrics(rows, "treatment")
    game_deltas = {
        game: (
            treatment_metrics["per_game"][game]["accuracy"]
            - base_metrics["per_game"][game]["accuracy"]
        )
        for game in base_metrics["per_game"]
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(args.dataset.resolve()),
        "oof": str(args.oof.resolve()),
        "model": str(args.model.resolve()),
        "configuration": {
            "seed": args.seed,
            "batch_size": args.batch_size,
            "max_new_tokens": args.max_new_tokens,
            "prompt_change": (
                "insert candidate runtime top-two advisory line immediately "
                "before Return only JSON"
            ),
            "decode": "greedy",
        },
        "runtime": {
            "states": len(rows),
            "generations": len(rows) * 2,
            "elapsed_seconds": elapsed,
        },
        "base": base_metrics,
        "treatment": treatment_metrics,
        "comparison": {
            "sample_delta": (
                treatment_metrics["sample_accuracy"]
                - base_metrics["sample_accuracy"]
            ),
            "game_macro_delta": (
                treatment_metrics["game_macro_accuracy"]
                - base_metrics["game_macro_accuracy"]
            ),
            "game_deltas": game_deltas,
            "game_wins": sum(value > 0 for value in game_deltas.values()),
            "game_ties": sum(value == 0 for value in game_deltas.values()),
            "game_losses": sum(value < 0 for value in game_deltas.values()),
            "game_cluster_bootstrap_95": _bootstrap_ci(rows),
            "invalid_delta": (
                treatment_metrics["invalid"] - base_metrics["invalid"]
            ),
        },
        "rows": rows,
        "claim_boundary": (
            "Qwen3-1.7B prompt-adherence proxy only. It is not the production "
            "Flash-Next model and does not measure complete-game score."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--oof", type=Path, default=DEFAULT_OOF)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--max-new-tokens", type=int, default=24)
    parser.add_argument("--seed", type=int, default=20261030)
    args = parser.parse_args()
    report = run(args)
    print(
        json.dumps(
            {
                "runtime": report["runtime"],
                "base": {
                    key: report["base"][key]
                    for key in (
                        "sample_accuracy",
                        "game_macro_accuracy",
                        "invalid",
                    )
                },
                "treatment": {
                    key: report["treatment"][key]
                    for key in (
                        "sample_accuracy",
                        "game_macro_accuracy",
                        "invalid",
                        "top2_adherence",
                    )
                },
                "comparison": report["comparison"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
