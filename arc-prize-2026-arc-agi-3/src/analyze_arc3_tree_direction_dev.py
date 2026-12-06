"""Compare the tree-direction treatment against its matched H84 control."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.arc3_local_eval import evaluate_run


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_TREE_DIRECTION_DEV_RESULT.json"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--control", type=Path, required=True)
    parser.add_argument("--treatment", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    control = evaluate_run(args.control.resolve())
    treatment = evaluate_run(args.treatment.resolve())
    control_games = {row["game_id"]: row for row in control["games"]}
    treatment_games = {row["game_id"]: row for row in treatment["games"]}
    common = sorted(set(control_games) & set(treatment_games))
    deltas = []
    for game in common:
        left = control_games[game]
        right = treatment_games[game]
        deltas.append(
            {
                "game": game,
                "control_rhae": left["rhae"],
                "treatment_rhae": right["rhae"],
                "rhae_delta": right["rhae"] - left["rhae"],
                "control_levels": left["levels_completed"],
                "treatment_levels": right["levels_completed"],
                "level_delta": right["levels_completed"]
                - left["levels_completed"],
                "control_state": left["state"],
                "treatment_state": right["state"],
                "control_actions": left["actions"],
                "treatment_actions": right["actions"],
            }
        )
    status_path = (
        args.treatment.resolve() / "tree_direction_advisor_status.json"
    )
    advisor_status = (
        json.loads(status_path.read_text(encoding="utf-8"))
        if status_path.is_file()
        else None
    )
    state_bad = {
        str(row.get("state", "")).upper()
        for row in [*control["games"], *treatment["games"]]
        if any(
            token in str(row.get("state", "")).upper()
            for token in ("ERROR", "CRASH", "CANCEL", "FAIL")
        )
    }
    nonzero_actions = all(
        row["actions"] > 0
        for row in [*control["games"], *treatment["games"]]
    )
    checks = {
        "all_ten_games_common": len(common) == 10,
        "all_games_have_actions": nonzero_actions,
        "all_game_states_clean": not state_bad,
        "advisor_status_exists": advisor_status is not None,
        "advisor_loaded": bool((advisor_status or {}).get("loaded")),
        "advisor_triggered": int((advisor_status or {}).get("triggers") or 0)
        > 0,
        "advisor_inferred": int((advisor_status or {}).get("inferences") or 0)
        > 0,
        "advisor_injected": int((advisor_status or {}).get("injected") or 0)
        > 0,
        "advisor_errors_zero": int((advisor_status or {}).get("errors") or 0)
        == 0,
        "no_game_loses_two_levels": all(
            row["level_delta"] >= -1 for row in deltas
        ),
        "no_complete_win_lost": all(
            not (
                control_games[row["game"]]["levels_completed"]
                >= control_games[row["game"]]["number_of_levels"]
                and row["level_delta"] < 0
            )
            for row in deltas
        ),
    }
    rhae_wins = sum(row["rhae_delta"] > 0 for row in deltas)
    rhae_losses = sum(row["rhae_delta"] < 0 for row in deltas)
    report = {
        "schema_version": 1,
        "control": control,
        "treatment": treatment,
        "deltas": deltas,
        "summary": {
            "mean_rhae_delta": (
                sum(row["rhae_delta"] for row in deltas) / len(deltas)
                if deltas
                else None
            ),
            "rhae_wins": rhae_wins,
            "rhae_ties": len(deltas) - rhae_wins - rhae_losses,
            "rhae_losses": rhae_losses,
            "level_delta": sum(row["level_delta"] for row in deltas),
        },
        "advisor_status": advisor_status,
        "checks": checks,
        "ok": all(checks.values()),
        "claim_boundary": (
            "One matched remote dev pass verifies integration and obvious "
            "regression only; it does not establish stable hidden-score gain."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
