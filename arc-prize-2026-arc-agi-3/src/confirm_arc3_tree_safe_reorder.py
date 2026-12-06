"""Confirm the conservative v4 candidate-set-preserving reorder treatment."""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np

from src.experiment_arc3_tree_direction_geometry import (
    DEFAULT_DATASET,
    DEFAULT_HOLDOUT,
    DEFAULT_NOOP_DATASET,
    _fit,
    _load_records,
    _metrics,
    _predict_records,
    _rank,
)
from src.train_arc3_counterfactual_direction_effect_trees import _records
from src.train_arc3_qwen_counterfactual_direction_lora import make_game_folds


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_tree_noopw2_safe_reorder_confirmatory.json"
)
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_TREE_SAFE_REORDER_CONFIRMATION_20261030.json"
)


def _margin(row: dict[str, Any]) -> float:
    scores = sorted(row["probabilities"].values(), reverse=True)
    return scores[0] - scores[1] if len(scores) > 1 else 1.0


def _safe_reorder(
    base_rows: list[dict[str, Any]],
    alt_rows: list[dict[str, Any]],
    *,
    threshold: float,
) -> tuple[list[dict[str, Any]], int]:
    alt_by_id = {row["record_id"]: row for row in alt_rows}
    output = []
    reordered = 0
    for row in base_rows:
        alt = alt_by_id[row["record_id"]]
        treatment = dict(row)
        treatment["top2"] = list(row["top2"])
        treatment["prediction"] = row["prediction"]
        if (
            alt["prediction"] in row["top2"]
            and _margin(alt) >= threshold
        ):
            treatment["prediction"] = alt["prediction"]
            treatment["top2"] = [
                alt["prediction"],
                *[
                    action
                    for action in row["top2"]
                    if action != alt["prediction"]
                ],
            ]
            reordered += int(alt["prediction"] != row["prediction"])
        output.append(treatment)
    return output, reordered


def _subset(rows: list[dict[str, Any]], ids: set[str]) -> list[dict[str, Any]]:
    return [row for row in rows if row["record_id"] in ids]


def _fit_args(args: argparse.Namespace, extra_weight: float) -> SimpleNamespace:
    return SimpleNamespace(
        noop_dataset=args.noop_dataset,
        trees=args.trees,
        max_depth=args.max_depth,
        min_samples_leaf=args.min_samples_leaf,
        extra_weight=extra_weight,
        workers=args.workers,
    )


