"""Audit shallow logical goal trees learned from earlier game levels.

The one-feature threshold audit could either cover few games or produce many
low-precision relational candidates.  This audit trains one tiny decision tree
per target level from earlier levels of the same game and evaluates its
probability as a goal-boundary ranker on the untouched next level.

This is a local public-route mechanism audit, not a complete game policy.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from sklearn.tree import DecisionTreeClassifier

from src.audit_arc3_goal_boundary_features import auc_score
from src.audit_arc3_goal_relational_transfer import (
    DEFAULT_DATASET,
    _collect,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSON = ROOT / "research" / "ARC3_GOAL_TREE_TRANSFER_20261031.json"
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_GOAL_TREE_TRANSFER_20261031.md"
)
MIN_TRAIN_BOUNDARIES = 2
MIN_TRAIN_NEGATIVES = 11
DEPTHS = (1, 2, 3, 4)


def _level_map(
    rows: Sequence[dict[str, Any]],
    family: str,
) -> dict[str, dict[int, list[dict[str, Any]]]]:
    levels: dict[str, dict[int, list[dict[str, Any]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for row in rows:
        levels[str(row["game"])][int(row["level"])].append(
            {
                "game": row["game"],
                "level": row["level"],
                "step": row["step"],
                "label": int(row["label"]),
                "features": row[family],
            }
        )
    return levels


def evaluate_family_depth(
    rows: Sequence[dict[str, Any]],
    family: str,
    depth: int,
    *,
    min_train_boundaries: int = MIN_TRAIN_BOUNDARIES,
    min_train_negatives: int = MIN_TRAIN_NEGATIVES,
) -> dict[str, Any]:
    levels = _level_map(rows, family)
    targets = []
    for game in sorted(levels):
        for target_level in sorted(levels[game]):
            train = [
                row
                for level, items in levels[game].items()
                if level < target_level
                for row in items
            ]
            target = levels[game][target_level]
            train_labels = np.asarray(
                [row["label"] for row in train],
                dtype=int,
            )
            target_labels = np.asarray(
                [row["label"] for row in target],
                dtype=int,
            )
            if (
                not len(train)
                or int(train_labels.sum()) < min_train_boundaries
                or int(len(train) - train_labels.sum())
                < min_train_negatives
                or int(target_labels.sum()) != 1
                or train_labels.min() == train_labels.max()
            ):
                continue
            train_x = np.asarray(
                [row["features"] for row in train],
                dtype=float,
            )
            target_x = np.asarray(
                [row["features"] for row in target],
                dtype=float,
            )
            model = DecisionTreeClassifier(
                max_depth=depth,
                random_state=42,
                class_weight="balanced",
                min_samples_leaf=1,
            )
            model.fit(train_x, train_labels)
            train_prediction = model.predict(train_x).astype(int)
            train_exact = bool(
                np.array_equal(train_prediction, train_labels)
            )
            target_probability = model.predict_proba(target_x)[:, 1]
            target_prediction = (target_probability >= 0.5).astype(int)
            target_auc = auc_score(
                target_labels.tolist(),
                target_probability.tolist(),
            )
            positive_index = int(np.flatnonzero(target_labels)[0])
            positive_score = float(target_probability[positive_index])
            negative_scores = [
                float(probability)
                for index, probability in enumerate(target_probability)
                if not target_labels[index]
            ]
            greater = sum(score > positive_score for score in negative_scores)
            tied = sum(score == positive_score for score in negative_scores)
            rank = 1.0 + greater + 0.5 * tied
            targets.append(
                {
                    "game": game,
                    "target_level": target_level,
                    "train_rows": len(train),
                    "train_boundaries": int(train_labels.sum()),
                    "train_negatives": int(
                        len(train) - train_labels.sum()
                    ),
                    "train_exact": train_exact,
                    "target_auc": target_auc,
                    "target_boundary_rank": rank,
                    "target_boundary_top1": (
                        greater == 0 and tied == 0
                    ),
                    "target_exact": bool(
                        np.array_equal(target_prediction, target_labels)
                    ),
                    "tree_nodes": int(model.tree_.node_count),
                    "tree_depth": int(model.tree_.max_depth),
                }
            )
    exact_training = [row for row in targets if row["train_exact"]]
    auc_values = [row["target_auc"] for row in exact_training]
    by_game: dict[str, list[float]] = defaultdict(list)
    for row in exact_training:
        by_game[row["game"]].append(float(row["target_auc"]))
    game_auc = {
        game: statistics.mean(values)
        for game, values in sorted(by_game.items())
    }
    return {
        "family": family,
        "depth": depth,
        "eligible_targets": len(targets),
        "train_exact_targets": len(exact_training),
        "train_exact_rate": len(exact_training) / max(1, len(targets)),
        "target_auc_mean": (
            statistics.mean(auc_values) if auc_values else None
        ),
        "target_auc_median": (
            statistics.median(auc_values) if auc_values else None
        ),
        "target_auc_at_least_075": sum(
            value >= 0.75 for value in auc_values
        ),
        "target_auc_at_least_080": sum(
            value >= 0.80 for value in auc_values
        ),
        "target_boundary_top1": sum(
            row["target_boundary_top1"] for row in exact_training
        ),
        "target_exact": sum(
            row["target_exact"] for row in exact_training
        ),
        "game_auc": game_auc,
        "games_at_least_075": sum(
            value >= 0.75 for value in game_auc.values()
        ),
        "details": targets,
    }


def _promotion_gate(row: dict[str, Any]) -> bool:
    return bool(
        row["train_exact_rate"] >= 0.80
        and (row["target_auc_mean"] or 0.0) >= 0.75
        and row["games_at_least_075"] >= 8
        and row["target_exact"]
        / max(1, row["train_exact_targets"])
        >= 0.50
    )


def build_report(dataset: Path) -> dict[str, Any]:
    rows, errors = _collect(dataset)
    results = []
    for family in ("static", "relational", "combined"):
        for depth in DEPTHS:
            result = evaluate_family_depth(rows, family, depth)
            result["promising"] = _promotion_gate(result)
            results.append(result)
    promoted = [row for row in results if row["promising"]]
    best = sorted(
        results,
        key=lambda row: (
            -int(row["promising"]),
            -(row["target_auc_mean"] or 0.0),
            -row["games_at_least_075"],
            row["depth"],
        ),
    )[0]
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset),
        "rows": len(rows),
        "games": len({row["game"] for row in rows}),
        "replay_errors": errors,
        "protocol": {
            "training": "earlier levels of the same game only",
            "target": "untouched next level",
            "minimum_prior_boundaries": MIN_TRAIN_BOUNDARIES,
            "minimum_prior_negatives": MIN_TRAIN_NEGATIVES,
            "models": [
                "DecisionTreeClassifier(max_depth=d, class_weight=balanced)"
                for d in DEPTHS
            ],
            "depths": list(DEPTHS),
            "feature_families": ["static", "relational", "combined"],
            "primary_metric": "target-level goal-boundary AUC",
            "promotion_gate": {
                "train_exact_rate": 0.80,
                "mean_target_auc": 0.75,
                "games_with_mean_auc_at_least_075": 8,
                "target_exact_rate": 0.50,
            },
        },
        "results": results,
        "best": {
            key: best[key]
            for key in (
                "family",
                "depth",
                "eligible_targets",
                "train_exact_targets",
                "train_exact_rate",
                "target_auc_mean",
                "target_auc_median",
                "target_auc_at_least_075",
                "target_auc_at_least_080",
                "target_boundary_top1",
                "target_exact",
                "games_at_least_075",
                "promising",
            )
        },
        "decision": (
            "shallow_goal_tree_promising"
            if promoted
            else "reject_shallow_goal_tree_transfer"
        ),
        "claim_boundary": (
            "Public-route cross-level audit only. A goal-boundary probability "
            "is not a complete goal policy, route-safety guarantee, hidden "
            "score, or dev-ready mechanism."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 shallow goal-tree transfer",
        "",
        f"Recorded: `{report['created_at']}`",
        "",
        "## Protocol",
        "",
        f"- rows: `{report['rows']}`",
        f"- games: `{report['games']}`",
        "- train one tree per target using earlier levels of the same game",
        "- require two prior boundaries and eleven negatives",
        "- target next level is completely untouched",
        "- promotion gate is recorded in the JSON before comparison",
        "",
        "## Results",
        "",
        "| Family | Depth | Train-exact | Mean target AUC | AUC>=.75 | Boundary top1 | Exact target | Games AUC>=.75 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in report["results"]:
        lines.append(
            f"| `{row['family']}` | {row['depth']} | "
            f"{row['train_exact_targets']}/{row['eligible_targets']} | "
            f"{row['target_auc_mean'] or 0.0:.4f} | "
            f"{row['target_auc_at_least_075']} | "
            f"{row['target_boundary_top1']} | {row['target_exact']} | "
            f"{row['games_at_least_075']} |"
        )
    lines.extend(
        [
            "",
            f"Decision: `{report['decision']}`.",
            "",
            report["claim_boundary"],
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    args = parser.parse_args()
    report = build_report(args.dataset)
    args.output_json.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.output_markdown.write_text(
        render_markdown(report) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "best": report["best"],
                "results": [
                    {
                        key: row[key]
                        for key in (
                            "family",
                            "depth",
                            "train_exact_targets",
                            "eligible_targets",
                            "target_auc_mean",
                            "target_auc_at_least_075",
                            "target_boundary_top1",
                            "target_exact",
                            "games_at_least_075",
                            "promising",
                        )
                    }
                    for row in report["results"]
                ],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
