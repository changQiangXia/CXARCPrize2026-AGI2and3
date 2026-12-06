"""Evaluate the tree effect advisor on unseen parametric-25 games."""

from __future__ import annotations

import argparse
import copy
import json
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from src.arc3_counterfactual_effect_trees import CounterfactualEffectTreeModel
from src.arc3_tree_direction_advisor import (
    ACTION_TO_ID,
    PRIMITIVE_ORDER,
    _features,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = (
    ROOT / "models" / "arc3_counterfactual_direction_effect_trees_v4.json"
)
DEFAULT_JSON = ROOT / "research" / "ARC3_PARAMETRIC_TREE_OOD_20261031.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_PARAMETRIC_TREE_OOD_20261031.md"
DEFAULT_OFFSETS = (2, 4, 8)


def _interior_change(before: np.ndarray, after: np.ndarray) -> bool:
    left = np.asarray(before, dtype=np.int16)
    right = np.asarray(after, dtype=np.int16)
    if left.shape != right.shape:
        return True
    height, width = left.shape
    if height > 8 and width > 8:
        left = left[4:-4, 4:-4]
        right = right[4:-4, 4:-4]
    return not np.array_equal(left, right)


def _load_arcgames():
    try:
        from arcgames.bench import make, solution
    except ImportError as exc:
        raise RuntimeError(
            "parametric audit requires the parametric-25 Python 3.12 venv"
        ) from exc
    return make, solution


def _available_controls(adapter: Any) -> list[str]:
    reverse = {
        1: "UP",
        2: "DOWN",
        3: "LEFT",
        4: "RIGHT",
        5: "SPACE",
    }
    return [
        reverse[int(value)]
        for value in getattr(adapter, "available_actions", [])
        if int(value) in reverse
    ]


def _candidate_effect(
    adapter: Any,
    action: str,
) -> dict[str, Any]:
    trial = copy.deepcopy(adapter)
    before = np.asarray(trial.current_frame(), dtype=np.int16)
    level_before = int(trial.current_level_index())
    result = trial.step(ACTION_TO_ID[action], {})
    after = np.asarray(result.frame_after, dtype=np.int16)
    return {
        "interior_changed": _interior_change(before, after),
        "board_changed": not np.array_equal(before, after),
        "level_completed": int(result.level_index_after)
        > int(result.level_index_before),
        "terminal": str(result.state).endswith(("WIN", "GAME_OVER")),
        "level_before": level_before,
        "level_after": int(result.level_index_after),
    }


def _fork_route(
    adapter: Any,
    first_action: str,
    suffix: list[tuple[int, dict[str, Any]]],
    *,
    target_level: int,
) -> dict[str, Any]:
    trial = copy.deepcopy(adapter)
    final_level = int(trial.current_level_index())
    state = str(trial.state())
    steps = 0
    try:
        result = trial.step(ACTION_TO_ID[first_action], {})
        steps += 1
        final_level = int(result.level_index_after)
        state = str(result.state)
        for action_id, data in suffix:
            trial.step(int(action_id), dict(data or {}))
            steps += 1
            final_level = int(trial.current_level_index())
            state = str(trial.state())
            if state.endswith(("WIN", "GAME_OVER")):
                break
    except Exception as exc:
        return {
            "success": False,
            "error": repr(exc),
            "steps": steps,
            "final_level": final_level,
            "state": state,
        }
    return {
        "success": state.endswith("WIN") or final_level > target_level,
        "error": None,
        "steps": steps,
        "final_level": final_level,
        "state": state,
    }


def _rank_actions(
    model: CounterfactualEffectTreeModel,
    board: np.ndarray,
    actions: list[str],
    recent_ids: list[int],
) -> tuple[list[str], dict[str, float], float]:
    ordered = sorted(actions, key=PRIMITIVE_ORDER.index)
    probabilities = model.predict(
        np.asarray(
            [
                _features(board, ACTION_TO_ID[action], recent_ids)
                for action in ordered
            ],
            dtype=float,
        )
    )
    scores = {
        action: float(probability)
        for action, probability in zip(ordered, probabilities)
    }
    ranked = sorted(
        ordered,
        key=lambda action: (-scores[action], ordered.index(action)),
    )
    margin = (
        scores[ranked[0]] - scores[ranked[1]]
        if len(ranked) > 1
        else 0.0
    )
    return ranked, scores, margin


def audit_game(
    game_id: str,
    *,
    seed: int,
    model: CounterfactualEffectTreeModel,
    offsets: tuple[int, ...],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    make, solution = _load_arcgames()
    adapter = make(game_id, seed=seed)
    adapter.reset()
    recent_ids: list[int] = []
    rows = []
    audit = Counter()
    for level in range(int(adapter.win_levels)):
        plan = solution(game_id, seed, level)
        if plan is None:
            audit["missing_solution"] += 1
            break
        for index, (action_id, data) in enumerate(plan):
            action_name = next(
                (
                    name
                    for name, value in ACTION_TO_ID.items()
                    if value == int(action_id)
                ),
                "",
            )
            if action_name in PRIMITIVE_ORDER and index in offsets:
                controls = _available_controls(adapter)
                if len(controls) >= 2:
                    board = np.asarray(adapter.current_frame(), dtype=np.int16)
                    ranked, scores, margin = _rank_actions(
                        model,
                        board,
                        controls,
                        recent_ids[-12:],
                    )
                    effects = {
                        candidate: _candidate_effect(adapter, candidate)
                        for candidate in controls
                    }
                    top1 = ranked[0]
                    effective = {
                        candidate: bool(
                            effect["interior_changed"]
                            or effect["level_completed"]
                        )
                        for candidate, effect in effects.items()
                    }
                    fork = None
                    if (
                        margin >= 0.25
                        and action_name in controls
                        and top1 != action_name
                    ):
                        actual_fork = _fork_route(
                            adapter,
                            action_name,
                            list(plan[index + 1 :]),
                            target_level=level,
                        )
                        tree_fork = _fork_route(
                            adapter,
                            top1,
                            list(plan[index + 1 :]),
                            target_level=level,
                        )
                        fork = {
                            "actual": actual_fork,
                            "tree": tree_fork,
                            "preserved": bool(
                                actual_fork["success"]
                                and tree_fork["success"]
                            ),
                        }
                    rows.append(
                        {
                            "game": game_id,
                            "level": level + 1,
                            "offset": index,
                            "actual_route_action": action_name,
                            "ranked": ranked,
                            "scores": scores,
                            "margin": margin,
                            "top1": top1,
                            "top2": ranked[:2],
                            "top1_effective": effective[top1],
                            "top2_any_effective": any(
                                effective[candidate]
                                for candidate in ranked[:2]
                            ),
                            "actual_effective": effective.get(
                                action_name,
                                False,
                            ),
                            "controls": controls,
                            "route_fork": fork,
                        }
                    )
                    audit["checkpoints"] += 1
                    audit["trigger_candidates"] += int(margin >= 0.25)
                    audit["high_confidence_different_from_route"] += int(
                        margin >= 0.25
                        and action_name in controls
                        and top1 != action_name
                    )
            try:
                adapter.step(int(action_id), dict(data or {}))
            except Exception as exc:
                audit["replay_errors"] += 1
                audit["last_replay_error"] = repr(exc)
                return rows, dict(audit)
            if action_name in PRIMITIVE_ORDER:
                recent_ids.append(ACTION_TO_ID[action_name])
        if (
            not str(adapter.state()).endswith("WIN")
            and int(adapter.current_level_index()) != level + 1
        ):
            audit["level_replay_mismatch"] += 1
            break
    audit["levels"] = len(rows)
    return rows, dict(audit)


def _summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {
            "checkpoints": 0,
            "top1_effect": None,
            "top2_any_effect": None,
            "actual_effect": None,
            "mean_margin": None,
        }
    forks = [
        row["route_fork"]
        for row in rows
        if row.get("route_fork") is not None
    ]
    return {
        "checkpoints": len(rows),
        "top1_effect": statistics.mean(row["top1_effective"] for row in rows),
        "top2_any_effect": statistics.mean(
            row["top2_any_effective"] for row in rows
        ),
        "actual_effect": statistics.mean(row["actual_effective"] for row in rows),
        "mean_margin": statistics.mean(row["margin"] for row in rows),
        "high_confidence_different_from_route": sum(
            row["margin"] >= 0.25
            and row["actual_route_action"] in row["controls"]
            and row["top1"] != row["actual_route_action"]
            for row in rows
        ),
        "route_forks": len(forks),
        "route_fork_actual_success": (
            statistics.mean(fork["actual"]["success"] for fork in forks)
            if forks
            else None
        ),
        "route_fork_tree_success": (
            statistics.mean(fork["tree"]["success"] for fork in forks)
            if forks
            else None
        ),
        "route_fork_preserved": (
            statistics.mean(fork["preserved"] for fork in forks)
            if forks
            else None
        ),
    }


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    make, _ = _load_arcgames()
    from arcgames.bench import GAMES  # type: ignore

    model = CounterfactualEffectTreeModel.load(args.model)
    all_rows = []
    game_audits = {}
    for row in GAMES:
        game_id = str(row["id"])
        game_rows, audit = audit_game(
            game_id,
            seed=args.seed,
            model=model,
            offsets=tuple(args.offsets),
        )
        all_rows.extend(game_rows)
        game_audits[game_id] = audit
    by_game = defaultdict(list)
    for row in all_rows:
        by_game[row["game"]].append(row)
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "game_set": "parametric-25",
            "seed": args.seed,
            "license": "CC BY-NC 4.0 with evaluation-only restriction",
            "training_used": False,
            "model": str(args.model.resolve()),
            "offsets": list(args.offsets),
        },
        "summary": _summary(all_rows),
        "by_game": {
            game: _summary(rows) for game, rows in sorted(by_game.items())
        },
        "extraction": {
            "games": len(GAMES),
            "games_with_rows": len(by_game),
            "checkpoints": len(all_rows),
            "replay_errors": sum(
                int(audit.get("replay_errors", 0))
                for audit in game_audits.values()
            ),
            "level_replay_mismatches": sum(
                int(audit.get("level_replay_mismatch", 0))
                for audit in game_audits.values()
            ),
            "details": game_audits,
        },
        "claim_boundary": (
            "Parametric-25 is evaluation-only and has not been used for "
            "training. Immediate gameplay-change labels are not complete-game "
            "RHAE or hidden-score evidence."
        ),
    }
    return report


