"""Audit history-model reranking while preserving the v4 top-two set."""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.experiment_arc3_tree_history_features import _metrics
from src.train_arc3_counterfactual_direction_effect_trees import _records


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_V4_REPORT = (
    ROOT / "research" / "ARC3_COUNTERFACTUAL_DIRECTION_EFFECT_TREES_V4_CV.json"
)
DEFAULT_V4_DENSE = ROOT / "research" / "ARC3_TREE_DENSE_SKYFALL_V4_20261030.json"
DEFAULT_NOOP = ROOT / "datasets" / "arc3_public_noop_direction_v1"
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_TREE_HISTORY_SAFE_REORDER_AUDIT_20261030.json"
)


def _safe_reorder(
    base_rows: list[dict[str, Any]],
    alternative_rows: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], int]:
    alternative = {row["record_id"]: row for row in alternative_rows}
    result = []
    changed = 0
    for row in base_rows:
        alt = alternative[row["record_id"]]
        treatment = dict(row)
        treatment["prediction"] = row["prediction"]
        treatment["top2"] = list(row["top2"])
        if alt["prediction"] in row["top2"]:
            treatment["prediction"] = alt["prediction"]
            treatment["top2"] = [
                alt["prediction"],
                *[action for action in row["top2"] if action != alt["prediction"]],
            ]
            changed += int(alt["prediction"] != row["prediction"])
        result.append(treatment)
    return result, changed


def _subset(rows: list[dict[str, Any]], ids: set[str]) -> list[dict[str, Any]]:
    return [row for row in rows if row["record_id"] in ids]


def _top2_set_equal(
    base_rows: list[dict[str, Any]],
    treatment_rows: list[dict[str, Any]],
) -> bool:
    treatment = {row["record_id"]: row for row in treatment_rows}
    return all(
        set(row["top2"]) == set(treatment[row["record_id"]]["top2"])
        for row in base_rows
    )


def _game_gain_count(
    base_rows: list[dict[str, Any]],
    treatment_rows: list[dict[str, Any]],
) -> tuple[int, dict[str, int]]:
    treatment = {row["record_id"]: row for row in treatment_rows}
    games = defaultdict(int)
    for row in base_rows:
        after = treatment[row["record_id"]]
        before_hit = row["prediction"] in row["positive_actions"]
        after_hit = after["prediction"] in row["positive_actions"]
        games[row["game"]] += int(after_hit) - int(before_hit)
    return sum(value > 0 for value in games.values()), dict(sorted(games.items()))


def audit(
    base_report_path: Path,
    history_report_path: Path,
    dense_base_path: Path,
    noop_dataset: Path,
    folds_by_game: dict[str, int],
) -> dict[str, Any]:
    base_report = json.loads(base_report_path.read_text(encoding="utf-8"))
    history_report = json.loads(history_report_path.read_text(encoding="utf-8"))
    dense_base = json.loads(dense_base_path.read_text(encoding="utf-8"))
    noop_ids = {
        record["record_id"]
        for record in _records(noop_dataset / "records.jsonl")
    }
    base_oof = base_report["oof_rows"]
    history_oof = history_report["oof_rows"]
    base_dense = dense_base["rows"]
    history_dense = history_report["dense_rows"]
    oof, oof_changed = _safe_reorder(base_oof, history_oof)
    dense, dense_changed = _safe_reorder(base_dense, history_dense)
    noop_base = _subset(base_oof, noop_ids)
    noop_treatment = _subset(oof, noop_ids)
    noop_fold_deltas = {}
    for fold in sorted(set(folds_by_game.values())):
        base_fold = [
            row for row in noop_base if folds_by_game[row["game"]] == fold
        ]
        treatment_fold = [
            row
            for row in noop_treatment
            if folds_by_game[row["game"]] == fold
        ]
        if not base_fold:
            continue
        noop_fold_deltas[str(fold)] = (
            _metrics(treatment_fold)["top1"]
            - _metrics(base_fold)["top1"]
        )
    base_oof_metrics = _metrics(base_oof)
    oof_metrics = _metrics(oof)
    base_noop_metrics = _metrics(noop_base)
    noop_metrics = _metrics(noop_treatment)
    base_dense_metrics = _metrics(base_dense)
    dense_metrics = _metrics(dense)
    game_gains, game_deltas = _game_gain_count(base_oof, oof)
    return {
        "history_report": str(history_report_path.resolve()),
        "seed": history_report.get("seed"),
        "history_feature_set": history_report.get("history_feature_set"),
        "max_depth": history_report.get("max_depth"),
        "min_samples_leaf": history_report.get("min_samples_leaf"),
        "oof": {
            "base": base_oof_metrics,
            "treatment": oof_metrics,
            "top1_delta": oof_metrics["top1"] - base_oof_metrics["top1"],
            "top2_delta": (
                oof_metrics["top2_recall"]
                - base_oof_metrics["top2_recall"]
            ),
            "reordered_rows": oof_changed,
            "top2_set_equal": _top2_set_equal(base_oof, oof),
            "game_gains": game_gains,
            "game_top1_deltas": game_deltas,
        },
        "noop": {
            "base": base_noop_metrics,
            "treatment": noop_metrics,
            "top1_delta": noop_metrics["top1"] - base_noop_metrics["top1"],
            "top2_delta": (
                noop_metrics["top2_recall"]
                - base_noop_metrics["top2_recall"]
            ),
            "fold_top1_deltas": noop_fold_deltas,
        },
        "dense_skyfall": {
            "base": base_dense_metrics,
            "treatment": dense_metrics,
            "top1_delta": (
                dense_metrics["top1"] - base_dense_metrics["top1"]
            ),
            "top2_delta": (
                dense_metrics["top2_recall"]
                - base_dense_metrics["top2_recall"]
            ),
            "reordered_rows": dense_changed,
            "top2_set_equal": _top2_set_equal(base_dense, dense),
        },
    }


