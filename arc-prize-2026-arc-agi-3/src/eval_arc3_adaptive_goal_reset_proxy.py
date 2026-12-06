"""Paired exact-game proxy for the adaptive goal-reset checkpoint.

The panel starts from incomplete public Qwen3.6 histories at the adaptive
60-action checkpoint. Both arms replay the same prefix on the bundled
environment, then use the local Qwen3-1.7B action advisor for a bounded
continuation. This is a mechanism screen, not a production-model estimate.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from src.arc3_hypothesis_probe import (
    render_action_pattern_evidence,
    summarize_action_pattern,
)
from src.audit_arc3_adaptive_probe_schedule import (
    _configs,
    level_sequences,
    simulate_schedule,
)
from src.benchmark_arc3_qwen_planner import build_prompt, parse_action


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BENCHMARK = (
    ROOT / "external" / "tufa_duck_example_run" / "benchmark.json"
)
DEFAULT_ENVIRONMENTS = ROOT / "input" / "environment_files"
DEFAULT_MODEL = (
    ROOT
    / "models"
    / "arc3_qwen3_1_7b_action_advisor_final_merged"
)
DEFAULT_TREE_MODEL = (
    ROOT
    / "models"
    / "arc3_counterfactual_direction_effect_trees_v5.json"
)
DEFAULT_JSON = (
    ROOT / "research" / "ARC3_ADAPTIVE_GOAL_RESET_PROXY_20261031.json"
)
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_ADAPTIVE_GOAL_RESET_PROXY_20261031.md"
)
CONTROL_ONLY_GAMES = {
    "g50t",
    "ls20",
    "re86",
    "tr87",
    "tu93",
    "wa30",
}
ACTION_NAMES = {
    1: "UP",
    2: "DOWN",
    3: "LEFT",
    4: "RIGHT",
    5: "SPACE",
}
ACTION_IDS = {value: key for key, value in ACTION_NAMES.items()}
HEX = "0123456789abcdef"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def board_ascii(frame: Any) -> str:
    layers = np.asarray(frame.frame)
    if layers.ndim == 3:
        layers = layers[-1]
    return "\n".join(
        "".join(HEX[int(value)] for value in row)
        for row in layers
    )


def _available_controls(frame: Any) -> list[str]:
    return [
        ACTION_NAMES[int(value)]
        for value in frame.available_actions
        if int(value) in ACTION_NAMES
    ]


def _history_actions(run: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        dict(item.get("action") or {})
        for item in run.get("history") or []
    ]


def _level_start(run: dict[str, Any], level: int) -> int:
    return sum(
        max(0, int(value))
        for value in (run.get("actions_per_level") or [])[: level - 1]
    )


def _event(
    frame: Any,
    *,
    action: str,
    previous_board: str | None,
) -> dict[str, Any]:
    current_board = board_ascii(frame)
    return {
        "board_ascii": current_board,
        "board_changed": (
            None if previous_board is None else previous_board != current_board
        ),
        "level": int(frame.levels_completed) + 1,
        "state": str(frame.state),
        "action_display": action,
        "game_over": str(frame.state).endswith("GAME_OVER"),
        "done": str(frame.state).endswith("WIN"),
        "run_complete": str(frame.state).endswith("WIN"),
    }


def _tree_entries(
    events: Sequence[dict[str, Any]],
) -> list[dict[str, Any]]:
    return [
        {
            "action": event.get("action_display") or "",
            "frame": {"ascii": event.get("board_ascii") or ""},
            "result": {
                "board_changed": event.get("board_changed"),
                "level_completed": (
                    int(event.get("level") or 1)
                    > int(previous.get("level") or 1)
                ),
            },
        }
        for previous, event in zip(
            [{}] + list(events[:-1]),
            events,
        )
    ]


def select_checkpoints(
    payload: dict[str, Any],
    *,
    max_per_game: int = 6,
) -> list[dict[str, Any]]:
    levels = level_sequences(payload)
    schedule = simulate_schedule(
        levels,
        _configs()["adaptive_60_else_120"],
    )
    selected = [
        row
        for row in schedule["trigger_rows"]
        if not row["completed"]
        and row["game_id"][:4] in CONTROL_ONLY_GAMES
        and row["threshold_source"] == "adaptive_early"
        and row["action_num"] == 60
    ]
    selected.sort(
        key=lambda row: (
            row["game_id"],
            row["run_index"],
            row["level"],
        )
    )
    counts: Counter[str] = Counter()
    output = []
    for row in selected:
        game = row["game_id"][:4]
        if counts[game] >= max_per_game:
            continue
        counts[game] += 1
        output.append(row)
    return output


def replay_prefix(
    run: dict[str, Any],
    checkpoint: dict[str, Any],
    *,
    environments_dir: Path,
):
    from arc_agi import Arcade, OperationMode
    from arcengine import GameAction

    arcade = Arcade(
        operation_mode=OperationMode.OFFLINE,
        environments_dir=str(environments_dir),
    )
    environment = arcade.make(str(run["game_id"]))
    frame = environment.reset()
    events = [
        _event(frame, action="", previous_board=None),
    ]
    actions = _history_actions(run)
    level_start = _level_start(
        run,
        int(checkpoint["level"]),
    )
    stop = (
        level_start
        + int(checkpoint["action_num"])
    )
    for raw in actions[:stop]:
        action_id = int(
            str(raw.get("id", "ACTION0")).replace("ACTION", "")
        )
        if action_id not in ACTION_NAMES:
            raise ValueError(
                f"control-only panel received action id {action_id}"
            )
        previous_board = board_ascii(frame)
        frame = environment.step(
            GameAction.from_id(action_id),
            data=dict(raw.get("data") or {}),
        )
        events.append(
            _event(
                frame,
                action=ACTION_NAMES[action_id],
                previous_board=previous_board,
            )
        )
    return environment, events, frame


def render_reset_prompt(
    base_prompt: str,
    *,
    actions: Sequence[str],
) -> str:
    pattern = summarize_action_pattern(
        list(actions),
        window=32,
        max_entropy=0.45,
        min_bigram_repeat=0.70,
    )
    return (
        base_prompt
        + "\n\n=== DECISION RESET: STAGNATION CHECKPOINT ===\n"
        + render_action_pattern_evidence(pattern)
        + "\nRe-evaluate what must change to complete this level. "
        "Compare the current goal hypothesis with one plausible alternative. "
        "Choose one action that distinguishes them and avoid blindly "
        "continuing the repeated action pattern. "
        "Return only the JSON action object.\n"
        "=== END DECISION RESET ==="
    )


def _escape_action(
    available: Sequence[str],
    *,
    last_action: str,
    recent_actions: Sequence[str],
) -> str:
    candidates = [
        action
        for action in available
        if action != last_action
    ] or list(available)
    if not candidates:
        return ""
    counts = Counter(recent_actions)
    order = {action: index for index, action in enumerate(available)}
    return min(
        candidates,
        key=lambda action: (counts[action], order[action]),
    )


def _load_model(model_dir: Path):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        model_dir,
        local_files_only=True,
    )
    tokenizer.padding_side = "left"
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        model_dir,
        local_files_only=True,
        torch_dtype=torch.bfloat16,
        low_cpu_mem_usage=True,
    )
    model.to("cuda").eval()
    return tokenizer, model, torch


def _generate_action(
    prompt: str,
    *,
    tokenizer: Any,
    model: Any,
    torch: Any,
) -> tuple[str, str]:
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
        truncation=True,
        max_length=8192,
    ).to("cuda")
    with torch.inference_mode():
        generated = model.generate(
            **inputs,
            max_new_tokens=16,
            do_sample=False,
            pad_token_id=tokenizer.pad_token_id,
            eos_token_id=tokenizer.eos_token_id,
            use_cache=True,
        )
    width = inputs["input_ids"].shape[1]
    return (
        tokenizer.decode(
            generated[0, width:],
            skip_special_tokens=True,
        ),
        parse_action(
            tokenizer.decode(
                generated[0, width:],
                skip_special_tokens=True,
            )
        ),
    )


def run_arm(
    environment: Any,
    events: list[dict[str, Any]],
    initial_frame: Any,
    *,
    arm: str,
    max_actions: int,
    tokenizer: Any,
    model: Any,
    torch: Any,
    tree_advisor: Any = None,
) -> dict[str, Any]:
    from arcengine import GameAction

    environment = copy.deepcopy(environment)
    events = copy.deepcopy(events)
    initial_level = int(events[-1]["level"])
    last_actions = [
        event["action_display"]
        for event in events
        if event.get("action_display")
    ]
    reset_used = False
    invalid_choices = 0
    board_changes = 0
    action_rows = []
    tree_status = None
    final_frame = initial_frame
    for step in range(1, max_actions + 1):
        available = _available_controls(final_frame)
        if not available:
            break
        prompt = build_prompt(events, len(events) - 1)
        if arm != "base" and not reset_used:
            prompt = render_reset_prompt(
                prompt,
                actions=last_actions,
            )
            reset_used = True
        raw, selected = _generate_action(
            prompt,
            tokenizer=tokenizer,
            model=model,
            torch=torch,
        )
        if selected not in available:
            invalid_choices += 1
            selected = available[0]
        if arm == "reset_tree" and step == 1 and tree_advisor is not None:
            tree_advice = tree_advisor.advise(
                game="external-panel",
                current_frame={
                    "ascii": events[-1]["board_ascii"],
                    "level": events[-1]["level"],
                },
                entries=_tree_entries(events),
                valid_actions=available,
                previous_step_summary=events[-1],
            )
            tree_status = {
                key: value
                for key, value in tree_advice.items()
                if key in {"status", "actions", "margin", "error"}
            }
            tree_actions = [
                action
                for action in tree_advice.get("actions") or []
                if action in available
            ]
            if tree_advice.get("status") in {"accepted", "cached"} and tree_actions:
                selected = tree_actions[0]
        if (
            arm == "reset_escape"
            and step == 1
            and selected == last_actions[-1]
        ):
            selected = _escape_action(
                available,
                last_action=last_actions[-1],
                recent_actions=last_actions[-32:],
            )
        previous_board = board_ascii(final_frame)
        frame = environment.step(
            GameAction.from_id(ACTION_IDS[selected]),
            data={},
        )
        changed = previous_board != board_ascii(frame)
        board_changes += int(changed)
        event = _event(
            frame,
            action=selected,
            previous_board=previous_board,
        )
        events.append(event)
        last_actions.append(selected)
        action_rows.append(
            {
                "step": step,
                "selected": selected,
                "raw": raw,
                "board_changed": changed,
                "level": event["level"],
                "state": event["state"],
            }
        )
        final_frame = frame
        if event["level"] > initial_level:
            break
        if event["game_over"] or event["run_complete"]:
            break
    final_level = int(events[-1]["level"])
    return {
        "arm": arm,
        "initial_level": initial_level,
        "final_level": final_level,
        "level_completed": final_level > initial_level,
        "run_complete": bool(events[-1].get("run_complete")),
        "steps": len(action_rows),
        "board_changes": board_changes,
        "board_change_fraction": (
            board_changes / len(action_rows) if action_rows else 0.0
        ),
        "invalid_choices": invalid_choices,
        "actions": action_rows,
        "tree_status": tree_status,
    }


def summarize_pairs(
    pairs: list[dict[str, Any]],
) -> dict[str, Any]:
    base = [pair["base"] for pair in pairs]
    reset = [pair["reset"] for pair in pairs]
    summary = {
        "pairs": len(pairs),
        "base_level_completions": sum(
            item["level_completed"] for item in base
        ),
        "reset_level_completions": sum(
            item["level_completed"] for item in reset
        ),
        "paired_reset_minus_base": sum(
            int(item["reset"]["level_completed"])
            - int(item["base"]["level_completed"])
            for item in pairs
        ),
        "base_board_change_fraction": (
            sum(item["board_change_fraction"] for item in base)
            / max(1, len(base))
        ),
        "reset_board_change_fraction": (
            sum(item["board_change_fraction"] for item in reset)
            / max(1, len(reset))
        ),
        "first_action_divergence": sum(
            pair["base"]["actions"][0]["selected"]
            != pair["reset"]["actions"][0]["selected"]
            for pair in pairs
            if pair["base"]["actions"] and pair["reset"]["actions"]
        ),
        "invalid_choice_increase": (
            sum(item["invalid_choices"] for item in reset)
            - sum(item["invalid_choices"] for item in base)
        ),
    }
    if pairs and all("reset_escape" in pair for pair in pairs):
        escape = [pair["reset_escape"] for pair in pairs]
        summary.update(
            {
                "escape_level_completions": sum(
                    item["level_completed"] for item in escape
                ),
                "paired_escape_minus_base": sum(
                    int(item["reset_escape"]["level_completed"])
                    - int(item["base"]["level_completed"])
                    for item in pairs
                ),
                "escape_board_change_fraction": (
                    sum(item["board_change_fraction"] for item in escape)
                    / max(1, len(escape))
                ),
                "escape_first_action_divergence": sum(
                    pair["base"]["actions"][0]["selected"]
                    != pair["reset_escape"]["actions"][0]["selected"]
                    for pair in pairs
                    if pair["base"]["actions"]
                    and pair["reset_escape"]["actions"]
                ),
            }
        )
    if pairs and all("reset_tree" in pair for pair in pairs):
        tree = [pair["reset_tree"] for pair in pairs]
        summary.update(
            {
                "tree_level_completions": sum(
                    item["level_completed"] for item in tree
                ),
                "paired_tree_minus_base": sum(
                    int(item["reset_tree"]["level_completed"])
                    - int(item["base"]["level_completed"])
                    for item in pairs
                ),
                "tree_board_change_fraction": (
                    sum(item["board_change_fraction"] for item in tree)
                    / max(1, len(tree))
                ),
                "tree_first_action_divergence": sum(
                    pair["base"]["actions"][0]["selected"]
                    != pair["reset_tree"]["actions"][0]["selected"]
                    for pair in pairs
                    if pair["base"]["actions"]
                    and pair["reset_tree"]["actions"]
                ),
                "tree_accepted_first_actions": sum(
                    bool(item.get("tree_status"))
                    and item["tree_status"].get("status")
                    in {"accepted", "cached"}
                    for item in tree
                ),
            }
        )
    return summary


def render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# ARC3 Adaptive Goal-Reset Local Proxy",
        "",
        f"- Benchmark SHA-256: `{report['source']['benchmark_sha256']}`",
        f"- Model: `{report['source']['model']}`",
        f"- Checkpoints: `{summary['pairs']}`",
        f"- Maximum continuation actions: `{report['configuration']['max_actions']}`",
        "",
        "## Paired result",
        "",
        "| Metric | Base | Reset | Delta |",
        "|---|---:|---:|---:|",
        f"| Level completions | {summary['base_level_completions']} | "
        f"{summary['reset_level_completions']} | "
        f"{summary['paired_reset_minus_base']:+d} |",
        f"| Board-change fraction | "
        f"{summary['base_board_change_fraction']:.3f} | "
        f"{summary['reset_board_change_fraction']:.3f} | "
        f"{summary['reset_board_change_fraction'] - summary['base_board_change_fraction']:+.3f} |",
    ]
    if "escape_level_completions" in summary:
        lines.append(
            f"| Escape level completions | "
            f"{summary['base_level_completions']} | "
            f"{summary['escape_level_completions']} | "
            f"{summary['paired_escape_minus_base']:+d} |"
        )
    if "tree_level_completions" in summary:
        lines.append(
            f"| Tree-reset level completions | "
            f"{summary['base_level_completions']} | "
            f"{summary['tree_level_completions']} | "
            f"{summary['paired_tree_minus_base']:+d} |"
        )
        lines.append(
            f"| Tree-reset board-change fraction | "
            f"{summary['base_board_change_fraction']:.3f} | "
            f"{summary['tree_board_change_fraction']:.3f} | "
            f"{summary['tree_board_change_fraction'] - summary['base_board_change_fraction']:+.3f} |"
        )
        lines.append(
            f"| Escape board-change fraction | "
            f"{summary['base_board_change_fraction']:.3f} | "
            f"{summary['escape_board_change_fraction']:.3f} | "
            f"{summary['escape_board_change_fraction'] - summary['base_board_change_fraction']:+.3f} |"
        )
    lines.extend(
        [
            "",
            f"First-action divergence: `{summary['first_action_divergence']}` "
            f"of `{summary['pairs']}` pairs.",
            f"Invalid-choice increase: `{summary['invalid_choice_increase']}`.",
            "",
            "## Pair detail",
            "",
            "| Game | Run | Level | Base levels | Reset levels | "
            "Escape levels | Tree levels | Base changes | Reset changes | "
            "Escape changes | Tree changes |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for pair in report["pairs"]:
        escape = pair.get("reset_escape")
        tree = pair.get("reset_tree")
        lines.append(
            f"| `{pair['game_id']}` | {pair['run_index']} | "
            f"{pair['level']} | {pair['base']['final_level']} | "
            f"{pair['reset']['final_level']} | "
            f"{escape['final_level'] if escape else '-'} | "
            f"{tree['final_level'] if tree else '-'} | "
            f"{pair['base']['board_changes']} | "
            f"{pair['reset']['board_changes']} | "
            f"{escape['board_changes'] if escape else '-'} | "
            f"{tree['board_changes'] if tree else '-'} |"
        )
    lines.extend(
        [
            "",
            "Both arms replay the identical 60-action prefix on the exact "
            "public environment. This local Qwen3-1.7B panel tests whether "
            "the reset changes behavior; it does not estimate Flash-Next or "
            "hidden-test score.",
            "",
        ]
    )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    parser.add_argument(
        "--environments",
        type=Path,
        default=DEFAULT_ENVIRONMENTS,
    )
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument(
        "--tree-model",
        type=Path,
        default=DEFAULT_TREE_MODEL,
    )
    parser.add_argument("--max-actions", type=int, default=20)
    parser.add_argument("--max-per-game", type=int, default=6)
    parser.add_argument("--arm", choices=("base", "reset"), default="reset")
    parser.add_argument(
        "--include-escape",
        action="store_true",
        help="Run a diagnostic reset-plus-distinct-probe arm.",
    )
    parser.add_argument(
        "--include-tree",
        action="store_true",
        help="Run a reset-plus-safe-tree diagnostic arm.",
    )
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    payload = json.loads(args.benchmark.read_text(encoding="utf-8"))
    checkpoints = select_checkpoints(
        payload,
        max_per_game=args.max_per_game,
    )
    tokenizer, model, torch = _load_model(args.model)
    pairs = []
    runs = payload["game_runs"]
    tree_advisor = None
    tree_temporary = None
    if args.include_tree:
        from src.arc3_tree_direction_advisor_modality import (
            TreeDirectionAdvisor,
        )

        tree_temporary = tempfile.TemporaryDirectory(
            prefix="arc3-reset-tree-proxy-"
        )
        os.environ["ARC3_TREE_ADVISOR_METRICS_ROOT"] = (
            tree_temporary.name
        )
        os.environ["ARC3_TREE_ADVISOR_STATUS_PATH"] = str(
            Path(tree_temporary.name) / "status.json"
        )
        tree_advisor = TreeDirectionAdvisor(
            str(args.tree_model),
            max_calls_per_game=100,
            max_calls_per_level=100,
            min_interval_seconds=0,
            min_margin=0.25,
            prefer_non_space_second=True,
        )
    for index, checkpoint in enumerate(checkpoints, start=1):
        run = runs[int(checkpoint["run_index"])]
        environment, events, initial_frame = replay_prefix(
            run,
            checkpoint,
            environments_dir=args.environments,
        )
        base = run_arm(
            environment,
            events,
            initial_frame,
            arm="base",
            max_actions=args.max_actions,
            tokenizer=tokenizer,
            model=model,
            torch=torch,
        )
        reset = run_arm(
            environment,
            events,
            initial_frame,
            arm="reset",
            max_actions=args.max_actions,
            tokenizer=tokenizer,
            model=model,
            torch=torch,
        )
        escape = (
            run_arm(
                environment,
                events,
                initial_frame,
                arm="reset_escape",
                max_actions=args.max_actions,
                tokenizer=tokenizer,
                model=model,
                torch=torch,
            )
            if args.include_escape
            else None
        )
        reset_tree = (
            run_arm(
                environment,
                events,
                initial_frame,
                arm="reset_tree",
                max_actions=args.max_actions,
                tokenizer=tokenizer,
                model=model,
                torch=torch,
                tree_advisor=tree_advisor,
            )
            if args.include_tree
            else None
        )
        pair = {
            "game_id": checkpoint["game_id"],
            "run_index": checkpoint["run_index"],
            "level": checkpoint["level"],
            "action_num": checkpoint["action_num"],
            "normalized_entropy": checkpoint["normalized_entropy"],
            "bigram_repeat_fraction": checkpoint[
                "bigram_repeat_fraction"
            ],
            "base": base,
            "reset": reset,
        }
        if escape is not None:
            pair["reset_escape"] = escape
        if reset_tree is not None:
            pair["reset_tree"] = reset_tree
        pairs.append(pair)
        progress = (
            f"[{index}/{len(checkpoints)}] {pair['game_id']} "
            f"run={pair['run_index']} level={pair['level']} "
            f"base={base['final_level']} reset={reset['final_level']} "
        )
        if escape is not None:
            progress += f"escape={escape['final_level']} "
        if reset_tree is not None:
            progress += f"tree={reset_tree['final_level']} "
        progress += (
            f"changes={base['board_changes']}/"
            f"{reset['board_changes']}"
        )
        print(progress, flush=True)
    report = {
        "schema_version": 1,
        "source": {
            "benchmark": str(args.benchmark),
            "benchmark_sha256": _sha256(args.benchmark),
            "environments": str(args.environments),
            "model": str(args.model),
        },
        "configuration": {
            "panel": "control_only_adaptive_early_incomplete",
            "checkpoint_actions": 60,
            "max_actions": args.max_actions,
            "max_per_game": args.max_per_game,
            "decoding": "greedy",
        },
        "summary": summarize_pairs(pairs),
        "pairs": pairs,
        "promotion_gate": {
            "minimum_reset_net_levels": 2,
            "maximum_board_change_regression": 0.0,
            "must_change_first_action": True,
        },
        "claim_boundary": (
            "Local Qwen3-1.7B paired continuation from exact public "
            "checkpoints. Production Flash-Next completion and hidden score "
            "remain unmeasured."
        ),
    }
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.output_markdown.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(json.dumps(report["summary"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
