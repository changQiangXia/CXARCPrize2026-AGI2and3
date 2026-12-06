"""Run a local Qwen LoRA or deterministic baseline on exact public ARC3 games.

This is a complete-game, on-policy screen over keyboard-only public games. It
uses no game source inspection from the policy and does not train the serving
model.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.benchmark_arc3_qwen_planner import (
    DEFAULT_MODEL,
    PRIMITIVE_ORDER,
    build_prompt,
    deterministic_baselines,
    parse_action,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ENVIRONMENTS = ROOT / "input" / "environment_files"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_QWEN_POLICY_SIM_V1.json"
ACTION_ID = {name: index for index, name in enumerate(PRIMITIVE_ORDER, start=1)}
HEX = "0123456789abcdef"


def board_ascii(frame) -> str:
    import numpy as np

    layers = np.asarray(frame.frame)
    if layers.ndim == 3:
        layers = layers[-1]
    if layers.ndim != 2:
        raise ValueError(f"unsupported frame shape: {layers.shape}")
    return "\n".join(
        "".join(HEX[int(value)] for value in row) for row in layers
    )


def event_row(frame, *, previous_board: str | None, action: str) -> dict:
    current_board = board_ascii(frame)
    return {
        "board_ascii": current_board,
        "board_changed": previous_board != current_board,
        "level": int(frame.levels_completed) + 1,
        "state": str(frame.state),
        "action_display": action,
        "game_over": str(frame.state).endswith("GAME_OVER"),
        "done": str(frame.state).endswith("WIN"),
        "run_complete": str(frame.state).endswith("WIN"),
    }


def score_run(
    *,
    completion_steps: list[int],
    baseline_actions: list[int],
    total_levels: int,
) -> float:
    weights = list(range(1, total_levels + 1))
    total_weight = sum(weights)
    previous = 0
    weighted = 0.0
    completed_weight = 0
    for index, step in enumerate(completion_steps[:total_levels]):
        action_count = max(1, step - previous)
        previous = step
        human = max(1, int(baseline_actions[index]))
        level_score = min(115.0, (human / action_count) ** 2 * 100.0)
        weighted += level_score * weights[index]
        completed_weight += weights[index]
    if not completed_weight:
        return 0.0
    score = weighted / total_weight
    cap = completed_weight / total_weight * 100.0
    return min(score, cap)


def available_actions(frame) -> list[str]:
    reverse = {
        1: "UP",
        2: "DOWN",
        3: "LEFT",
        4: "RIGHT",
        5: "SPACE",
    }
    return [
        reverse[int(value)]
        for value in frame.available_actions
        if int(value) in reverse
    ]


def choose_qwen_action(tokenizer, model, torch, history: list[dict]) -> tuple[str, str]:
    prompt = build_prompt(history, len(history) - 1)
    rendered = tokenizer.apply_chat_template(
        [
            {
                "role": "system",
                "content": (
                    "You are a concise ARC-AGI-3 action planner. "
                    "Return only the requested JSON object."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )
    inputs = tokenizer(
        [rendered + '{"action":"'],
        return_tensors="pt",
        padding=True,
        truncation=True,
        max_length=8192,
    ).to("cuda")
    with torch.inference_mode():
        generation = model.generate(
            **inputs,
            max_new_tokens=16,
            do_sample=False,
            pad_token_id=tokenizer.pad_token_id,
            eos_token_id=tokenizer.eos_token_id,
            use_cache=True,
        )
    width = inputs["input_ids"].shape[1]
    text = tokenizer.decode(generation[0, width:], skip_special_tokens=True)
    return parse_action(text), text


def run_game(
    game_dir: Path,
    *,
    strategy: str,
    max_actions: int,
    seed: int,
    tokenizer,
    model,
    torch,
) -> dict:
    from arc_agi import Arcade, OperationMode
    from arcengine import GameAction, GameState

    metadata = json.loads((game_dir / "metadata.json").read_text(encoding="utf-8"))
    game_id = metadata["game_id"]
    arcade = Arcade(
        operation_mode=OperationMode.OFFLINE,
        environments_dir=str(DEFAULT_ENVIRONMENTS),
    )
    env = arcade.make(game_id, seed=seed)
    frame = env.reset()
    initial_board = board_ascii(frame)
    history = [event_row(frame, previous_board=None, action="")]
    completion_steps: list[int] = []
    invalid_choices = 0
    outputs: list[str] = []
    previous_level = int(frame.levels_completed)
    for step in range(1, max_actions + 1):
        if strategy == "qwen":
            selected, raw = choose_qwen_action(tokenizer, model, torch, history)
            outputs.append(raw)
        else:
            repeat, frequent, novelty = deterministic_baselines(
                history, len(history) - 1
            )
            selected = {
                "repeat_last": repeat,
                "frequent_action": frequent,
                "novelty_probe": novelty,
            }[strategy]
        allowed = available_actions(frame)
        if selected not in allowed:
            invalid_choices += 1
            selected = allowed[0] if allowed else "UP"
        previous_board = board_ascii(frame)
        frame = env.step(GameAction.from_id(ACTION_ID[selected]), data={})
        history.append(
            event_row(frame, previous_board=previous_board, action=selected)
        )
        current_level = int(frame.levels_completed)
        if current_level > previous_level:
            completion_steps.extend([step] * (current_level - previous_level))
            previous_level = current_level
        if frame.state in {GameState.WIN, GameState.GAME_OVER}:
            break
    final_board = board_ascii(frame)
    return {
        "game": game_id[:4],
        "game_id": game_id,
        "strategy": strategy,
        "seed": seed,
        "actions": step,
        "completed_levels": int(frame.levels_completed),
        "total_levels": int(frame.win_levels),
        "state": str(frame.state),
        "score": score_run(
            completion_steps=completion_steps,
            baseline_actions=metadata["baseline_actions"],
            total_levels=int(frame.win_levels),
        ),
        "completion_steps": completion_steps,
        "invalid_choices": invalid_choices,
        "initial_board_sha": __import__("hashlib").sha256(
            initial_board.encode()
        ).hexdigest(),
        "final_board_sha": __import__("hashlib").sha256(
            final_board.encode()
        ).hexdigest(),
        "last_model_outputs": outputs[-8:],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", nargs="+", default=["g50t", "ls20", "tr87", "wa30"])
    parser.add_argument("--strategies", nargs="+", default=["repeat_last", "qwen"])
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--adapter-dir", type=Path)
    parser.add_argument("--max-actions", type=int, default=300)
    parser.add_argument("--seed", type=int, default=20261030)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(args.model_dir, local_files_only=True)
    tokenizer.padding_side = "left"
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = None
    if "qwen" in args.strategies:
        model = AutoModelForCausalLM.from_pretrained(
            args.model_dir,
            local_files_only=True,
            torch_dtype=torch.bfloat16,
            low_cpu_mem_usage=True,
        )
        if args.adapter_dir is not None:
            model = PeftModel.from_pretrained(
                model, args.adapter_dir, is_trainable=False
            )
        model.generation_config.do_sample = False
        model.generation_config.temperature = None
        model.generation_config.top_p = None
        model.generation_config.top_k = None
        model.to("cuda")
        model.eval()

    game_dirs = {
        path.parent.parent.name: path.parent
        for path in DEFAULT_ENVIRONMENTS.glob("*/*/metadata.json")
    }
    rows = []
    for game in args.games:
        if game not in game_dirs:
            raise ValueError(f"Unknown game {game}")
        for strategy in args.strategies:
            row = run_game(
                game_dirs[game],
                strategy=strategy,
                max_actions=args.max_actions,
                seed=args.seed,
                tokenizer=tokenizer,
                model=model,
                torch=torch,
            )
            rows.append(row)
            print(
                f"{game} {strategy}: levels={row['completed_levels']}"
                f"/{row['total_levels']} score={row['score']:.2f}"
                f" actions={row['actions']} state={row['state']}",
                flush=True,
            )

    report = {
        "schema_version": 1,
        "created_by": "simulate_arc3_qwen_policy",
        "claim_boundary": (
            "On-policy exact public-game screen with primitive actions only. "
            "It is not a production-model or hidden-test score estimate."
        ),
        "model": str(args.model_dir),
        "adapter": str(args.adapter_dir) if args.adapter_dir else None,
        "max_actions": args.max_actions,
        "seed": args.seed,
        "rows": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