def run(args: argparse.Namespace) -> dict[str, Any]:
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    records = _load_records(args.dataset, args.noop_dataset)
    holdout = _records(args.holdout / "records.jsonl")
    noop_ids = {
        record["record_id"]
        for record in records
        if record["_dataset_label"] == args.noop_dataset.name
    }
    folds = make_game_folds(records, args.folds)
    base_args = _fit_args(args, 1.0)
    alt_args = _fit_args(args, 2.0)
    seed_results = {}
    for seed in args.seeds:
        base_probabilities: dict[str, dict[str, float]] = {}
        alt_probabilities: dict[str, dict[str, float]] = {}
        fold_results = {}
        for fold in range(args.folds):
            train_records = [
                record
                for record in records
                if folds[record["game"]] != fold
            ]
            test_records = [
                record
                for record in records
                if folds[record["game"]] == fold
            ]
            base_model = _fit(
                train_records,
                base_args,
                variant="base",
                seed=seed + fold,
            )
            alt_model = _fit(
                train_records,
                alt_args,
                variant="base",
                seed=seed + fold,
            )
            base_probabilities.update(
                _predict_records(test_records, base_model, "base")
            )
            alt_probabilities.update(
                _predict_records(test_records, alt_model, "base")
            )
            base_rows = _rank(
                test_records,
                {
                    record["record_id"]: base_probabilities[record["record_id"]]
                    for record in test_records
                },
            )
            alt_rows = _rank(
                test_records,
                {
                    record["record_id"]: alt_probabilities[record["record_id"]]
                    for record in test_records
                },
            )
            treatment_rows, _ = _safe_reorder(
                base_rows,
                alt_rows,
                threshold=args.reorder_margin,
            )
            fold_noop_ids = {
                record["record_id"]
                for record in test_records
                if record["record_id"] in noop_ids
            }
            fold_results[str(fold)] = {
                "noop_states": len(fold_noop_ids),
                "base": _metrics(base_rows),
                "treatment": _metrics(treatment_rows),
                "base_noop": (
                    _metrics(_subset(base_rows, fold_noop_ids))
                    if fold_noop_ids
                    else None
                ),
                "treatment_noop": (
                    _metrics(_subset(treatment_rows, fold_noop_ids))
                    if fold_noop_ids
                    else None
                ),
            }
        base_rows = _rank(records, base_probabilities)
        alt_rows = _rank(records, alt_probabilities)
        treatment_rows, reordered = _safe_reorder(
            base_rows,
            alt_rows,
            threshold=args.reorder_margin,
        )
        base_final = _fit(records, base_args, variant="base", seed=seed)
        alt_final = _fit(records, alt_args, variant="base", seed=seed)
        holdout_base = _rank(
            holdout,
            _predict_records(holdout, base_final, "base"),
        )
        holdout_alt = _rank(
            holdout,
            _predict_records(holdout, alt_final, "base"),
        )
        holdout_treatment, holdout_reordered = _safe_reorder(
            holdout_base,
            holdout_alt,
            threshold=args.reorder_margin,
        )
        base_noop = _subset(base_rows, noop_ids)
        treatment_noop = _subset(treatment_rows, noop_ids)
        seed_results[str(seed)] = {
            "base": _metrics(base_rows),
            "treatment": _metrics(treatment_rows),
            "base_noop": _metrics(base_noop),
            "treatment_noop": _metrics(treatment_noop),
            "holdout_base": _metrics(holdout_base),
            "holdout_treatment": _metrics(holdout_treatment),
            "reordered_rows": reordered,
            "holdout_reordered_rows": holdout_reordered,
            "folds": fold_results,
        }
    noop_fold_deltas = []
    fold_wins = 0
    for fold in range(args.folds):
        fold_deltas = []
        for seed in args.seeds:
            payload = seed_results[str(seed)]["folds"][str(fold)]
            if payload["base_noop"] is None:
                continue
            fold_deltas.append(
                payload["treatment_noop"]["top1"]
                - payload["base_noop"]["top1"]
            )
        if fold_deltas:
            delta = statistics.mean(fold_deltas)
            noop_fold_deltas.append(delta)
            fold_wins += delta > 0
    seed_deltas = {}
    for seed, payload in seed_results.items():
        seed_deltas[seed] = {
            "combined_top1_delta": (
                payload["treatment"]["top1"]
                - payload["base"]["top1"]
            ),
            "combined_top2_delta": (
                payload["treatment"]["top2_recall"]
                - payload["base"]["top2_recall"]
            ),
            "noop_top1_delta": (
                payload["treatment_noop"]["top1"]
                - payload["base_noop"]["top1"]
            ),
            "noop_top2_delta": (
                payload["treatment_noop"]["top2_recall"]
                - payload["base_noop"]["top2_recall"]
            ),
            "holdout_top1_delta": (
                payload["holdout_treatment"]["top1"]
                - payload["holdout_base"]["top1"]
            ),
            "holdout_top2_delta": (
                payload["holdout_treatment"]["top2_recall"]
                - payload["holdout_base"]["top2_recall"]
            ),
        }
    mean_noop_delta = statistics.mean(
        payload["noop_top1_delta"] for payload in seed_deltas.values()
    )
    top2_noninferior = all(
        payload["combined_top2_delta"] >= -1e-12
        and payload["noop_top2_delta"] >= -1e-12
        and payload["holdout_top2_delta"] >= -1e-12
        for payload in seed_deltas.values()
    )
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "plan": str(args.plan.resolve()),
        "plan_id": plan["plan_id"],
        "dataset": str(args.dataset.resolve()),
        "noop_dataset": str(args.noop_dataset.resolve()),
        "holdout": str(args.holdout.resolve()),
        "configuration": {
            "folds": args.folds,
            "seeds": list(args.seeds),
            "trees": args.trees,
            "max_depth": args.max_depth,
            "min_samples_leaf": args.min_samples_leaf,
            "base_extra_weight": 1.0,
            "reorder_extra_weight": 2.0,
            "reorder_margin": args.reorder_margin,
        },
        "seed_results": seed_results,
        "confirmation": {
            "seed_deltas": seed_deltas,
            "noop_fold_deltas": noop_fold_deltas,
            "noop_fold_wins": fold_wins,
            "noop_fold_count": len(noop_fold_deltas),
            "mean_noop_top1_delta": mean_noop_delta,
            "top2_noninferior": top2_noninferior,
            "mde": plan["mde"],
            "minimum_fold_wins": plan["minimum_fold_wins"],
        },
        "claim_boundary": (
            "Local game-disjoint immediate-effect ranking only. The treatment "
            "preserves the control top-two set and only changes ordering."
        ),
    }
    report["confirmation"]["promote"] = (
        mean_noop_delta >= plan["mde"]
        and fold_wins >= plan["minimum_fold_wins"]
        and top2_noninferior
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", type=Path, default=DEFAULT_PLAN)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument(
        "--noop-dataset",
        type=Path,
        default=DEFAULT_NOOP_DATASET,
    )
    parser.add_argument("--holdout", type=Path, default=DEFAULT_HOLDOUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--trees", type=int, default=300)
    parser.add_argument("--max-depth", type=int, default=8)
    parser.add_argument("--min-samples-leaf", type=int, default=3)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--reorder-margin", type=float, default=0.02)
    parser.add_argument(
        "--seeds",
        type=int,
        nargs="+",
        default=[20261030, 20261031, 20261032, 20261033, 20261034],
    )
    args = parser.parse_args()
    report = run(args)
    print(
        json.dumps(
            {
                "confirmation": report["confirmation"],
                "seed_deltas": report["confirmation"]["seed_deltas"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
