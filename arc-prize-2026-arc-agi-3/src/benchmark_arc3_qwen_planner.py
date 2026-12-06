"""Game-held-out next-action study for a local ARC-AGI-3 planner.

The public Tufa traces contain exact boards and subsequent primitive actions.
This module compares a small local Qwen checkpoint with deterministic action
baselines on a fixed, observable-state sample. It is a capability screen, not
a hidden-score estimate and it does not train the model.
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EVENTS = (
    ROOT / "external" / "tufa_duck_example_run" / "events"
)
DEFAULT_MODEL = ROOT / "external" / "models" / "qwen3_1_7b"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_QWEN_PLANNER_ZERO_SHOT.json"

PRIMITIVE_ORDER = ("UP", "DOWN", "LEFT", "RIGHT", "SPACE")
MOUSE_RE = re.compile(
    r"^MOUSE\\s*\\(\\s*(?:ROW\\s*=\\s*)?(-?\\d+)\\s*,\\s*"
    r"(?:COL\\s*=\\s*)?(-?\\d+)\\s*\\)$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Case:
    game: str
    event_index: int
    level: int
    target_action: str
    prompt: str
    repeat_last: str
    frequent_action: str
    novelty_probe: str


def normalize_action(value: Any) -> str:
    """Return a stable display action, preserving MOUSE coordinates."""
    if isinstance(value, dict):
        name = str(value.get("action") or value.get("name") or "").strip().upper()
        row = value.get("row", value.get("y"))
        col = value.get("col", value.get("x"))
        if name == "MOUSE" and row is not None and col is not None:
            return f"MOUSE({int(row)},{int(col)})"
        return name
    text = " ".join(str(value or "").split()).upper()
    match = MOUSE_RE.match(text)
    if match:
        return f"MOUSE({int(match.group(1))},{int(match.group(2))})"
    return text


def action_name(event: dict[str, Any]) -> str:
    return normalize_action(
        event.get("action_display")
        or event.get("action")
        or event.get("action_name")
        or ""
    )


def _board(event: dict[str, Any]) -> tuple[str, ...]:
    text = event.get("board_ascii")
    if not isinstance(text, str) or not text:
        return ()
    return tuple(text.splitlines())


def effect_class(before: dict[str, Any], after: dict[str, Any]) -> str:
    if after.get("run_complete"):
        return "run_complete"
    if after.get("done"):
        return "done"
    if int(after.get("level", 0) or 0) > int(before.get("level", 0) or 0):
        return "level_completed"
    if after.get("game_over"):
        return "game_over"
    if before.get("board") and before.get("board") == after.get("board"):
        return "noop"
    return "gameplay_change" if after.get("board_changed", True) else "noop"


def _recent_effects(events: list[dict[str, Any]], index: int) -> list[str]:
    output: list[str] = []
    start = max(1, index - 7)
    for pos in range(start, index + 1):
        action = action_name(events[pos])
        if not action:
            continue
        output.append(f"{action}={effect_class(events[pos - 1], events[pos])}")
    return output


def _level_start(events: list[dict[str, Any]], index: int) -> int:
    level = int(events[index].get("level", 1) or 1)
    position = index
    while position > 0 and int(events[position - 1].get("level", 1) or 1) == level:
        position -= 1
    return position


def _historically_noop_actions(
    events: list[dict[str, Any]], index: int
) -> set[str]:
    start = _level_start(events, index)
    result: set[str] = set()
    for pos in range(max(1, start + 1), index + 1):
        if effect_class(events[pos - 1], events[pos]) == "noop":
            result.add(action_name(events[pos]))
    return result


def deterministic_baselines(
    events: list[dict[str, Any]], index: int
) -> tuple[str, str, str]:
    last = action_name(events[index])
    start = _level_start(events, index)
    counts = collections.Counter(
        action_name(events[pos])
        for pos in range(max(1, start + 1), index + 1)
        if action_name(events[pos]) in PRIMITIVE_ORDER
    )
    frequent = counts.most_common(1)[0][0] if counts else "UP"
    noops = _historically_noop_actions(events, index)
    previous_effect = (
        effect_class(events[index - 1], events[index]) if index >= 1 else ""
    )
    if previous_effect == "noop":
        novelty = next(
            (action for action in PRIMITIVE_ORDER if action != last and action not in noops),
            next((action for action in PRIMITIVE_ORDER if action != last), "UP"),
        )
    else:
        novelty = last if last in PRIMITIVE_ORDER else "UP"
    return last, frequent, novelty


def build_prompt(events: list[dict[str, Any]], index: int) -> str:
    current = events[index]
    board = current.get("board_ascii", "")
    if not isinstance(board, str):
        board = ""
    recent = _recent_effects(events, index)
    last = action_name(current) or "NONE"
    return (
        "You are the strategic advisor for an ARC-AGI-3 interactive game agent. "
        "Choose the single next primitive action most likely to make progress. "
        "Infer the mechanic from the current board and recent measured effects. "
        "Do not explain. Do not repeat a measured no-op when an untried reversible "
        "probe is available.\n\n"
        f"Level: {int(current.get('level', 1) or 1)}\n"
        f"Last action: {last}\n"
        f"Recent action=effect evidence: {', '.join(recent) or 'none'}\n"
        "Allowed actions: UP, DOWN, LEFT, RIGHT, SPACE\n\n"
        "Current 64x64 color grid:\n"
        f"{board}\n\n"
        'Return only JSON: {"action":"UP|DOWN|LEFT|RIGHT|SPACE"}'
    )


def load_cases(
    events_dir: Path,
    *,
    per_game: int,
    seed: int,
    games: set[str] | None = None,
) -> list[Case]:
    rng = random.Random(seed)
    cases: list[Case] = []
    for path in sorted(events_dir.glob("*.jsonl")):
        game = path.name.split("-", 1)[0]
        if games is not None and game not in games:
            continue
        events = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        candidates = []
        for index in range(3, len(events) - 1):
            current, nxt = events[index], events[index + 1]
            if not _board(current):
                continue
            if int(current.get("level", 1) or 1) != int(nxt.get("level", 1) or 1):
                continue
            target = action_name(nxt)
            if target not in PRIMITIVE_ORDER:
                continue
            candidates.append((index, target))
        rng.shuffle(candidates)
        for index, target in sorted(candidates[:per_game]):
            repeat_last, frequent, novelty = deterministic_baselines(events, index)
            cases.append(
                Case(
                    game=game,
                    event_index=index,
                    level=int(events[index].get("level", 1) or 1),
                    target_action=target,
                    prompt=build_prompt(events, index),
                    repeat_last=repeat_last,
                    frequent_action=frequent,
                    novelty_probe=novelty,
                )
            )
    return cases


def parse_action(text: str) -> str:
    match = re.search(r"\\{.*?\\}", text, re.DOTALL)
    if match:
        try:
            payload = json.loads(match.group(0))
            action = normalize_action(payload.get("action"))
            if action in PRIMITIVE_ORDER:
                return action
        except (TypeError, ValueError, json.JSONDecodeError):
            pass
    upper = text.upper()
    positions = [(upper.find(action), action) for action in PRIMITIVE_ORDER]
    valid = [(position, action) for position, action in positions if position >= 0]
    return min(valid)[1] if valid else ""


def _load_model(
    model_dir: Path,
    adapter_dir: Path | None = None,
    *,
    load_in_4bit: bool = False,
):
    import torch
    from peft import PeftModel
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        BitsAndBytesConfig,
    )

    tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
    tokenizer.padding_side = "left"
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    if load_in_4bit:
        quantization = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16,
            bnb_4bit_use_double_quant=True,
        )
        model = AutoModelForCausalLM.from_pretrained(
            model_dir,
            local_files_only=True,
            quantization_config=quantization,
            device_map={"": 0},
            low_cpu_mem_usage=True,
        )
    else:
        model = AutoModelForCausalLM.from_pretrained(
            model_dir,
            local_files_only=True,
            torch_dtype=torch.bfloat16,
            low_cpu_mem_usage=True,
        )
    if adapter_dir is not None:
        model = PeftModel.from_pretrained(model, adapter_dir, is_trainable=False)
    model.generation_config.do_sample = False
    model.generation_config.temperature = None
    model.generation_config.top_p = None
    model.generation_config.top_k = None
    if not load_in_4bit:
        model.to("cuda")
    model.eval()
    return torch, tokenizer, model


def model_predictions(
    cases: Iterable[Case],
    *,
    model_dir: Path,
    adapter_dir: Path | None,
    load_in_4bit: bool,
    batch_size: int,
    max_new_tokens: int,
) -> list[str]:
    torch, tokenizer, model = _load_model(
        model_dir,
        adapter_dir,
        load_in_4bit=load_in_4bit,
    )
    cases = list(cases)
    output: list[str] = []
    for offset in range(0, len(cases), batch_size):
        batch = cases[offset : offset + batch_size]
        prompts = [
            tokenizer.apply_chat_template(
                [
                    {
                        "role": "system",
                        "content": (
                            "You are a concise ARC-AGI-3 action planner. "
                            "Return only the requested JSON object."
                        ),
                    },
                    {"role": "user", "content": case.prompt},
                ],
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=False,
            )
            for case in batch
        ]
        constrained_prompts = [prompt + '{"action":"' for prompt in prompts]
        inputs = tokenizer(
            constrained_prompts,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=8192,
        ).to("cuda")
        with torch.inference_mode():
            generation = model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                pad_token_id=tokenizer.pad_token_id,
                eos_token_id=tokenizer.eos_token_id,
                use_cache=True,
            )
        prompt_width = inputs["input_ids"].shape[1]
        decoded = tokenizer.batch_decode(
            generation[:, prompt_width:], skip_special_tokens=True
        )
        output.extend(parse_action(text) for text in decoded)
        print(
            f"model progress {min(offset + batch_size, len(cases))}/{len(cases)}",
            flush=True,
        )
    return output


def _accuracy(cases: list[Case], predictions: list[str]) -> float:
    if not cases:
        return 0.0
    return sum(case.target_action == pred for case, pred in zip(cases, predictions)) / len(cases)


def _bootstrap_ci(
    cases: list[Case], predictions: list[str], *, seed: int, draws: int = 2000
) -> tuple[float, float]:
    rng = random.Random(seed)
    values = [
        int(case.target_action == pred) for case, pred in zip(cases, predictions)
    ]
    means = []
    for _ in range(draws):
        means.append(sum(rng.choice(values) for _ in values) / len(values))
    means.sort()
    return means[int(0.025 * draws)], means[int(0.975 * draws) - 1]


def evaluate(
    cases: list[Case],
    predictions: list[str],
    *,
    seed: int,
) -> dict[str, Any]:
    baselines = {
        "repeat_last": [case.repeat_last for case in cases],
        "frequent_action": [case.frequent_action for case in cases],
        "novelty_probe": [case.novelty_probe for case in cases],
        "qwen_zero_shot": predictions,
    }
    metrics = {}
    for name, values in baselines.items():
        low, high = _bootstrap_ci(cases, values, seed=seed)
        metrics[name] = {
            "accuracy": _accuracy(cases, values),
            "bootstrap_95": [low, high],
        }
    per_game: dict[str, dict[str, float]] = {}
    for game in sorted({case.game for case in cases}):
        selected = [
            (case, prediction)
            for case, prediction in zip(cases, predictions)
            if case.game == game
        ]
        game_cases = [case for case, _ in selected]
        game_predictions = [prediction for _, prediction in selected]
        per_game[game] = {
            "n": len(selected),
            "qwen_accuracy": _accuracy(game_cases, game_predictions),
            "repeat_accuracy": _accuracy(
                game_cases, [case.repeat_last for case in game_cases]
            ),
        }
    return {
        "cases": len(cases),
        "games": len(per_game),
        "metrics": metrics,
        "per_game": per_game,
        "predictions": [
            {
                "game": case.game,
                "event_index": case.event_index,
                "level": case.level,
                "target": case.target_action,
                "prediction": prediction,
                "repeat_last": case.repeat_last,
                "frequent_action": case.frequent_action,
                "novelty_probe": case.novelty_probe,
            }
            for case, prediction in zip(cases, predictions)
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events-dir", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--adapter-dir", type=Path)
    parser.add_argument("--load-in-4bit", action="store_true")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--per-game", type=int, default=3)
    parser.add_argument("--seed", type=int, default=20261030)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--max-new-tokens", type=int, default=16)
    parser.add_argument("--game", action="append", default=[])
    args = parser.parse_args()

    cases = load_cases(
        args.events_dir,
        per_game=args.per_game,
        seed=args.seed,
        games=set(args.game) or None,
    )
    if not cases:
        raise RuntimeError("No eligible cases were found")
    predictions = model_predictions(
        cases,
        model_dir=args.model_dir,
        adapter_dir=args.adapter_dir,
        load_in_4bit=args.load_in_4bit,
        batch_size=args.batch_size,
        max_new_tokens=args.max_new_tokens,
    )
    report = {
        "schema_version": 1,
        "created_by": "benchmark_arc3_qwen_planner",
        "model": str(args.model_dir),
        "adapter": str(args.adapter_dir) if args.adapter_dir else None,
        "load_in_4bit": args.load_in_4bit,
        "events_dir": str(args.events_dir),
        "seed": args.seed,
        "per_game": args.per_game,
        "claim_boundary": (
            "Public-trace zero-shot next-action screen only. This is not a "
            "complete-game RHAE result, does not train a model, and does not "
            "establish hidden-test transfer."
        ),
        **evaluate(cases, predictions, seed=args.seed),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "output": str(args.output),
                "cases": report["cases"],
                "metrics": report["metrics"],
            },
            indent=2,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
