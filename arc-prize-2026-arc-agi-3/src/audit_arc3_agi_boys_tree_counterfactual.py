"""Execute tree advice from restored AGI Boys public trigger states."""

from __future__ import annotations

import argparse
import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from src.audit_arc3_optimal_route_rankings import (
    _instantiate,
    _perform_action_with_timeout,
    _result_grid,
)
from src.build_arc3_public_noop_direction_dataset import _action_input


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "external" / "maoxin123_arc3_25_optimal"
DEFAULT_REPORTS = (
    ROOT / "research" / "ARC3_TREE_DIRECTION_AGI_BOYS_REPLAY_20261030.json",
    ROOT / "research" / "ARC3_TREE_DIRECTION_AGI_BOYS_NOOPGUARD_REPLAY_20261030.json",
)
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_AGI_BOYS_TREE_COUNTERFACTUAL_AUDIT_20261030.json"
)


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _restore(
    route: dict[str, Any],
    dataset: Path,
    events: list[dict[str, Any]],
    action_num: int,
) -> tuple[Any, np.ndarray]:
    game = _instantiate(route, dataset)
    initial = np.asarray(events[0]["board"], dtype=np.int16)
    current = np.asarray(
        game.camera.render(game.current_level.get_sprites()),
        dtype=np.int16,
    )
    if not np.array_equal(current, initial):
        raise RuntimeError("initial board does not match route")
    actions = [event for event in events[1:] if event.get("type") == "action"]
    replay_count = max(0, int(action_num) - 1)
    for index in range(replay_count):
        event = actions[index]
        result = _perform_action_with_timeout(
            game,
            _action_input(event["action_display"]),
            5.0,
        )
        frame = _result_grid(result)
        expected = np.asarray(event["board"], dtype=np.int16)
        if frame is None or not np.array_equal(frame, expected):
            raise RuntimeError(
                f"replay mismatch at action {index + 1}"
            )
    expected_current = (
        initial
        if replay_count == 0
        else np.asarray(actions[replay_count - 1]["board"], dtype=np.int16)
    )
    current = np.asarray(
        game.camera.render(game.current_level.get_sprites()),
        dtype=np.int16,
    )
    if not np.array_equal(current, expected_current):
        raise RuntimeError("restored board does not match event prefix")
    return game, current


def _probe(
    game: Any,
    current: np.ndarray,
    action: str,
) -> dict[str, Any]:
    trial = copy.deepcopy(game)
    result = _perform_action_with_timeout(
        trial,
        _action_input(action),
        5.0,
    )
    frame = _result_grid(result)
    if frame is None:
        return {"action": action, "error": "probe returned no frame"}
    changed = not np.array_equal(frame, current)
    return {
        "action": action,
        "changed": changed,
        "state": str(getattr(result, "state", "")),
        "error": None,
    }