def render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# ARC3 Parametric Tree OOD Audit",
        "",
        f"Recorded: `{report['created_at']}`",
        "",
        "## Scope",
        "",
        "- parametric-25, seed `10000`, evaluation only",
        f"- offsets: `{report['source']['offsets']}`",
        f"- checkpoints: `{report['extraction']['checkpoints']}`",
        f"- games with rows: `{report['extraction']['games_with_rows']}`",
        "",
        "## Immediate-effect generalization",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Top-1 gameplay effect | {summary['top1_effect']:.4f} |",
        f"| Top-2 any gameplay effect | {summary['top2_any_effect']:.4f} |",
        f"| Route action gameplay effect | {summary['actual_effect']:.4f} |",
        f"| Mean margin | {summary['mean_margin']:.4f} |",
        f"| High-confidence route forks | {summary['route_forks']} |",
        f"| Actual route fork success | "
        f"{summary['route_fork_actual_success'] or 0.0:.4f} |",
        f"| Tree route fork success | "
        f"{summary['route_fork_tree_success'] or 0.0:.4f} |",
        f"| Route preserved | {summary['route_fork_preserved'] or 0.0:.4f} |",
        "",
        "## Per game",
        "",
        "| Game | Checkpoints | Top-1 | Top-2 any |",
        "|---|---:|---:|---:|",
    ]
    for game, row in report["by_game"].items():
        lines.append(
            f"| `{game}` | {row['checkpoints']} | "
            f"{row['top1_effect']:.4f} | "
            f"{row['top2_any_effect']:.4f} |"
        )
    lines.extend(
        [
            "",
            "## Claim boundary",
            "",
            report["claim_boundary"],
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=10000)
    parser.add_argument("--offsets", type=int, nargs="+", default=list(DEFAULT_OFFSETS))
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--output-markdown", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()
    report = build_report(args)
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
                "summary": report["summary"],
                "extraction": {
                    key: value
                    for key, value in report["extraction"].items()
                    if key != "details"
                },
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
