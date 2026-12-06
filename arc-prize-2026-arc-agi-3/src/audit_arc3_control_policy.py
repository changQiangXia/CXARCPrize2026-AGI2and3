"""Game-held-out preflight for a small residual ARC3 control policy.

The policy consumes only the visible board and recent control history. It is
trained on official-public successful-route checkpoints and compared with the
repeat-last heuristic on game-grouped folds. It is not a production candidate.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from collections import defaultdict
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


DEFAULT_DATA = ROOT / "datasets" / "arc3_public_counterfactual_v1" / "games"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_CONTROL_POLICY_AUDIT.json"
CONTROLS = ("UP", "DOWN", "LEFT", "RIGHT", "INTERACT")
ACTION_INDEX = {name: index for index, name in enumerate(CONTROLS)}
DIRECTIONS = {
    0: (-1, 0),
    1: (1, 0),
    2: (0, -1),
    3: (0, 1),
}
REVERSE_DIRECTIONS = {value: key for key, value in DIRECTIONS.items()}


@dataclass(frozen=True)
class PolicyState:
    game: str
    split: str
    board: np.ndarray
    target: int
    last_action: int
    available: tuple[int, ...]


def _board(text: str) -> np.ndarray:
    rows = text.splitlines()
    if len(rows) != 64 or any(len(row) != 64 for row in rows):
        raise ValueError("expected a 64x64 board")
    return np.asarray(
        [[int(char, 16) for char in row] for row in rows],
        dtype=np.uint8,
    )


def load_states(path: Path = DEFAULT_DATA) -> list[PolicyState]:
    grouped: dict[tuple[str, int, int, str], list[dict[str, Any]]] = (
        defaultdict(list)
    )
    for record_path in sorted(path.glob("*.jsonl")):
        for line in record_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            key = (
                str(record["game"]),
                int(record["level"]),
                int(record["checkpoint_offset"]),
                str(record["state_hash_full"]),
            )
            grouped[key].append(record)
    states = []
    for _, records in sorted(grouped.items()):
        first = records[0]
        target_name = str(first.get("actual_next_action") or "")
        if target_name not in ACTION_INDEX:
            continue
        available_names = {
            str(value).upper()
            for value in (first.get("available_actions") or [])
        }
        available = tuple(
            index
            for index, name in enumerate(CONTROLS)
            if name in available_names or name == target_name
        )
        if len(available) < 2:
            continue
        recent = [
            str(value).upper()
            for value in (first.get("recent_actions") or [])
        ]
        last = next(
            (
                ACTION_INDEX[value]
                for value in reversed(recent)
                if value in ACTION_INDEX
            ),
            -1,
        )
        states.append(
            PolicyState(
                game=str(first["game"]),
                split=str(first["split"]),
                board=_board(str(first["board_ascii"])),
                target=ACTION_INDEX[target_name],
                last_action=last,
                available=available,
            )
        )
    if len({state.game for state in states}) < 5:
        raise RuntimeError("too few games for grouped control-policy audit")
    return states


def _transform_action(
    action: int,
    rotations: int,
    flip_lr: bool,
) -> int:
    if action < 0 or action >= 4:
        return action
    row_delta, col_delta = DIRECTIONS[action]
    for _ in range(rotations % 4):
        row_delta, col_delta = col_delta, -row_delta
    if flip_lr:
        col_delta = -col_delta
    return REVERSE_DIRECTIONS[(row_delta, col_delta)]


def _transform_board(
    board: np.ndarray,
    rotations: int,
    flip_lr: bool,
) -> np.ndarray:
    transformed = np.rot90(board, k=-(rotations % 4))
    if flip_lr:
        transformed = np.fliplr(transformed)
    return np.ascontiguousarray(transformed)


def _transform_targets(
    target: np.ndarray,
    last_action: np.ndarray,
    rotations: int,
    flip_lr: bool,
) -> tuple[np.ndarray, np.ndarray]:
    mapped_target = np.asarray(
        [
            _transform_action(int(value), rotations, flip_lr)
            for value in target
        ],
        dtype=np.int64,
    )
    mapped_last = np.asarray(
        [
            (
                _transform_action(int(value), rotations, flip_lr)
                if int(value) >= 0
                else -1
            )
            for value in last_action
        ],
        dtype=np.int64,
    )
    return mapped_target, mapped_last


class ResidualEncoder(nn.Module):
    def __init__(self, hidden: int = 64) -> None:
        super().__init__()
        self.stem = nn.Sequential(
            nn.Conv2d(16, 32, 3, padding=1),
            nn.GroupNorm(8, 32),
            nn.SiLU(),
            nn.Conv2d(32, 48, 3, padding=1),
            nn.GroupNorm(8, 48),
            nn.SiLU(),
        )
        self.down1 = nn.Sequential(
            nn.Conv2d(48, 48, 4, stride=2, padding=1),
            nn.GroupNorm(8, 48),
            nn.SiLU(),
            _ResidualBlock(48),
        )
        self.down2 = nn.Sequential(
            nn.Conv2d(48, hidden, 4, stride=2, padding=1),
            nn.GroupNorm(8, hidden),
            nn.SiLU(),
            _ResidualBlock(hidden),
        )

    def forward(self, board: torch.Tensor) -> torch.Tensor:
        one_hot = F.one_hot(board.long(), num_classes=16)
        one_hot = one_hot.permute(0, 3, 1, 2).float()
        encoded = self.down2(self.down1(self.stem(one_hot)))
        return encoded.flatten(2).transpose(1, 2)


class _ResidualBlock(nn.Module):
    def __init__(self, channels: int) -> None:
        super().__init__()
        self.body = nn.Sequential(
            nn.Conv2d(channels, channels, 3, padding=1),
            nn.GroupNorm(8, channels),
            nn.SiLU(),
            nn.Conv2d(channels, channels, 3, padding=1),
            nn.GroupNorm(8, channels),
        )

    def forward(self, value: torch.Tensor) -> torch.Tensor:
        return F.silu(value + self.body(value))


def _position_2d(grid: int, dimension: int) -> torch.Tensor:
    half = max(2, dimension // 4)
    frequency = torch.exp(
        -math.log(10_000.0)
        * torch.arange(half, dtype=torch.float32)
        / max(1, half - 1)
    )
    coordinates = torch.arange(grid, dtype=torch.float32)
    rows = coordinates[:, None] * frequency[None, :]
    cols = coordinates[:, None] * frequency[None, :]
    row_encoding = torch.cat(
        [torch.sin(rows), torch.cos(rows)],
        dim=1,
    )
    col_encoding = torch.cat(
        [torch.sin(cols), torch.cos(cols)],
        dim=1,
    )
    positions = torch.cat(
        [
            row_encoding[:, None, :].expand(grid, grid, -1),
            col_encoding[None, :, :].expand(grid, grid, -1),
        ],
        dim=2,
    ).reshape(grid * grid, -1)
    if positions.shape[1] < dimension:
        positions = torch.cat(
            [
                positions,
                torch.zeros(
                    positions.shape[0],
                    dimension - positions.shape[1],
                ),
            ],
            dim=1,
        )
    return positions[:, :dimension]


class CNNResidualPolicy(nn.Module):
    def __init__(self, hidden: int = 64) -> None:
        super().__init__()
        self.encoder = ResidualEncoder(hidden)
        self.action = nn.Embedding(5, hidden)
        self.last = nn.Embedding(6, hidden)
        self.score = nn.Sequential(
            nn.LayerNorm(hidden * 3),
            nn.Linear(hidden * 3, hidden),
            nn.SiLU(),
            nn.Linear(hidden, 1),
        )
        self.prior_weight = nn.Parameter(torch.tensor(1.0))

    def forward(
        self,
        board: torch.Tensor,
        last_action: torch.Tensor,
    ) -> torch.Tensor:
        tokens = self.encoder(board)
        global_context = tokens.mean(dim=1)
        action_embeddings = self.action.weight[None, :, :].expand(
            board.shape[0], -1, -1
        )
        last_embedding = self.last(last_action + 1)[:, None, :].expand(
            -1,
            5,
            -1,
        )
        global_embedding = global_context[:, None, :].expand(-1, 5, -1)
        logits = self.score(
            torch.cat(
                [global_embedding, action_embeddings, last_embedding],
                dim=2,
            )
        ).squeeze(2)
        repeat = torch.arange(5, device=board.device)[None, :].eq(
            last_action[:, None]
        )
        return logits + self.prior_weight * repeat.float()


class Attention2DPolicy(nn.Module):
    def __init__(self, hidden: int = 64, heads: int = 4) -> None:
        super().__init__()
        self.encoder = ResidualEncoder(hidden)
        self.register_buffer(
            "positions",
            _position_2d(16, hidden),
            persistent=True,
        )
        self.action = nn.Embedding(5, hidden)
        self.last = nn.Embedding(6, hidden)
        self.attention = nn.MultiheadAttention(
            hidden,
            heads,
            batch_first=True,
        )
        self.score = nn.Sequential(
            nn.LayerNorm(hidden * 2),
            nn.Linear(hidden * 2, hidden),
            nn.SiLU(),
            nn.Linear(hidden, 1),
        )
        self.prior_weight = nn.Parameter(torch.tensor(1.0))

    def forward(
        self,
        board: torch.Tensor,
        last_action: torch.Tensor,
    ) -> torch.Tensor:
        tokens = self.encoder(board) + self.positions[None, :, :]
        batch = board.shape[0]
        action_embeddings = self.action.weight[None, :, :].expand(
            batch, -1, -1
        )
        last_embedding = self.last(last_action + 1)[:, None, :].expand(
            -1,
            5,
            -1,
        )
        queries = (action_embeddings + last_embedding).reshape(
            batch * 5,
            1,
            -1,
        )
        keys = (
            tokens[:, None, :, :]
            .expand(-1, 5, -1, -1)
            .reshape(batch * 5, tokens.shape[1], tokens.shape[2])
        )
        context, _ = self.attention(
            queries,
            keys,
            keys,
            need_weights=False,
        )
        logits = self.score(
            torch.cat([queries, context], dim=2)
        ).reshape(batch, 5)
        repeat = torch.arange(5, device=board.device)[None, :].eq(
            last_action[:, None]
        )
        return logits + self.prior_weight * repeat.float()


def _new_model(arm: str) -> nn.Module:
    if arm == "cnn_prior":
        return CNNResidualPolicy()
    if arm in {"attention_2d", "attention_2d_d4"}:
        return Attention2DPolicy()
    raise ValueError(f"unknown arm: {arm}")


def _batches(
    states: list[PolicyState],
    *,
    batch_size: int,
    seed: int,
    augment_d4: bool,
) -> list[list[PolicyState]]:
    order = list(range(len(states)))
    random.Random(seed).shuffle(order)
    return [
        [states[index] for index in order[offset : offset + batch_size]]
        for offset in range(0, len(order), batch_size)
    ]


def train(
    states: list[PolicyState],
    *,
    arm: str,
    seed: int,
    epochs: int,
) -> nn.Module:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = _new_model(arm).to(device)
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=1.5e-3,
        weight_decay=1e-3,
    )
    augment = arm == "attention_2d_d4"
    for epoch in range(epochs):
        model.train()
        batches = _batches(
            states,
            batch_size=32,
            seed=seed + epoch * 10_007,
            augment_d4=augment,
        )
        for batch in batches:
            boards = [state.board for state in batch]
            targets = np.asarray(
                [state.target for state in batch],
                dtype=np.int64,
            )
            last_actions = np.asarray(
                [state.last_action for state in batch],
                dtype=np.int64,
            )
            masks = np.zeros((len(batch), 5), dtype=bool)
            for row, state in enumerate(batch):
                masks[row, list(state.available)] = True
            if augment:
                rotations = random.randrange(4)
                flip_lr = bool(random.randrange(2))
                boards = [
                    _transform_board(board, rotations, flip_lr)
                    for board in boards
                ]
                targets, last_actions = _transform_targets(
                    targets,
                    last_actions,
                    rotations,
                    flip_lr,
                )
            x = torch.from_numpy(np.stack(boards)).to(device)
            y = torch.from_numpy(targets).to(device)
            last = torch.from_numpy(last_actions).to(device)
            mask = torch.from_numpy(masks).to(device)
            logits = model(x, last)
            logits = logits.masked_fill(~mask, -1e4)
            loss = F.cross_entropy(logits, y, label_smoothing=0.05)
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 2.0)
            optimizer.step()
    return model


@torch.no_grad()
def predict(
    model: nn.Module,
    states: list[PolicyState],
) -> list[int]:
    device = next(model.parameters()).device
    model.eval()
    predictions = []
    for offset in range(0, len(states), 64):
        batch = states[offset : offset + 64]
        board = torch.from_numpy(
            np.stack([state.board for state in batch])
        ).to(device)
        last = torch.tensor(
            [state.last_action for state in batch],
            dtype=torch.long,
            device=device,
        )
        mask = torch.zeros((len(batch), 5), dtype=torch.bool, device=device)
        for row, state in enumerate(batch):
            mask[row, list(state.available)] = True
        logits = model(board, last).masked_fill(~mask, -1e4)
        predictions.extend(
            int(value)
            for value in logits.argmax(dim=1).cpu().tolist()
        )
    return predictions


def _repeat_baseline(state: PolicyState) -> int:
    if state.last_action in state.available:
        return state.last_action
    return state.available[0]


def _bootstrap_lower(
    values: list[float],
    *,
    iterations: int = 5_000,
    seed: int = 20261025,
) -> float:
    if not values:
        return 0.0
    rng = np.random.default_rng(seed)
    array = np.asarray(values, dtype=float)
    samples = rng.choice(
        array,
        size=(iterations, len(array)),
        replace=True,
    ).mean(axis=1)
    return float(np.quantile(samples, 0.025))


def _metrics(
    states: list[PolicyState],
    predictions: list[int],
) -> dict[str, Any]:
    model_hits = np.asarray(
        [
            prediction == state.target
            for prediction, state in zip(predictions, states)
        ],
        dtype=float,
    )
    baseline_hits = np.asarray(
        [
            _repeat_baseline(state) == state.target
            for state in states
        ],
        dtype=float,
    )
    by_game: dict[str, list[int]] = defaultdict(list)
    for index, state in enumerate(states):
        by_game[state.game].append(index)
    deltas = {}
    per_game = {}
    for game, indexes in sorted(by_game.items()):
        model = float(model_hits[indexes].mean())
        baseline = float(baseline_hits[indexes].mean())
        deltas[game] = model - baseline
        per_game[game] = {
            "samples": len(indexes),
            "model_top1": model,
            "baseline_top1": baseline,
            "delta": model - baseline,
        }
    wins = sum(value > 1e-12 for value in deltas.values())
    losses = sum(value < -1e-12 for value in deltas.values())
    return {
        "samples": len(states),
        "model_top1": float(model_hits.mean()),
        "baseline_top1": float(baseline_hits.mean()),
        "delta": float(model_hits.mean() - baseline_hits.mean()),
        "mean_game_delta": float(statistics.mean(deltas.values())),
        "game_bootstrap_lower": _bootstrap_lower(list(deltas.values())),
        "game_win_tie_loss": {
            "win": wins,
            "tie": len(deltas) - wins - losses,
            "loss": losses,
        },
        "per_game": per_game,
    }


def run_arm(
    states: list[PolicyState],
    *,
    arm: str,
    seed: int,
    epochs: int,
    folds: int,
) -> dict[str, Any]:
    from sklearn.model_selection import GroupKFold

    fixed_train = [state for state in states if state.split == "train"]
    fixed_test = [state for state in states if state.split == "validation"]
    fixed_model = train(
        fixed_train,
        arm=arm,
        seed=seed,
        epochs=epochs,
    )
    fixed = _metrics(fixed_test, predict(fixed_model, fixed_test))

    games = np.asarray([state.game for state in states])
    splitter = GroupKFold(n_splits=folds)
    cv_states = []
    cv_predictions = []
    for fold, (train_indexes, test_indexes) in enumerate(
        splitter.split(states, groups=games)
    ):
        train_states = [states[index] for index in train_indexes]
        test_states = [states[index] for index in test_indexes]
        model = train(
            train_states,
            arm=arm,
            seed=seed + fold,
            epochs=epochs,
        )
        cv_states.extend(test_states)
        cv_predictions.extend(predict(model, test_states))
    cv = _metrics(cv_states, cv_predictions)
    return {
        "arm": arm,
        "seed": seed,
        "epochs": epochs,
        "fixed_split": fixed,
        "grouped_cv": cv,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--arms",
        nargs="+",
        default=["cnn_prior", "attention_2d", "attention_2d_d4"],
    )
    parser.add_argument(
        "--seeds",
        type=int,
        nargs="+",
        default=[20261025],
    )
    parser.add_argument("--epochs", type=int, default=45)
    parser.add_argument("--folds", type=int, default=5)
    args = parser.parse_args()
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required for the preregistered budget")
    states = load_states(args.data.resolve())
    runs = []
    for arm in args.arms:
        for seed in args.seeds:
            result = run_arm(
                states,
                arm=arm,
                seed=seed,
                epochs=args.epochs,
                folds=args.folds,
            )
            runs.append(result)
            cv = result["grouped_cv"]
            print(
                arm,
                seed,
                "cv",
                round(cv["delta"], 4),
                cv["game_win_tie_loss"],
                "fixed",
                round(result["fixed_split"]["delta"], 4),
                flush=True,
            )
    best = max(runs, key=lambda item: item["grouped_cv"]["mean_game_delta"])
    best_cv = best["grouped_cv"]
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(args.data.resolve()),
        "states": len(states),
        "games": len({state.game for state in states}),
        "runs": runs,
        "best_arm": best["arm"],
        "decision": (
            "candidate_for_complete_game_test"
            if best_cv["delta"] >= 0.03
            and best_cv["game_win_tie_loss"]["win"]
            > best_cv["game_win_tie_loss"]["loss"]
            and best_cv["game_bootstrap_lower"] > 0.0
            and best["fixed_split"]["delta"] > 0.0
            else "reject_no_robust_increment"
        ),
        "feature_boundary": (
            "Visible board, legal controls, and recent control history only; "
            "no game ID, source ID, level ID, hidden state, or absolute route "
            "action index."
        ),
        "training_boundary": (
            "Official-public successful-route checkpoints; parametric_25 and "
            "Skyfall were not read; training was serial."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
