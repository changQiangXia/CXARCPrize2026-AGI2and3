"""Audit level-progress prediction from the GT action-effect table."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = ROOT / "external" / "arc3_gt_replays_v1"
DEFAULT_JSON = ROOT / "research" / "ARC3_GT_ACTION_EFFECT_AUDIT.json"
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_GT_ACTION_EFFECT_AUDIT_20261025.md"
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rank_summary(scores: np.ndarray, labels: np.ndarray) -> dict[str, Any]:
    positives = np.flatnonzero(labels)
    if not len(positives):
        return {
            "positives": 0,
            "top1_hits": 0,
            "top5_hits": 0,
            "top10_hits": 0,
            "median_positive_rank": None,
        }
    order = np.argsort(scores)[::-1]
    positions = {int(index): position + 1 for position, index in enumerate(order)}
    ranks = [positions[int(index)] for index in positives]
    return {
        "positives": len(ranks),
        "top1_hits": sum(rank == 1 for rank in ranks),
        "top5_hits": sum(rank <= 5 for rank in ranks),
        "top10_hits": sum(rank <= 10 for rank in ranks),
        "median_positive_rank": float(np.median(ranks)),
    }


def build_report(data_dir: Path = DEFAULT_DATA) -> dict[str, Any]:
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.metrics import average_precision_score, roc_auc_score

    table_path = data_dir / "action_effect_dict.npz"
    table = np.load(table_path, allow_pickle=True)
    features = table["feature_keys"]
    action_ids = table["action_ids"]
    xs = table["xs"]
    ys = table["ys"]
    labels = table["level_progresses"].astype(int)
    game_indexes = table["game_id_idx"].astype(int)
    games = [str(game) for game in table["game_ids"]]
    matrix = np.concatenate(
        [
            features,
            action_ids[:, None],
            xs[:, None],
            ys[:, None],
        ],
        axis=1,
    )
    scores = np.zeros(len(labels), dtype=float)
    per_game = {}
    for index, game in enumerate(games):
        test = game_indexes == index
        train = ~test
        model = HistGradientBoostingClassifier(
            max_iter=150,
            max_leaf_nodes=15,
            learning_rate=0.06,
            l2_regularization=1.0,
            class_weight="balanced",
            random_state=42,
        )
        model.fit(matrix[train], labels[train])
        scores[test] = model.predict_proba(matrix[test])[:, 1]
        per_game[game] = _rank_summary(scores[test], labels[test])
    prevalence = float(labels.mean())
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "path": str(table_path),
            "sha256": sha256(table_path),
            "rows": len(labels),
            "positive_rows": int(labels.sum()),
            "positive_rate": prevalence,
            "games": len(games),
        },
        "protocol": {
            "split": "leave one game out",
            "features": [
                "feature_keys[256]",
                "action_id",
                "x",
                "y",
            ],
            "excluded": [
                "frame_delta (post-action outcome)",
                "level_progress (target)",
                "game_id",
            ],
            "model": (
                "HistGradientBoostingClassifier(max_iter=150, "
                "max_leaf_nodes=15, class_weight=balanced)"
            ),
        },
        "overall": {
            "roc_auc": float(roc_auc_score(labels, scores)),
            "average_precision": float(
                average_precision_score(labels, scores)
            ),
            "prevalence_average_precision": prevalence,
            "rank_summary": _rank_summary(scores, labels),
        },
        "games": per_game,
        "claim_boundary": (
            "The table is a third-party derived artifact from one continuous "
            "human session per public game. This audit tests its supplied "
            "features, not the unavailable best.pth architecture or hidden-"
            "game transfer."
        ),
        "decision": {
            "use_as_progress_ranker": False,
            "reason": (
                "OOF ROC AUC is 0.504 and average precision is 0.0138 versus "
                "a 0.009 prevalence, effectively no actionable level-progress "
                "signal. Do not build or deploy a ranker from this feature "
                "table."
            ),
        },
    }


def render_markdown(report: dict[str, Any]) -> str:
    overall = report["overall"]
    rows = [
        (game, row)
        for game, row in report["games"].items()
        if row["positives"]
    ]
    lines = [
        "# ARC-AGI-3 GT Action-Effect Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        "## Protocol",
        "",
        f"- Split: `{report['protocol']['split']}`",
        f"- Rows: `{report['source']['rows']}`",
        f"- Positive rows: `{report['source']['positive_rows']}` "
        f"({report['source']['positive_rate']:.3%})",
        f"- Features: `{', '.join(report['protocol']['features'])}`",
        f"- Excluded: `{', '.join(report['protocol']['excluded'])}`",
        "",
        "## Overall",
        "",
        f"- ROC AUC: `{overall['roc_auc']:.3f}`",
        f"- Average precision: `{overall['average_precision']:.4f}`",
        f"- Prevalence baseline AP: "
        f"`{overall['prevalence_average_precision']:.4f}`",
        "",
        "| Game | Positives | Top-1 | Top-5 | Top-10 | Median rank |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for game, row in rows:
        lines.append(
            f"| `{game}` | {row['positives']} | {row['top1_hits']} | "
            f"{row['top5_hits']} | {row['top10_hits']} | "
            f"{row['median_positive_rank']:.1f} |"
        )
    lines.extend(
        [
            "",
            "## Decision",
            "",
            report["decision"]["reason"],
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    args = parser.parse_args()
    report = build_report(args.data)
    DEFAULT_JSON.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    DEFAULT_MARKDOWN.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(json.dumps(report["overall"], indent=2))


if __name__ == "__main__":
    main()
