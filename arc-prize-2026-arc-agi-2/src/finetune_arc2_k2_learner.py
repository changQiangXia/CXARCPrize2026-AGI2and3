"""Continue-train the 6.4M-parameter K2 in-context learner on ARC2 training tasks."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
LEARNER_ROOT = ROOT / "research" / "public_refresh_20261101" / "frozen_learner_data"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(LEARNER_ROOT))

from audit_arc2_frozen_learner import (  # noqa: E402
    _load_tasks,
    _predict_tasks,
    _task_score,
)
import learner  # noqa: E402
from flywheel import icl, train as k2train  # noqa: E402
from flywheel.tasks import pairs_from_json  # noqa: E402


DEFAULT_OUTPUT = ROOT / "models" / "arc2_k2_arc_train_ft"


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _task_fold(task_id: str) -> int:
    return int(hashlib.sha256(task_id.encode()).hexdigest()[:8], 16) % 10


def _families(
    challenges: dict[str, Any],
    task_ids: list[str],
) -> list[list[list[tuple[np.ndarray, np.ndarray]]]]:
    families = []
    for task_id in task_ids:
        rule = pairs_from_json(challenges[task_id]["train"])
        families.append([rule])
    return families


def _validation_score(
    model: Any,
    challenges: dict[str, Any],
    solutions: dict[str, Any],
    task_ids: list[str],
    side: int,
) -> tuple[float, dict[str, Any]]:
    tasks = _load_tasks(challenges, task_ids, side)
    prediction = _predict_tasks(model, tasks, side)
    submission = {}
    for task_id in task_ids:
        rows = []
        for item in prediction[task_id]:
            attempts = item["attempts"] or [np.asarray([[0]], dtype=int)]
            first = attempts[0].astype(int).tolist()
            second = (
                attempts[1].astype(int).tolist()
                if len(attempts) > 1
                else first
            )
            rows.append({"attempt_1": first, "attempt_2": second})
        submission[task_id] = rows
    score, solved = _task_score(
        submission,
        {task_id: solutions[task_id] for task_id in task_ids},
    )
    return score, {
        "score": score,
        "solved": sorted(solved),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--steps", type=int, default=4000)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--pairs", type=int, default=4)
    parser.add_argument("--lr", type=float, default=5e-5)
    parser.add_argument("--warmup", type=int, default=200)
    parser.add_argument("--eval-every", type=int, default=500)
    parser.add_argument("--val-limit", type=int, default=24)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.steps <= 0 or args.batch <= 0 or args.pairs <= 0:
        raise SystemExit("steps, batch and pairs must be positive")
    if args.eval_every < 0:
        raise SystemExit("eval-every must be nonnegative")

    output = args.output_dir.resolve()
    if output.exists() and any(output.iterdir()):
        raise SystemExit(f"refusing to overwrite non-empty output: {output}")
    output.mkdir(parents=True, exist_ok=True)

    challenges = _load(ROOT / "input" / "arc-agi_training_challenges.json")
    solutions = _load(ROOT / "input" / "arc-agi_training_solutions.json")
    evaluation_ids = set(
        _load(ROOT / "input" / "arc-agi_evaluation_challenges.json")
    )
    test_ids = set(_load(ROOT / "input" / "arc-agi_test_challenges.json"))
    overlap = (set(challenges) & evaluation_ids) | (set(challenges) & test_ids)
    eligible_ids = sorted(set(challenges) - overlap)
    if not eligible_ids:
        raise RuntimeError("no eligible training tasks after excluding eval/test IDs")

    validation_ids = sorted(
        task_id for task_id in eligible_ids if _task_fold(task_id) == 0
    )[: args.val_limit]
    validation_set = set(validation_ids)
    train_ids = [
        task_id for task_id in eligible_ids if task_id not in validation_set
    ]
    families = _families(challenges, train_ids)
    manifest = {
        "schema_version": 1,
        "source_model": str(LEARNER_ROOT),
        "source_model_sha256": (
            "03b3344ff6c1f54b0d2df9932789ead4824b6e89a6f307d02d77e1276fb33330"
        ),
        "train_tasks": len(train_ids),
        "validation_tasks": len(validation_ids),
        "validation_ids": validation_ids,
        "excluded_evaluation_overlap": sorted(set(challenges) & evaluation_ids),
        "excluded_test_overlap": sorted(set(challenges) & test_ids),
        "config": {
            "steps": args.steps,
            "batch": args.batch,
            "pairs": args.pairs,
            "lr": args.lr,
            "warmup": args.warmup,
            "seed": args.seed,
        },
    }
    _write(output / "training_manifest.json", manifest)
    if args.dry_run:
        print(json.dumps(manifest, indent=2, sort_keys=True))
        return

    model = learner.load(str(LEARNER_ROOT), args.device)
    cfg = k2train.TrainConfig(
        steps=args.steps,
        batch=args.batch,
        pairs=args.pairs,
        lr=args.lr,
        warmup=args.warmup,
        augment=True,
        seed=args.seed,
    )
    rng = np.random.default_rng(args.seed)
    torch.manual_seed(args.seed)
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=args.lr,
        weight_decay=cfg.weight_decay,
        betas=(0.9, 0.95),
    )
    model.train()
    losses = []
    history = []
    best_score = -1.0
    best_path = None
    started = time.time()
    for step in range(args.steps):
        for group in optimizer.param_groups:
            group["lr"] = k2train.lr_at(step, cfg)
        batch = k2train.batch(families, rng, cfg, model.cfg.side, args.device)
        loss = icl.loss(model, *batch)
        if not torch.isfinite(loss):
            raise RuntimeError(f"non-finite training loss at step {step + 1}")
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), cfg.clip)
        optimizer.step()
        losses.append(float(loss.detach().cpu()))
        completed = step + 1
        should_eval = (
            args.eval_every > 0 and completed % args.eval_every == 0
        ) or completed == args.steps
        if should_eval:
            model.eval()
            score, validation = _validation_score(
                model,
                challenges,
                solutions,
                validation_ids,
                model.cfg.side,
            )
            row = {
                "step": completed,
                "train_loss_mean": float(np.mean(losses)),
                "validation": validation,
                "elapsed_seconds": time.time() - started,
            }
            history.append(row)
            _write(output / "training_history.json", history)
            if score > best_score:
                best_score = score
                candidate = output / f"best_step_{completed}"
                icl.save(model, candidate)
                _write(candidate / "selection.json", row)
                best_path = candidate
                _write(
                    output / "best_model.json",
                    {"step": completed, "score": score, "path": str(candidate)},
                )
            print(json.dumps(row, sort_keys=True), flush=True)
            losses = []
            model.train()

    final = output / "final"
    icl.save(model, final)
    result = {
        "schema_version": 1,
        "elapsed_seconds": time.time() - started,
        "best_validation_score": best_score,
        "history": history,
        "final_model": str(final),
        "best_model": str(best_path) if best_path is not None else None,
    }
    _write(output / "training_result.json", result)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
