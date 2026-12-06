"""Run a deterministic random-agent smoke and save an official scorecard."""

from __future__ import annotations

import argparse
import json
import logging
import random
import warnings
from pathlib import Path

from arc_agi import Arcade, OperationMode
from arcengine import GameAction, GameState

from .experiments import records_from_scorecard, summarize
from .panels import PanelRegistry


def choose(frame, rng: random.Random) -> tuple[GameAction, dict]:
    action = GameAction.from_id(rng.choice(frame.available_actions))
    data = (
        {"x": rng.randrange(64), "y": rng.randrange(64)}
        if action == GameAction.ACTION6
        else {}
    )
    return action, data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("environments_dir", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--panel", default="parametric_25")
    parser.add_argument("--panel-file", type=Path)
    parser.add_argument("--max-actions", type=int, default=3)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)

    warnings.simplefilter("ignore")
    logging.disable(logging.INFO)
    registry = (
        PanelRegistry.load(args.panel_file)
        if args.panel_file
        else PanelRegistry.load()
    )
    panel = registry.get(args.panel)
    allowed = set(panel.games)
    arcade = Arcade(
        operation_mode=OperationMode.OFFLINE,
        environments_dir=str(args.environments_dir),
    )
    infos = {
        item.game_id.split("-", 1)[0]: item
        for item in arcade.get_environments()
        if item.game_id.split("-", 1)[0] in allowed
    }
    if not infos:
        raise RuntimeError(
            f"none of panel {args.panel!r} was found in {args.environments_dir}"
        )
    card = arcade.open_scorecard()
    rng = random.Random(args.seed)
    for game_id in sorted(infos):
        env = arcade.make(game_id, scorecard_id=card)
        frame = env.reset()
        for _ in range(max(0, args.max_actions)):
            if frame.state in (GameState.WIN, GameState.GAME_OVER):
                break
            action, data = choose(frame, rng)
            frame = env.step(action, data=data)
    scorecard = arcade.close_scorecard(card)
    if scorecard is None:
        raise RuntimeError("scorecard was not created")
    payload = json.loads(str(scorecard))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    selected = records_from_scorecard(args.output)
    report = summarize(selected, panel)
    print(
        json.dumps(
            {
                "games": report["games"],
                "levels": report["levels_mean"] * report["games"],
                "positive_games": report["positive_games"],
                "mean_score": report["mean_rhae"],
                "scorecard": str(args.output.resolve()),
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
