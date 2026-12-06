"""Train a tiny 2D-attention residual ranker on ARC3 preference pairs.

This is a game-disjoint preflight, not a production model. The fixed 17/8
split in the preference dataset is the outer holdout. A learned model is kept
only if it beats the repeat-last-control heuristic on both seeds.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


COLOR_CHARS = "WwgGcBMPRbSYOrNp"
CONTROLS = ("UP", "DOWN", "LEFT", "RIGHT", "SPACE", "INTERACT")
ACTION_TO_INDEX = {name: index for index, name in enumerate(CONTROLS)}


@dataclass
class PairRecord:
    game: str
    board: np.ndarray
    chosen: int
    rejected: int
    last_action: int


def _board(value: str) -> np.ndarray:
    rows = value.splitlines()
    if len(rows) != 64 or any(len(row) != 64 for row in rows):
        raise ValueError("expected a 64x64 board")
    return np.asarray(
        [
            [
                COLOR_CHARS.index(char) if char in COLOR_CHARS else 5
                for char in row
            ]
            for row in rows
        ],
        dtype=np.uint8,
    )


def _action_index(value: str) -> int | None:
    text = str(value or "").strip().upper()
    return ACTION_TO_INDEX.get(text)


def load_records(path: Path) -> tuple[list[PairRecord], list[PairRecord]]:
    train: list[PairRecord] = []
    validation: list[PairRecord] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if (
            item.get("kind") != "preference"
            or item.get("modality") != "control"
        ):
            continue
        chosen = _action_index(item.get("chosen_action"))
        rejected = _action_index(item.get("rejected_action"))
        if chosen is None or rejected is None or chosen == rejected:
            continue
        recent = item.get("recent_actions") or []
        last = (
            _action_index(recent[-1])
            if recent
            else None
        )
        record = PairRecord(
            game=str(item.get("game") or item.get("game_id") or ""),
            board=_board(str(item.get("board_ascii") or "")),
            chosen=chosen,
            rejected=rejected,
            last_action=-1 if last is None else last,
        )
        (
            train if item.get("split") == "train" else validation
        ).append(record)
    train_games = {item.game for item in train}
    validation_games = {item.game for item in validation}
    if train_games & validation_games:
        raise RuntimeError("train/validation game leakage")
    return train, validation


def load_all_control_records(path: Path) -> list[PairRecord]:
    records: list[PairRecord] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if (
            item.get("kind") != "preference"
            or item.get("modality") != "control"
        ):
            continue
        chosen = _action_index(item.get("chosen_action"))
        rejected = _action_index(item.get("rejected_action"))
        if chosen is None or rejected is None or chosen == rejected:
            continue
        recent = item.get("recent_actions") or []
        last = _action_index(recent[-1]) if recent else None
        records.append(
            PairRecord(
                game=str(item.get("game") or item.get("game_id") or ""),
                board=_board(str(item.get("board_ascii") or "")),
                chosen=chosen,
                rejected=rejected,
                last_action=-1 if last is None else last,
            )
        )
    return records


def query_features(records: list[PairRecord]) -> tuple[np.ndarray, np.ndarray]:
    chosen = np.zeros((len(records), 15), dtype=np.float32)
    rejected = np.zeros((len(records), 15), dtype=np.float32)
    opposite = {
        ACTION_TO_INDEX["UP"]: ACTION_TO_INDEX["DOWN"],
        ACTION_TO_INDEX["DOWN"]: ACTION_TO_INDEX["UP"],
        ACTION_TO_INDEX["LEFT"]: ACTION_TO_INDEX["RIGHT"],
        ACTION_TO_INDEX["RIGHT"]: ACTION_TO_INDEX["LEFT"],
    }
    for index, record in enumerate(records):
        for action, target in (
            (record.chosen, chosen[index]),
            (record.rejected, rejected[index]),
        ):
            target[action] = 1.0
            if record.last_action >= 0:
                target[6 + record.last_action] = 1.0
                target[12] = float(action == record.last_action)
                target[13] = float(
                    record.last_action in opposite
                    and action == opposite[record.last_action]
                )
            target[14] = 1.0 if record.last_action < 0 else 0.0
    return chosen, rejected


def heuristic_scores(records: list[PairRecord]) -> tuple[np.ndarray, np.ndarray]:
    chosen = np.asarray(
        [
            1.0 if record.last_action >= 0 and record.chosen == record.last_action else 0.0
            for record in records
        ],
        dtype=np.float32,
    )
    rejected = np.asarray(
        [
            1.0 if record.last_action >= 0 and record.rejected == record.last_action else 0.0
            for record in records
        ],
        dtype=np.float32,
    )
    return chosen, rejected


def candidate_features(records: list[PairRecord]) -> np.ndarray:
    features = np.zeros((len(records), len(CONTROLS), 15), dtype=np.float32)
    opposite = {
        ACTION_TO_INDEX["UP"]: ACTION_TO_INDEX["DOWN"],
        ACTION_TO_INDEX["DOWN"]: ACTION_TO_INDEX["UP"],
        ACTION_TO_INDEX["LEFT"]: ACTION_TO_INDEX["RIGHT"],
        ACTION_TO_INDEX["RIGHT"]: ACTION_TO_INDEX["LEFT"],
    }
    for row, record in enumerate(records):
        for action in range(len(CONTROLS)):
            target = features[row, action]
            target[action] = 1.0
            if record.last_action >= 0:
                target[6 + record.last_action] = 1.0
                target[12] = float(action == record.last_action)
                target[13] = float(
                    record.last_action in opposite
                    and action == opposite[record.last_action]
                )
            target[14] = 1.0 if record.last_action < 0 else 0.0
    return features


def _axial_encoding(size: int, dimension: int) -> torch.Tensor:
    coordinates = torch.arange(size, dtype=torch.float32)
    half = max(2, dimension // 4)
    frequency = torch.exp(
        -math.log(10_000.0)
        * torch.arange(half, dtype=torch.float32)
        / max(1, half - 1)
    )
    row = coordinates[:, None] * frequency[None, :]
    col = coordinates[:, None] * frequency[None, :]
    encoded = torch.cat(
        [torch.sin(row), torch.cos(row), torch.sin(col), torch.cos(col)],
        dim=1,
    )
    if encoded.shape[1] < dimension:
        encoded = torch.cat(
            [
                encoded,
                torch.zeros(
                    size,
                    dimension - encoded.shape[1],
                ),
            ],
            dim=1,
        )
    return encoded[:, :dimension]


class Tiny2DAttentionRanker(nn.Module):
    def __init__(self, hidden: int = 64) -> None:
        super().__init__()
        self.hidden = hidden
        self.patch = nn.Conv2d(16, hidden, kernel_size=8, stride=8)
        self.key = nn.Linear(hidden, hidden)
        self.value = nn.Linear(hidden, hidden)
        self.query = nn.Sequential(
            nn.Linear(15, hidden),
            nn.GELU(),
            nn.Linear(hidden, hidden),
        )
        self.output = nn.Sequential(
            nn.LayerNorm(hidden * 2),
            nn.Linear(hidden * 2, hidden),
            nn.GELU(),
            nn.Linear(hidden, 1),
        )
        self.residual_gate = nn.Parameter(torch.tensor(-3.0))
        positions = _axial_encoding(8, hidden // 2)
        self.register_buffer(
            "positions",
            torch.cat(
                [
                    positions[:, None, :].expand(8, 8, -1),
                    positions[None, :, :].expand(8, 8, -1),
                ],
                dim=2,
            ).reshape(64, hidden),
            persistent=True,
        )

    def forward(
        self,
        board: torch.Tensor,
        chosen: torch.Tensor,
        rejected: torch.Tensor,
    ) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
        one_hot = F.one_hot(board.long(), num_classes=16)
        one_hot = one_hot.permute(0, 3, 1, 2).float()
        tokens = self.patch(one_hot).flatten(2).transpose(1, 2)
        keys = self.key(tokens + self.positions[None, :, :])
        values = self.value(tokens)

        def score(query_features: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
            query = self.query(query_features)
            logits = torch.einsum("bh,bth->bt", query, keys) / math.sqrt(
                self.hidden
            )
            attention = torch.softmax(logits, dim=1)
            context = torch.einsum("bt,btv->bv", attention, values)
            residual = self.output(torch.cat([query, context], dim=1)).squeeze(1)
            base = query_features[:, 12]
            return base + torch.sigmoid(self.residual_gate) * residual, attention

        chosen_score, chosen_attention = score(chosen)
        rejected_score, rejected_attention = score(rejected)
        return chosen_score, rejected_score, chosen_attention, rejected_attention


def _accuracy(chosen: np.ndarray, rejected: np.ndarray) -> float:
    return float(
        (
            (chosen > rejected).astype(float)
            + 0.5 * (chosen == rejected)
        ).mean()
    )


def train_seed(
    train: list[PairRecord],
    validation: list[PairRecord],
    *,
    seed: int,
    epochs: int,
    objective: str,
) -> dict[str, Any]:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    train_chosen, train_rejected = query_features(train)
    val_chosen, val_rejected = query_features(validation)
    train_candidates = candidate_features(train)
    val_candidates = candidate_features(validation)
    train_base_chosen, train_base_rejected = heuristic_scores(train)
    val_base_chosen, val_base_rejected = heuristic_scores(validation)
    model = Tiny2DAttentionRanker()
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=2e-3,
        weight_decay=1e-3,
    )
    best = {
        "epoch": 0,
        "validation_accuracy": 0.0,
        "state": None,
        "train_accuracy": 0.0,
    }
    batch_size = 64
    for epoch in range(1, epochs + 1):
        model.train()
        order = np.random.permutation(len(train))
        for offset in range(0, len(order), batch_size):
            indexes = order[offset : offset + batch_size]
            board = torch.from_numpy(
                np.stack([train[index].board for index in indexes])
            )
            chosen = torch.from_numpy(train_chosen[indexes])
            rejected = torch.from_numpy(train_rejected[indexes])
            candidates = torch.from_numpy(train_candidates[indexes])
            chosen_score, rejected_score, _, _ = model(
                board,
                chosen,
                rejected,
            )
            ranking_loss = F.softplus(-(chosen_score - rejected_score)).mean()
            pair_loss = (
                F.binary_cross_entropy_with_logits(
                    torch.cat([chosen_score, rejected_score]),
                    torch.cat(
                        [
                            torch.ones_like(chosen_score),
                            torch.zeros_like(rejected_score),
                        ]
                    ),
                )
            )
            flat_candidates = candidates.reshape(-1, candidates.shape[-1])
            flat_boards = board[:, None, :, :].expand(
                -1,
                len(CONTROLS),
                -1,
                -1,
            ).reshape(-1, board.shape[1], board.shape[2])
            listwise_logits = model(
                flat_boards,
                flat_candidates,
                flat_candidates,
            )[0].reshape(candidates.shape[0], len(CONTROLS))
            listwise_loss = F.cross_entropy(
                listwise_logits,
                torch.from_numpy(
                    np.asarray([train[index].chosen for index in indexes])
                ),
            )
            loss = ranking_loss + 0.25 * pair_loss
            if objective in {"listwise", "mixed"}:
                loss = loss + (
                    1.0 if objective == "listwise" else 0.5
                ) * listwise_loss
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 2.0)
            optimizer.step()
        model.eval()
        with torch.no_grad():
            chosen_score, rejected_score, _, _ = model(
                torch.from_numpy(np.stack([item.board for item in validation])),
                torch.from_numpy(val_chosen),
                torch.from_numpy(val_rejected),
            )
            accuracy = _accuracy(
                chosen_score.numpy(),
                rejected_score.numpy(),
            )
            train_score_chosen, train_score_rejected, _, _ = model(
                torch.from_numpy(np.stack([item.board for item in train])),
                torch.from_numpy(train_chosen),
                torch.from_numpy(train_rejected),
            )
            train_accuracy = _accuracy(
                train_score_chosen.numpy(),
                train_score_rejected.numpy(),
            )
        if accuracy > best["validation_accuracy"]:
            best = {
                "epoch": epoch,
                "validation_accuracy": accuracy,
                "train_accuracy": train_accuracy,
                "state": {
                    key: value.detach().cpu()
                    for key, value in model.state_dict().items()
                },
                "gate": float(torch.sigmoid(model.residual_gate).detach()),
            }
    model.load_state_dict(best["state"])
    model.eval()
    with torch.no_grad():
        candidate_tensor = torch.from_numpy(val_candidates)
        board_tensor = torch.from_numpy(
            np.stack([item.board for item in validation])
        )
        # Score all six controls with the same shared model.
        flat_scores = []
        for action_index in range(len(CONTROLS)):
            flat_scores.append(
                model(
                    board_tensor,
                    candidate_tensor[:, action_index, :],
                    candidate_tensor[:, action_index, :],
                )[0].numpy()
            )
        matrix = np.stack(flat_scores, axis=1)
    predicted = matrix.argmax(axis=1)
    chosen_array = np.asarray([item.chosen for item in validation])
    sorted_scores = np.sort(matrix, axis=1)
    margins = sorted_scores[:, -1] - sorted_scores[:, -2]
    top1 = float((predicted == chosen_array).mean())
    baseline_predictions = np.asarray(
        [
            item.last_action if item.last_action >= 0 else 0
            for item in validation
        ]
    )
    selective = {}
    for coverage in (0.1, 0.2, 0.3, 0.5, 0.75, 1.0):
        threshold = float(np.quantile(margins, 1.0 - coverage))
        selected = margins >= threshold
        model_selected_accuracy = float(
            (predicted[selected] == chosen_array[selected]).mean()
        )
        baseline_selected_accuracy = float(
            (
                baseline_predictions[selected]
                == chosen_array[selected]
            ).mean()
        )
        hybrid_predictions = baseline_predictions.copy()
        hybrid_predictions[selected] = predicted[selected]
        selective[f"coverage_{int(coverage * 100)}"] = {
            "coverage": float(selected.mean()),
            "margin_threshold": threshold,
            "model_accuracy": model_selected_accuracy,
            "baseline_accuracy": baseline_selected_accuracy,
            "model_delta": (
                model_selected_accuracy - baseline_selected_accuracy
            ),
            "hybrid_accuracy": float(
                (hybrid_predictions == chosen_array).mean()
            ),
        }
    repeat_baseline = float(
        np.mean(
            [
                record.last_action >= 0
                and record.chosen == record.last_action
                for record in validation
            ]
        )
    )
    per_game = []
    for game in sorted({item.game for item in validation}):
        indexes = [
            index for index, item in enumerate(validation)
            if item.game == game
        ]
        per_game.append(
            {
                "game": game,
                "samples": len(indexes),
                "pairwise_accuracy": _accuracy(
                    matrix[indexes, chosen_array[indexes]],
                    matrix[
                        indexes,
                        np.asarray(
                            [validation[index].rejected for index in indexes]
                        ),
                    ],
                ),
                "top1_accuracy": float(
                    (predicted[indexes] == chosen_array[indexes]).mean()
                ),
                "repeat_top1_accuracy": float(
                    np.mean(
                        [
                            validation[index].last_action >= 0
                            and validation[index].chosen
                            == validation[index].last_action
                            for index in indexes
                        ]
                    )
                ),
            }
        )
    baseline = _accuracy(val_base_chosen, val_base_rejected)
    return {
        "seed": seed,
        "objective": objective,
        "best_epoch": best["epoch"],
        "train_accuracy": best["train_accuracy"],
        "validation_accuracy": best["validation_accuracy"],
        "repeat_last_validation_accuracy": baseline,
        "delta": best["validation_accuracy"] - baseline,
        "validation_top1_accuracy": top1,
        "repeat_last_top1_accuracy": repeat_baseline,
        "top1_delta": top1 - repeat_baseline,
        "selective": selective,
        "per_game": per_game,
        "residual_gate": best["gate"],
        "train_samples": len(train),
        "validation_samples": len(validation),
    }


def grouped_cv(
    records: list[PairRecord],
    *,
    folds: int,
    epochs: int,
    objective: str,
    seed: int,
) -> dict[str, Any]:
    games = sorted({record.game for record in records})
    folds = max(2, min(int(folds), len(games)))
    assignment = {
        game: index % folds
        for index, game in enumerate(games)
    }
    runs = []
    for fold in range(folds):
        train = [
            record
            for record in records
            if assignment[record.game] != fold
        ]
        validation = [
            record
            for record in records
            if assignment[record.game] == fold
        ]
        train_games = {record.game for record in train}
        validation_games = {record.game for record in validation}
        if train_games & validation_games or not validation:
            raise RuntimeError("grouped CV leakage or empty fold")
        result = train_seed(
            train,
            validation,
            seed=seed + fold,
            epochs=epochs,
            objective=objective,
        )
        result["fold"] = fold
        result["validation_games"] = sorted(validation_games)
        runs.append(result)
    weights = [item["validation_samples"] for item in runs]
    model_top1 = float(
        np.average(
            [item["validation_top1_accuracy"] for item in runs],
            weights=weights,
        )
    )
    repeat_top1 = float(
        np.average(
            [item["repeat_last_top1_accuracy"] for item in runs],
            weights=weights,
        )
    )
    per_game = {
        item["game"]: item
        for run in runs
        for item in run["per_game"]
    }
    wins = sum(
        item["top1_accuracy"] > item["repeat_top1_accuracy"] + 1e-12
        for item in per_game.values()
    )
    losses = sum(
        item["top1_accuracy"] < item["repeat_top1_accuracy"] - 1e-12
        for item in per_game.values()
    )
    selective = {}
    for key in runs[0]["selective"]:
        coverage = runs[0]["selective"][key]["coverage"]
        selective[key] = {
            "coverage": float(
                np.average(
                    [run["selective"][key]["coverage"] for run in runs],
                    weights=weights,
                )
            ),
            "model_accuracy": float(
                np.average(
                    [run["selective"][key]["model_accuracy"] for run in runs],
                    weights=weights,
                )
            ),
            "baseline_accuracy": float(
                np.average(
                    [run["selective"][key]["baseline_accuracy"] for run in runs],
                    weights=weights,
                )
            ),
            "model_delta": float(
                np.average(
                    [run["selective"][key]["model_delta"] for run in runs],
                    weights=weights,
                )
            ),
            "hybrid_accuracy": float(
                np.average(
                    [run["selective"][key]["hybrid_accuracy"] for run in runs],
                    weights=weights,
                )
            ),
        }
    return {
        "folds": folds,
        "runs": runs,
        "weighted_top1_accuracy": model_top1,
        "repeat_last_top1_accuracy": repeat_top1,
        "top1_delta": model_top1 - repeat_top1,
        "game_win_tie_loss": {
            "win": wins,
            "tie": len(per_game) - wins - losses,
            "loss": losses,
        },
        "per_game": per_game,
        "selective": selective,
        "decision": (
            "candidate_signal"
            if (
                model_top1 > repeat_top1 + 0.01
                and wins > losses
            )
            or any(
                item["hybrid_accuracy"] > repeat_top1 + 0.01
                and item["model_delta"] > 0
                for item in selective.values()
            )
            else "reject_no_robust_increment"
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--records",
        type=Path,
        default=ROOT / "datasets" / "arc3_goal_preference_v1" / "records.jsonl",
    )
    parser.add_argument("--epochs", type=int, default=18)
    parser.add_argument(
        "--objective",
        choices=("pairwise", "listwise", "mixed"),
        default="mixed",
    )
    parser.add_argument("--seeds", type=int, nargs="+", default=[20261025, 20261026])
    parser.add_argument("--cv-folds", type=int, default=0)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "research" / "ARC3_ATTENTION_RANKER_AUDIT.json",
    )
    args = parser.parse_args()
    train, validation = load_records(args.records)
    runs = [
        train_seed(
            train,
            validation,
            seed=seed,
            epochs=max(1, args.epochs),
            objective=args.objective,
        )
        for seed in args.seeds
    ]
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "schema_version": 1,
        "task": "pairwise control action ranking",
        "records": str(args.records.resolve()),
        "architecture": {
            "patch_tokens": "8x8 patches from 16 color planes",
            "attention": "candidate-action cross-attention",
            "position": "axial 2D sin/cos patch encoding",
            "prior": "repeat-last-control base score",
            "residual_gate": "sigmoid initialized at -3",
        },
        "objective": args.objective,
        "feature_boundary": (
            "No game ID, source ID, absolute action index, or hidden state. "
            "Only visible board colors, candidate identity, and recent action."
        ),
        "runs": runs,
        "decision": (
            "candidate_signal"
            if len(runs) >= 2
            and all(
                result["validation_accuracy"]
                > result["repeat_last_validation_accuracy"]
                and result["validation_top1_accuracy"]
                > result["repeat_last_top1_accuracy"]
                for result in runs
            )
            else "reject_did_not_beat_repeat_last_control"
        ),
    }
    if args.cv_folds:
        report["grouped_cv"] = grouped_cv(
            load_all_control_records(args.records),
            folds=args.cv_folds,
            epochs=min(max(1, args.epochs), 5),
            objective=args.objective,
            seed=args.seeds[0] + 1000,
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