def audit(
    reports: list[Path],
    dataset: Path,
    output: Path,
) -> dict[str, Any]:
    routes = json.loads(
        (dataset / "all_25_optimal_routes.json").read_text(encoding="utf-8")
    )
    rows = []
    errors = []
    for report_path in reports:
        report = json.loads(report_path.read_text(encoding="utf-8"))
        events_root = Path(report["events"])
        for game_report in report["games"]:
            game_file = game_report["game_file"]
            game_name = str(game_report["game_file"]).split("-", 1)[0]
            route = routes.get(game_name)
            if route is None:
                errors.append(
                    {"report": str(report_path), "game": game_name, "error": "missing route"}
                )
                continue
            events = _load_jsonl(events_root / game_file)
            for trigger in game_report.get("triggered_rows") or []:
                action_num = int(trigger["action_num"])
                try:
                    game, current = _restore(
                        route,
                        dataset,
                        events,
                        action_num,
                    )
                    top1 = str(trigger["ranked"][0])
                    top2 = [str(item) for item in trigger["ranked"][:2]]
                    actual = str(trigger.get("actual_action") or "")
                    last_action = str(trigger.get("last_action") or "")
                    last_action_mouse = last_action.startswith("MOUSE")
                    action_events = [
                        event
                        for event in events[1:]
                        if event.get("type") == "action"
                    ]
                    actual_frame = np.asarray(
                        action_events[action_num - 1]["board"],
                        dtype=np.int16,
                    )
                    actual_changed = not np.array_equal(actual_frame, current)
                    probes = [_probe(game, current, action) for action in top2]
                    rows.append(
                        {
                            "report": str(report_path.resolve()),
                            "game": game_name,
                            "game_file": game_file,
                            "action_num": action_num,
                            "level": int(trigger.get("level") or 1),
                            "margin": float(trigger.get("margin") or 0.0),
                            "accepted_004": bool(
                                trigger.get("accepted", {}).get("0.04")
                            ),
                            "actual_action": actual,
                            "last_action": last_action,
                            "last_action_mouse": last_action_mouse,
                            "modality_would_skip": last_action_mouse,
                            "actual_changed": actual_changed,
                            "top1": top1,
                            "top2": top2,
                            "probes": probes,
                            "top1_changed": bool(probes[0].get("changed")),
                            "top2_any_changed": any(
                                bool(probe.get("changed")) for probe in probes
                            ),
                        }
                    )
                except Exception as exc:
                    errors.append(
                        {
                            "report": str(report_path),
                            "game": game_name,
                            "action_num": action_num,
                            "error": f"{type(exc).__name__}: {exc}",
                        }
                    )
    valid = [row for row in rows if not any(
        probe.get("error") for probe in row["probes"]
    )]
    non_mouse = [
        row for row in valid if not row["last_action_mouse"]
    ]
    mouse = [row for row in valid if row["last_action_mouse"]]
    gated_top1_changed = 0
    for row in non_mouse:
        action = (
            row["top2"][1]
            if row["top1"] == "SPACE" and row["top2"][1] != "SPACE"
            else row["top1"]
        )
        gated_top1_changed += any(
            probe["action"] == action and probe.get("changed")
            for probe in row["probes"]
        )
    payload = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset.resolve()),
        "reports": [str(path.resolve()) for path in reports],
        "rows": rows,
        "errors": errors,
        "summary": {
            "trigger_states": len(rows),
            "valid_states": len(valid),
            "replay_errors": len(errors),
            "accepted_004": sum(row["accepted_004"] for row in rows),
            "actual_changed": sum(row["actual_changed"] for row in rows),
            "top1_changed": sum(row["top1_changed"] for row in valid),
            "top2_any_changed": sum(
                row["top2_any_changed"] for row in valid
            ),
            "top1_changed_rate": (
                sum(row["top1_changed"] for row in valid) / len(valid)
                if valid
                else None
            ),
            "top2_any_changed_rate": (
                sum(row["top2_any_changed"] for row in valid) / len(valid)
                if valid
                else None
            ),
            "non_mouse_states": len(non_mouse),
            "non_mouse_top1_changed": sum(
                row["top1_changed"] for row in non_mouse
            ),
            "non_mouse_top2_any_changed": sum(
                row["top2_any_changed"] for row in non_mouse
            ),
            "mouse_last_states": len(mouse),
            "mouse_last_top1_changed": sum(
                row["top1_changed"] for row in mouse
            ),
            "mouse_last_top2_any_changed": sum(
                row["top2_any_changed"] for row in mouse
            ),
            "mouse_gate_would_skip": len(mouse),
            "gated_reordered_states": len(non_mouse),
            "gated_reordered_top1_changed": gated_top1_changed,
            "gated_reordered_top2_any_changed": sum(
                row["top2_any_changed"] for row in non_mouse
            ),
        },
        "claim_boundary": (
            "Actual public environment execution from restored event states. "
            "Immediate board change is not a complete-game score."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--report",
        type=Path,
        action="append",
        default=list(DEFAULT_REPORTS),
    )
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    payload = audit(args.report, args.dataset, args.output)
    print(json.dumps(payload["summary"], indent=2, sort_keys=True))
    if payload["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