def summarize(seed_results: list[dict[str, Any]], mde: float) -> dict[str, Any]:
    mean_oof_delta = statistics.mean(
        result["oof"]["top1_delta"] for result in seed_results
    )
    mean_noop_delta = statistics.mean(
        result["noop"]["top1_delta"] for result in seed_results
    )
    mean_dense_delta = statistics.mean(
        result["dense_skyfall"]["top1_delta"] for result in seed_results
    )
    fold_deltas = defaultdict(list)
    game_gains = defaultdict(int)
    for result in seed_results:
        for fold, delta in result["noop"]["fold_top1_deltas"].items():
            fold_deltas[fold].append(delta)
        for game, delta in result["oof"]["game_top1_deltas"].items():
            game_gains[game] += delta
    fold_means = {
        fold: statistics.mean(values) for fold, values in sorted(fold_deltas.items())
    }
    positive_folds = sum(value > 1e-12 for value in fold_means.values())
    positive_games = sum(value > 1e-12 for value in game_gains.values())
    top2_safe = all(
        result["oof"]["top2_set_equal"]
        and result["dense_skyfall"]["top2_set_equal"]
        and result["oof"]["top2_delta"] >= -1e-12
        and result["noop"]["top2_delta"] >= -1e-12
        and result["dense_skyfall"]["top2_delta"] >= -1e-12
        for result in seed_results
    )
    keep = (
        mean_oof_delta >= mde
        and mean_noop_delta >= 0
        and mean_dense_delta >= 0
        and top2_safe
        and positive_folds >= 2
        and positive_games >= 2
    )
    return {
        "seeds": len(seed_results),
        "mean_oof_top1_delta": mean_oof_delta,
        "mean_noop_top1_delta": mean_noop_delta,
        "mean_dense_top1_delta": mean_dense_delta,
        "top2_safe": top2_safe,
        "positive_noop_folds": positive_folds,
        "noop_fold_mean_deltas": fold_means,
        "positive_games": positive_games,
        "game_cumulative_top1_deltas": dict(sorted(game_gains.items())),
        "mde": mde,
        "keep": keep,
        "status": "keep" if keep else "reject",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-report", type=Path, default=DEFAULT_V4_REPORT)
    parser.add_argument("--dense-base", type=Path, default=DEFAULT_V4_DENSE)
    parser.add_argument("--noop-dataset", type=Path, default=DEFAULT_NOOP)
    parser.add_argument("--history-report", type=Path, nargs="+", required=True)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--mde", type=float, default=0.005)
    args = parser.parse_args()
    base_report = json.loads(args.base_report.read_text(encoding="utf-8"))
    folds_by_game = base_report["fold_by_game"]
    seed_results = [
        audit(
            args.base_report,
            path,
            args.dense_base,
            args.noop_dataset,
            folds_by_game,
        )
        for path in args.history_report
    ]
    grouped = {}
    for result in seed_results:
        grouped.setdefault(result["history_feature_set"], []).append(result)
    summaries = {
        feature_set: summarize(results, args.mde)
        for feature_set, results in sorted(grouped.items())
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "base_report": str(args.base_report.resolve()),
        "dense_base": str(args.dense_base.resolve()),
        "results": seed_results,
        "summaries": summaries,
        "claim_boundary": (
            "Game-disjoint immediate-effect ranking only. The v4 top-two set "
            "is never changed; only its ordering may change."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summaries, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
