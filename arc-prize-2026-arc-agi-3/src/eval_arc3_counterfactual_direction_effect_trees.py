"""Evaluate the pure-NumPy direction tree ranker."""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from src.arc3_counterfactual_effect import extract_features
from src.arc3_counterfactual_effect_trees import CounterfactualEffectTreeModel


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = ROOT / "models" / "arc3_counterfactual_direction_effect_trees_v1.json"
COLOR_CHARS = "WwgGcBMPRbSYOrNp"
ACTION_TO_ID = {"UP": 1, "DOWN": 2, "LEFT": 3, "RIGHT": 4, "SPACE": 5}


def _board(record: dict[str, Any]) -> np.ndarray:
    return np.asarray(
        [
            [COLOR_CHARS.index(char) for char in row]
            for row in record["board_ascii"].splitlines()
        ],
        dtype=np.int16,
    )


def _history(record: dict[str, Any]) -> list[int]:
    return [
        ACTION_TO_ID[action]
        for action in record.get("recent_actions") or []
        if action in ACTION_TO_ID
    ]


def _metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_game = defaultdict(list)
    for row in rows:
        by_game[row["game"]].append(row)
    per_game = {}
    deltas = []
    for game, game_rows in sorted(by_game.items()):
        top1 = statistics.mean(
            row["prediction"] in row["positive_actions"]
            for row in game_rows
        )
        top2_recall = statistics.mean(
            bool(set(row["top2"]) & set(row["positive_actions"]))
            for row in game_rows
        )
        random_hit = statistics.mean(
            len(row["positive_actions"]) / len(row["valid_actions"])
            for row in game_rows
        )
        per_game[game] = {
            "states": len(game_rows),
            "top1": top1,
            "top2_recall": top2_recall,
            "random_hit": random_hit,
            "delta": top1 - random_hit,
        }
        deltas.append(top1 - random_hit)
    wins = sum(delta > 1e-12 for delta in deltas)
    losses = sum(delta < -1e-12 for delta in deltas)
    return {
        "states": len(rows),
        "games": len(by_game),
        "top1": statistics.mean(
            row["prediction"] in row["positive_actions"] for row in rows
        ),
        "top2_recall": statistics.mean(
            bool(set(row["top2"]) & set(row["positive_actions"]))
            for row in rows
        ),
        "mean_game_top1": statistics.mean(
            game["top1"] for game in per_game.values()
        ),
        "mean_game_top2_recall": statistics.mean(
            game["top2_recall"] for game in per_game.values()
        ),
        "random_hit": statistics.mean(
            len(row["positive_actions"]) / len(row["valid_actions"])
            for row in rows
        ),
        "mean_game_delta": statistics.mean(deltas),
        "game_win_tie_loss": {
            "win": wins,
            "tie": len(deltas) - wins - losses,
            "loss": losses,
        },
        "per_game": per_game,
    }


def evaluate(
    dataset: Path,
    model_path: Path,
    output: Path,
) -> dict[str, Any]:
    model = CounterfactualEffectTreeModel.load(model_path)
    records = [
        json.loads(line)
        for line in (dataset / "records.jsonl").read_text(
            encoding="utf-8"
        ).splitlines()
        if line.strip()
    ]
    rows = []
    for record in records:
        board = _board(record)
        history = _history(record)
        probabilities = model.predict(
            [
                extract_features(
                    board,
                    ACTION_TO_ID[action],
                    history,
                )
                for action in record["valid_actions"]
            ]
        )
        scores = {
            action: float(probability)
            for action, probability in zip(
                record["valid_actions"],
                probabilities,
            )
        }
        order = sorted(
            record["valid_actions"],
            key=lambda action: (
                -scores[action],
                record["valid_actions"].index(action),
            ),
        )
        rows.append(
            {
                "record_id": record["record_id"],
                "game": record["game"],
                "level": record["level"],
                "positive_actions": record["positive_actions"],
                "valid_actions": record["valid_actions"],
                "prediction": order[0],
                "top2": order[:2],
                "probabilities": scores,
                "margin": scores[order[0]] - scores[order[1]],
            }
        )
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset.resolve()),
        "model": str(model_path.resolve()),
        "metrics": _metrics(rows),
        "rows": rows,
        "claim_boundary": (
            "One-step immediate-effect ranking only; no complete-game score."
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
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = evaluate(args.dataset, args.model, args.output)
    print(json.dumps(report["metrics"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
