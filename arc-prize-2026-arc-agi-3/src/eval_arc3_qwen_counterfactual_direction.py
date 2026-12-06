"""Score Qwen action logits on the counterfactual direction dataset."""

from __future__ import annotations

import argparse
import collections
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "datasets" / "arc3_counterfactual_direction_v1"
DEFAULT_MODEL = ROOT / "models" / "arc3_qwen3_1_7b_action_advisor_final_merged"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_QWEN_COUNTERFACTUAL_DIRECTION_ZERO_SHOT.json"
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


def _metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"states": 0}
    random_hit = statistics.mean(
        len(row["positive_actions"]) / len(row["valid_actions"])
        for row in rows
    )
    top1 = statistics.mean(
        row["prediction"] in row["positive_actions"] for row in rows
    )
    top2 = statistics.mean(
        bool(set(row["top2"]) & set(row["positive_actions"]))
        for row in rows
    )
    by_game: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for row in rows:
        by_game[row["game"]].append(row)
    per_game = {}
    game_deltas = []
    for game, game_rows in sorted(by_game.items()):
        game_top1 = statistics.mean(
            row["prediction"] in row["positive_actions"]
            for row in game_rows
        )
        game_random = statistics.mean(
            len(row["positive_actions"]) / len(row["valid_actions"])
            for row in game_rows
        )
        per_game[game] = {
            "states": len(game_rows),
            "top1": game_top1,
            "random_hit": game_random,
            "delta": game_top1 - game_random,
        }
        game_deltas.append(game_top1 - game_random)
    wins = sum(delta > 1e-12 for delta in game_deltas)
    losses = sum(delta < -1e-12 for delta in game_deltas)
    selective = {}
    for threshold in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6):
        selected = [row for row in rows if row["margin"] >= threshold]
        selective[str(threshold)] = {
            "states": len(selected),
            "coverage": len(selected) / len(rows),
            "top1": (
                statistics.mean(
                    row["prediction"] in row["positive_actions"]
                    for row in selected
                )
                if selected
                else None
            ),
        }
    return {
        "states": len(rows),
        "games": len(by_game),
        "top1": top1,
        "top2_recall": top2,
        "random_hit": random_hit,
        "delta_over_random": top1 - random_hit,
        "mean_game_delta": statistics.mean(game_deltas),
        "game_win_tie_loss": {
            "win": wins,
            "tie": len(game_deltas) - wins - losses,
            "loss": losses,
        },
        "per_game": per_game,
        "selective": selective,
    }


def evaluate(
    dataset: Path,
    model_dir: Path,
    *,
    adapter_dir: Path | None,
    output: Path,
    batch_size: int,
    max_length: int,
) -> dict[str, Any]:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    records = _load_records(dataset / "records.jsonl")
    tokenizer = AutoTokenizer.from_pretrained(
        model_dir,
        local_files_only=True,
    )
    tokenizer.padding_side = "left"
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        model_dir,
        local_files_only=True,
        torch_dtype=torch.bfloat16,
        low_cpu_mem_usage=True,
    )
    if adapter_dir is not None:
        from peft import PeftModel

        model = PeftModel.from_pretrained(
            model,
            adapter_dir,
            is_trainable=False,
        )
    model.to("cuda")
    model.eval()

    action_ids: dict[str, int] = {}
    for action in ("UP", "DOWN", "LEFT", "RIGHT", "SPACE"):
        encoded = tokenizer.encode(action, add_special_tokens=False)
        if len(encoded) != 1:
            raise RuntimeError(f"{action!r} is not a single token")
        action_ids[action] = int(encoded[0])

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
        batch_prompts = prompts[offset : offset + batch_size]
        inputs = tokenizer(
            batch_prompts,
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
            ordered_indices = probabilities.argsort(descending=True).tolist()
            ordered_actions = [valid[index] for index in ordered_indices]
            ordered_probabilities = probabilities[ordered_indices].tolist()
            margin = (
                ordered_probabilities[0] - ordered_probabilities[1]
                if len(ordered_probabilities) > 1
                else 1.0
            )
            rows.append(
                {
                    "record_id": record["record_id"],
                    "game": record["game"],
                    "level": record["level"],
                    "positive_actions": record["positive_actions"],
                    "valid_actions": valid,
                    "prediction": ordered_actions[0],
                    "top2": ordered_actions[:2],
                    "probabilities": {
                        action: probability
                        for action, probability in zip(
                            ordered_actions,
                            ordered_probabilities,
                        )
                    },
                    "margin": margin,
                }
            )
        print(
            f"evaluated {min(offset + batch_size, len(records))}/{len(records)}",
            flush=True,
        )

    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset.resolve()),
        "model_dir": str(model_dir.resolve()),
        "adapter_dir": (
            str(adapter_dir.resolve()) if adapter_dir is not None else None
        ),
        "metrics": _metrics(rows),
        "rows": rows,
        "claim_boundary": (
            "One-step counterfactual action ranking only. It measures whether "
            "an action immediately changes the game, not whether a complete "
            "game is solved."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--adapter-dir", type=Path)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--max-length", type=int, default=4096)
    args = parser.parse_args()
    report = evaluate(
        args.dataset,
        args.model_dir,
        adapter_dir=args.adapter_dir,
        output=args.output,
        batch_size=args.batch_size,
        max_length=args.max_length,
    )
    print(json.dumps(report["metrics"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
