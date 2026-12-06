"""Matched Qwen3-1.7B proxy for the ARC3 strategy-audit prompt."""

from __future__ import annotations

import argparse
import json
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from src.arc3_strategy_audit import STRATEGY_AUDIT_PROMPT
from src.eval_arc3_tree_prompt_proxy_qwen import (
    DEFAULT_DATASET,
    DEFAULT_MODEL,
    DEFAULT_OOF,
    _bootstrap_ci,
    _generate_arm,
    _records,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_STRATEGY_AUDIT_PROMPT_PROXY_QWEN_20261030.json"
)
MARKER = "Return only JSON:"


def _treatment_prompt(prompt: str) -> str:
    if prompt.count(MARKER) != 1:
        raise ValueError("prompt output instruction changed")
    audit = STRATEGY_AUDIT_PROMPT.replace(
        "execute it with action(...)",
        "choose it as the next action",
    )
    return prompt.replace(
        MARKER,
        audit + "\n\n" + MARKER,
        1,
    )


def _metrics(rows: list[dict[str, Any]], arm: str) -> dict[str, Any]:
    by_game: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_game.setdefault(row["game"], []).append(row)
    per_game = {
        game: {
            "states": len(game_rows),
            "accuracy": statistics.mean(
                row[f"{arm}_action"] in row["positive_actions"]
                for row in game_rows
            ),
            "invalid": sum(not row[f"{arm}_action"] for row in game_rows),
            "top2_adherence": None,
        }
        for game, game_rows in sorted(by_game.items())
    }
    return {
        "states": len(rows),
        "games": len(by_game),
        "sample_accuracy": statistics.mean(
            row[f"{arm}_action"] in row["positive_actions"]
            for row in rows
        ),
        "game_macro_accuracy": statistics.mean(
            game["accuracy"] for game in per_game.values()
        ),
        "invalid": sum(not row[f"{arm}_action"] for row in rows),
        "top2_adherence": None,
        "per_game": per_game,
    }


def run(args: argparse.Namespace) -> dict[str, Any]:
    records = _records(args.dataset)
    oof = json.loads(args.oof.read_text(encoding="utf-8"))
    valid_ids = {row["record_id"] for row in oof["oof_rows"]}
    records = [
        record for record in records if record["record_id"] in valid_ids
    ]
    base_prompts = [record["prompt"] for record in records]
    treatment_prompts = [
        _treatment_prompt(prompt) for prompt in base_prompts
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
    model.generation_config.do_sample = False
    model.generation_config.temperature = None
    model.generation_config.top_p = None
    model.generation_config.top_k = None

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
    base_by_id = {
        row["record_id"]: row for row in base_outputs
    }
    treatment_by_id = {
        row["record_id"]: row for row in treatment_outputs
    }
    rows = [
        {
            "record_id": record["record_id"],
            "game": record["game"],
            "positive_actions": record["positive_actions"],
            "valid_actions": record["valid_actions"],
            "base_action": base_by_id[record["record_id"]]["action"],
            "treatment_action": treatment_by_id[record["record_id"]][
                "action"
            ],
            "base_raw": base_by_id[record["record_id"]]["raw"],
            "treatment_raw": treatment_by_id[record["record_id"]]["raw"],
        }
        for record in records
    ]
    base_metrics = _metrics(rows, "base")
    treatment_metrics = _metrics(rows, "treatment")
    game_deltas = {
        game: (
            treatment_metrics["per_game"][game]["accuracy"]
            - base_metrics["per_game"][game]["accuracy"]
        )
        for game in base_metrics["per_game"]
    }
    wins = sum(delta > 1e-12 for delta in game_deltas.values())
    losses = sum(delta < -1e-12 for delta in game_deltas.values())
    ties = len(game_deltas) - wins - losses
    macro_delta = (
        treatment_metrics["game_macro_accuracy"]
        - base_metrics["game_macro_accuracy"]
    )
    changed = sum(
        row["base_action"] != row["treatment_action"] for row in rows
    )
    decision = (
        "support"
        if macro_delta >= 0.05 and wins > losses
        else "reject"
        if macro_delta <= -0.05 and losses >= wins
        else "inconclusive"
    )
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
            "decode": "greedy",
            "prompt_change": (
                "insert the public-winner strategy audit before the output "
                "instruction, with action(...) language adapted to action "
                "selection"
            ),
            "elapsed_seconds": round(elapsed, 3),
        },
        "base": base_metrics,
        "treatment": treatment_metrics,
        "comparison": {
            "sample_delta": (
                treatment_metrics["sample_accuracy"]
                - base_metrics["sample_accuracy"]
            ),
            "game_macro_delta": macro_delta,
            "game_cluster_bootstrap_95": _bootstrap_ci(rows),
            "game_wins": wins,
            "game_ties": ties,
            "game_losses": losses,
            "game_deltas": game_deltas,
            "changed_actions": changed,
            "invalid_delta": (
                treatment_metrics["invalid"] - base_metrics["invalid"]
            ),
            "decision": decision,
        },
        "rows": rows,
        "claim_boundary": (
            "Qwen3-1.7B action-selection proxy only. It is not the production "
            "Flash-Next agent and does not measure complete-game score."
        ),
    }
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--oof", type=Path, default=DEFAULT_OOF)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--seed", type=int, default=20261030)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--max-new-tokens", type=int, default=24)
    args = parser.parse_args()
    report = run(args)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "output": str(args.output),
                "base_sample": report["base"]["sample_accuracy"],
                "treatment_sample": report["treatment"][
                    "sample_accuracy"
                ],
                "base_game_macro": report["base"][
                    "game_macro_accuracy"
                ],
                "treatment_game_macro": report["treatment"][
                    "game_macro_accuracy"
                ],
                "comparison": report["comparison"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
