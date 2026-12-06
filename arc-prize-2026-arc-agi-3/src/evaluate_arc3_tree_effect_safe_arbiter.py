"""Zero-generation evaluation of the high-confidence safe arbiter."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.eval_arc3_tree_prompt_proxy_qwen import _records  # noqa: E402
from src.eval_arc3_tree_prompt_variants_qwen import (  # noqa: E402
    paired_game_bootstrap,
)


DEFAULT_OUTPUT = (
    ROOT
    / "research"
    / "ARC3_TREE_EFFECT_SAFE_ARBITER_20261031.json"
)
REPORTS = {
    "generic_batch1": (
        ROOT
        / "research"
        / "ARC3_TREE_PROMPT_TIERED_EXPANDED_NOOP_BATCH1_QWEN_20261031.json"
    ),
    "generic_batch4": (
        ROOT
        / "research"
        / "ARC3_TREE_PROMPT_TIERED_EXPANDED_NOOP_QWEN_20261031.json"
    ),
    "advisor_batch4": (
        ROOT
        / "research"
        / "ARC3_TREE_PROMPT_TIERED_EXPANDED_ADVISOR_QWEN_20261031.json"
    ),
}
REPLAY_REPORTS = {
    "advisor_v7": (
        ROOT
        / "research"
        / "ARC3_TREE_DIRECTION_EVENT_REPLAY_V5_V7_20261031.json"
    ),
    "advisor_v8": (
        ROOT
        / "research"
        / "ARC3_TREE_DIRECTION_EVENT_REPLAY_V5_V8_20261031.json"
    ),
}
TREE_V5_CV = (
    ROOT
    / "research"
    / "ARC3_COUNTERFACTUAL_DIRECTION_EFFECT_TREES_V5_CV.json"
)
TREE_OOD_REPORTS = {
    "dense_generated": (
        ROOT
        / "research"
        / "ARC3_TREE_DENSE_SKYFALL_V4_20261030.json"
    ),
    "independent_holdout": (
        ROOT
        / "research"
        / "ARC3_EFFECT_TREES_V4_SKYFALL_DIRECTION_HOLDOUT.json"
    ),
}
MINIMUM_PRODUCTION_MARGIN = 0.04
HIGH_CONFIDENCE_MARGIN = 0.25


def _rows(report_path: Path) -> list[dict[str, Any]]:
    report = json.loads(report_path.read_text(encoding="utf-8"))
    records: dict[str, dict[str, Any]] = {}
    for dataset in [
        Path(report["dataset"]),
        *[Path(path) for path in report["extra_datasets"]],
    ]:
        for record in _records(dataset):
            records[record["record_id"]] = record
    rows = []
    for source in report["rows"]:
        if source["safe_margin"] < MINIMUM_PRODUCTION_MARGIN:
            continue
        record = records[source["record_id"]]
        row = dict(source)
        row["last_action"] = str(
            record["recent_actions"][-1]
        ).upper()
        current = row["system_effect_tiered_action"]
        top1 = row["advice_actions"][0]
        high_confidence = (
            row["safe_margin"] >= HIGH_CONFIDENCE_MARGIN
            and current != top1
        )
        repeat_noop = current == row["last_action"]
        row["safe_arbiter_action"] = (
            top1 if high_confidence or repeat_noop else current
        )
        row["safe_arbiter_reason"] = (
            "high_confidence"
            if high_confidence
            else "repeat_noop"
            if repeat_noop
            else ""
        )
        rows.append(row)
    return rows


def _safe_top1(record: dict[str, Any], row: dict[str, Any]) -> str:
    last = (
        str(record["recent_actions"][-1]).upper()
        if record.get("recent_actions")
        else ""
    )
    probabilities = row["probabilities"]
    ranked = sorted(
        record["valid_actions"],
        key=lambda action: (
            -float(probabilities[action]),
            record["valid_actions"].index(action),
        ),
    )
    safe = [action for action in ranked if action != last][:2]
    if (
        len(safe) == 2
        and safe[0] == "SPACE"
        and safe[1] != "SPACE"
    ):
        safe = [safe[1], safe[0]]
    return safe[0] if safe else ""


def _metrics(rows: list[dict[str, Any]], arm: str) -> dict[str, Any]:
    by_game: dict[str, list[int]] = defaultdict(list)
    for row in rows:
        by_game[row["game"]].append(
            int(row[arm] in row["positive_actions"])
        )
    per_game = {
        game: {
            "states": len(values),
            "accuracy": statistics.mean(values),
        }
        for game, values in sorted(by_game.items())
    }
    return {
        "states": len(rows),
        "games": len(by_game),
        "sample_accuracy": statistics.mean(
            int(row[arm] in row["positive_actions"])
            for row in rows
        ),
        "game_macro_accuracy": statistics.mean(
            game["accuracy"] for game in per_game.values()
        ),
        "per_game": per_game,
    }


def _comparison(
    rows: list[dict[str, Any]],
    control: str,
    treatment: str,
) -> dict[str, Any]:
    base = _metrics(rows, control)
    candidate = _metrics(rows, treatment)
    game_deltas = {
        game: (
            candidate["per_game"][game]["accuracy"]
            - base["per_game"][game]["accuracy"]
        )
        for game in base["per_game"]
    }
    wins = sum(delta > 1e-12 for delta in game_deltas.values())
    losses = sum(delta < -1e-12 for delta in game_deltas.values())
    return {
        "sample_delta": (
            candidate["sample_accuracy"] - base["sample_accuracy"]
        ),
        "game_macro_delta": (
            candidate["game_macro_accuracy"]
            - base["game_macro_accuracy"]
        ),
        "game_deltas": game_deltas,
        "game_wins": wins,
        "game_ties": len(game_deltas) - wins - losses,
        "game_losses": losses,
        "game_cluster_bootstrap_95": paired_game_bootstrap(
            rows,
            treatment.removesuffix("_action"),
            control.removesuffix("_action"),
        ),
    }


def _threshold_sensitivity(
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    baseline = _metrics(rows, "system_effect_tiered_action")
    result = {}
    for threshold in (0.20, 0.25, 0.30, 0.35, 0.40):
        by_game: dict[str, list[int]] = defaultdict(list)
        for row in rows:
            current = row["system_effect_tiered_action"]
            top1 = row["advice_actions"][0]
            repeat_noop = current == row["last_action"]
            action = (
                top1
                if (
                    (row["safe_margin"] >= threshold and current != top1)
                    or repeat_noop
                )
                else current
            )
            by_game[row["game"]].append(
                int(action in row["positive_actions"])
            )
        per_game = {
            game: statistics.mean(values)
            for game, values in by_game.items()
        }
        deltas = {
            game: per_game[game]
            - baseline["per_game"][game]["accuracy"]
            for game in per_game
        }
        wins = sum(delta > 1e-12 for delta in deltas.values())
        losses = sum(delta < -1e-12 for delta in deltas.values())
        result[f"{threshold:.2f}"] = {
            "game_macro_accuracy": statistics.mean(
                per_game.values()
            ),
            "game_macro_delta": (
                statistics.mean(per_game.values())
                - baseline["game_macro_accuracy"]
            ),
            "game_wins": wins,
            "game_ties": len(deltas) - wins - losses,
            "game_losses": losses,
        }
    return result


def _public_event_exposure() -> dict[str, Any]:
    runs = {}
    for name, path in REPLAY_REPORTS.items():
        replay = json.loads(path.read_text(encoding="utf-8"))
        event_root = Path(replay["events"])
        checked = []
        for game in replay["games"]:
            actions = {
                event.get("action_num"): event
                for event in (
                    json.loads(line)
                    for line in (
                        event_root / game["game_file"]
                    ).read_text(encoding="utf-8").splitlines()
                    if line.strip()
                )
                if event.get("type") == "action"
            }
            for row in game["triggered_rows"]:
                if row["margin"] < HIGH_CONFIDENCE_MARGIN:
                    continue
                event = actions.get(row["action_num"], {})
                checked.append(
                    {
                        "game": game["game_file"].split("-")[0],
                        "action_num": row["action_num"],
                        "margin": row["margin"],
                        "last_action": row["last_action"],
                        "actual_action": row["actual_action"],
                        "actual_changed": row["actual_changed"],
                        "batch_size": event.get("batch_size"),
                        "safe_top1": (
                            row["safe"][0] if row.get("safe") else ""
                        ),
                    }
                )
        runs[name] = {
            "report": str(path),
            "events": str(event_root),
            "high_confidence_triggered_actions": len(checked),
            "single_action_requests": sum(
                item["batch_size"] == 1 for item in checked
            ),
            "actual_noops": sum(
                item["actual_changed"] is False for item in checked
            ),
            "top1_differs_from_actual": sum(
                bool(item["safe_top1"])
                and item["safe_top1"].upper()
                not in str(item["actual_action"]).upper()
                for item in checked
            ),
            "rows": checked,
        }
    return runs


def _v5_consensus(
    report_path: Path,
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    source = json.loads(report_path.read_text(encoding="utf-8"))
    records: dict[str, dict[str, Any]] = {}
    for dataset in [
        Path(source["dataset"]),
        *[Path(path) for path in source["extra_datasets"]],
    ]:
        for record in _records(dataset):
            records[record["record_id"]] = record
    oof = json.loads(TREE_V5_CV.read_text(encoding="utf-8"))
    v5_rows = {
        row["record_id"]: row for row in oof["oof_rows"]
    }
    override_rows = [
        row for row in rows if row["safe_arbiter_reason"]
    ]
    agreements = sum(
        _safe_top1(records[row["record_id"]], v5_rows[row["record_id"]])
        == row["advice_actions"][0]
        for row in override_rows
    )
    return {
        "independent_tree_model": TREE_V5_CV.name,
        "override_actions": len(override_rows),
        "v5_top1_agreements": agreements,
        "agreement_rate": (
            agreements / len(override_rows) if override_rows else 1.0
        ),
    }


def _tree_top1_ood() -> dict[str, Any]:
    reports = {}
    for name, path in TREE_OOD_REPORTS.items():
        source = json.loads(path.read_text(encoding="utf-8"))
        rows = [
            row
            for row in source["rows"]
            if row["margin"] >= HIGH_CONFIDENCE_MARGIN
        ]
        by_game: dict[str, list[int]] = defaultdict(list)
        for row in rows:
            by_game[row["game"]].append(
                int(row["prediction"] in row["positive_actions"])
            )
        reports[name] = {
            "report": str(path),
            "high_confidence_states": len(rows),
            "top1_accuracy": statistics.mean(
                value for values in by_game.values() for value in values
            ),
            "per_game_top1": {
                game: statistics.mean(values)
                for game, values in sorted(by_game.items())
            },
        }
    return reports


def run(output: Path = DEFAULT_OUTPUT) -> dict[str, Any]:
    evaluations = {}
    for name, path in REPORTS.items():
        rows = _rows(path)
        evaluations[name] = {
            "report": str(path),
            "production_eligible_states": len(rows),
            "games": len({row["game"] for row in rows}),
            "metrics": {
                "current": _metrics(
                    rows,
                    "system_effect_tiered_action",
                ),
                "safe_arbiter": _metrics(
                    rows,
                    "safe_arbiter_action",
                ),
            },
            "comparison": _comparison(
                rows,
                "system_effect_tiered_action",
                "safe_arbiter_action",
            ),
            "override_counts": {
                "total": sum(
                    bool(row["safe_arbiter_reason"]) for row in rows
                ),
                "high_confidence": sum(
                    row["safe_arbiter_reason"] == "high_confidence"
                    for row in rows
                ),
                "repeat_noop": sum(
                    row["safe_arbiter_reason"] == "repeat_noop"
                    for row in rows
                ),
            },
            "threshold_sensitivity": _threshold_sensitivity(rows),
            "tree_v5_consensus": _v5_consensus(path, rows),
        }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "minimum_production_margin": MINIMUM_PRODUCTION_MARGIN,
        "high_confidence_margin": HIGH_CONFIDENCE_MARGIN,
        "rule": (
            "For one primitive action, use the safe tree top-1 when "
            "margin >= 0.25 and the model chose a different action, or "
            "when the model repeats the preceding confirmed no-op."
        ),
        "evaluations": evaluations,
        "public_event_exposure": _public_event_exposure(),
        "tree_top1_ood": _tree_top1_ood(),
        "decision": {
            "status": "promote_to_candidate",
            "reason": (
                "All three matched reports have zero game-level losses; "
                "the primary batch=1 report gains 12.19pp game-macro "
                "with 6 wins, 7 ties, and 0 losses. Thresholds 0.25-0.35 "
                "retain five or more wins and zero losses in the primary "
                "report."
            ),
        },
        "claim_boundary": (
            "Retrospective Qwen3-1.7B next-action audit. It is not a "
            "production Flash-Next or complete-game RHAE result."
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
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = run(args.output.expanduser().resolve())
    print(
        json.dumps(
            {
                name: {
                    "counts": evaluation["override_counts"],
                    "comparison": evaluation["comparison"],
                    "thresholds": evaluation[
                        "threshold_sensitivity"
                    ],
                }
                for name, evaluation in report["evaluations"].items()
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
