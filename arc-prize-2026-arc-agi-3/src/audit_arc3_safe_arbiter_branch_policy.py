"""Run a branch-independent local Qwen policy after safe-arbiter forks.

The requested and replacement branches restart from the same exact native
environment state. After the first action, both branches are observed and acted
on by the same frozen local policy on every step. This is a public-game
surrogate, not the production Qwen3.8 model or a hidden-score estimate.
"""

from __future__ import annotations

import argparse
import copy
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from src.audit_arc3_safe_arbiter_v3_replacements import (
    DEFAULT_ARTIFACTS,
    DEFAULT_CONFIG,
    DEFAULT_ENVIRONMENTS,
    ReplacementCase,
    event_grid,
    game_grid,
    load_events,
    load_game,
    normalize_action,
    perform_action,
    replay_exact_prefix,
)
from src.benchmark_arc3_qwen_planner import build_prompt, parse_action


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = ROOT / "external" / "models" / "qwen3_1_7b"
DEFAULT_ADAPTER = ROOT / "models" / "arc3_qwen3_1_7b_action_lora_final"
DEFAULT_JSON = (
    ROOT / "research" / "ARC3_SAFE_ARBITER_QWEN_BRANCH_POLICY_20261031.json"
)
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_SAFE_ARBITER_QWEN_BRANCH_POLICY_20261031.md"
)
COLOR_CHARS = "WwgGcBMPRbSYOrNp"
PRIMITIVE = ("UP", "DOWN", "LEFT", "RIGHT", "SPACE")


def board_ascii(board: np.ndarray) -> str:
    values = np.asarray(board, dtype=np.int16)
    return "\n".join(
        "".join(COLOR_CHARS[int(value)] for value in row)
        for row in values
    )


def game_event(
    game: Any,
    *,
    before_board: np.ndarray,
    action: str,
    previous_levels: int,
) -> dict[str, Any]:
    board = game_grid(game)
    state = str(getattr(game, "_state", ""))
    levels = int(getattr(game, "_score", 0) or 0)
    return {
        "board": board.tolist(),
        "board_ascii": board_ascii(board),
        "board_changed": not np.array_equal(before_board, board),
        "level": int(getattr(game, "_current_level_index", 0) or 0) + 1,
        "state": state,
        "action_display": normalize_action(action),
        "level_completed": levels > previous_levels,
        "levels_completed": levels,
        "game_over": state.endswith("GAME_OVER"),
        "done": state.endswith("WIN"),
        "run_complete": state.endswith("WIN"),
    }


def available_primitive_actions(game: Any) -> list[str]:
    reverse = {1: "UP", 2: "DOWN", 3: "LEFT", 4: "RIGHT", 5: "SPACE"}
    return [
        reverse[int(value)]
        for value in (getattr(game, "_available_actions", []) or [])
        if int(value) in reverse
    ]


def render_prompt(history: list[dict[str, Any]]) -> str:
    return build_prompt(history, len(history) - 1)


def load_policy(model_dir: Path, adapter_dir: Path, *, device: str = "cuda"):
    import torch
    from peft import PeftModel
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
    model = PeftModel.from_pretrained(
        model,
        adapter_dir,
        is_trainable=False,
    )
    model.generation_config.do_sample = False
    model.generation_config.temperature = None
    model.generation_config.top_p = None
    model.generation_config.top_k = None
    model.to(device)
    model.eval()
    return tokenizer, model, torch


def batch_choose_actions(
    histories: list[list[dict[str, Any]]],
    *,
    tokenizer: Any,
    model: Any,
    torch: Any,
    max_length: int = 4096,
) -> list[dict[str, Any]]:
    if not histories:
        return []
    rendered = [
        tokenizer.apply_chat_template(
            [
                {
                    "role": "system",
                    "content": (
                        "You are a concise ARC-AGI-3 action planner. "
                        "Return only the requested JSON object."
                    ),
                },
                {"role": "user", "content": render_prompt(history)},
            ],
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=False,
        )
        + '{"action":"'
        for history in histories
    ]
    inputs = tokenizer(
        rendered,
        return_tensors="pt",
        padding=True,
        truncation=True,
        max_length=int(max_length),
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
    outputs = []
    for row in generation:
        text = tokenizer.decode(
            row[width:],
            skip_special_tokens=True,
        )
        outputs.append(
            {
                "raw": text,
                "parsed": parse_action(text),
            }
        )
    return outputs


def branch_choice(
    output: dict[str, Any],
    valid_actions: list[str],
) -> tuple[str, str]:
    parsed = normalize_action(output.get("parsed"))
    if parsed in valid_actions:
        return parsed, "model"
    if valid_actions:
        return valid_actions[0], "fallback_first_valid"
    return "UP", "fallback_up"


def run_branch_policy(
    base_game: Any,
    first_action: str,
    initial_history: list[dict[str, Any]],
    *,
    tokenizer: Any,
    model: Any,
    torch: Any,
    max_steps: int,
    max_length: int,
) -> dict[str, Any]:
    game = copy.deepcopy(base_game)
    history = copy.deepcopy(initial_history)
    before = game_grid(game)
    previous_levels = int(getattr(game, "_score", 0) or 0)
    result = perform_action(game, first_action)
    history.append(
        game_event(
            game,
            before_board=before,
            action=first_action,
            previous_levels=previous_levels,
        )
    )
    choices = [
        {
            "step": 0,
            "action": normalize_action(first_action),
            "source": "branch_fork",
            "raw": None,
            "score": int(getattr(game, "_score", 0) or 0),
            "level_index": int(getattr(game, "_current_level_index", 0) or 0),
            "state": str(getattr(game, "_state", "")),
        }
    ]
    deaths = 0
    resets = 0
    for step in range(1, int(max_steps) + 1):
        state = str(getattr(game, "_state", ""))
        if state.endswith("WIN"):
            break
        if state.endswith("GAME_OVER"):
            deaths += 1
            before = game_grid(game)
            previous_levels = int(getattr(game, "_score", 0) or 0)
            perform_action(game, "RESET")
            resets += 1
            history.append(
                game_event(
                    game,
                    before_board=before,
                    action="RESET",
                    previous_levels=previous_levels,
                )
            )
        valid = available_primitive_actions(game)
        if not valid:
            break
        output = batch_choose_actions(
            [history],
            tokenizer=tokenizer,
            model=model,
            torch=torch,
            max_length=max_length,
        )[0]
        action, source = branch_choice(output, valid)
        before = game_grid(game)
        previous_levels = int(getattr(game, "_score", 0) or 0)
        perform_action(game, action)
        history.append(
            game_event(
                game,
                before_board=before,
                action=action,
                previous_levels=previous_levels,
            )
        )
        choices.append(
            {
                "step": step,
                "action": action,
                "source": source,
                "raw": output.get("raw"),
                "score": int(getattr(game, "_score", 0) or 0),
                "level_index": int(
                    getattr(game, "_current_level_index", 0) or 0
                ),
                "state": str(getattr(game, "_state", "")),
            }
        )
    final_levels = int(getattr(game, "_score", 0) or 0)
    return {
        "first_action": normalize_action(first_action),
        "policy_steps_requested": int(max_steps),
        "policy_steps_executed": len([row for row in choices if row["step"]]) ,
        "score": final_levels,
        "level_index": int(
            getattr(game, "_current_level_index", 0) or 0
        ),
        "state": str(getattr(game, "_state", "")),
        "deaths": deaths,
        "automatic_resets": resets,
        "choices": choices,
    }


def load_initial_history(
    event_path: Path,
    stop_index: int,
) -> list[dict[str, Any]]:
    initial, actions = load_events(event_path)
    return copy.deepcopy([initial, *actions[:stop_index]])


def run_case(
    case: ReplacementCase,
    *,
    environments: Path,
    artifacts_path: Path,
    tokenizer: Any,
    model: Any,
    torch: Any,
    max_steps: int,
    max_length: int,
) -> dict[str, Any]:
    if case.event_path:
        event_path = Path(case.event_path)
        if not event_path.is_absolute():
            event_path = ROOT / event_path
    else:
        event_paths = sorted(
            (ROOT / "remote_outputs" / "arc3_safe_arbiter_dev_v3_complete" / "artifacts").glob(
                f"{case.game}-{case.game_id}_p0_events.jsonl"
            )
        )
        if len(event_paths) != 1:
            raise RuntimeError(f"cannot locate event log for {case.case_id}")
        event_path = event_paths[0]
    initial, actions = load_events(event_path)
    target_index = next(
        index
        for index, event in enumerate(actions)
        if int(event.get("action_num", -1)) == case.action_num
    )
    base = load_game(
        environments,
        case.game,
        case.game_id,
        module_name=f"branch_policy_{case.case_id}",
    )
    replay = replay_exact_prefix(base, initial, actions, target_index)
    history = load_initial_history(event_path, target_index)
    requested = run_branch_policy(
        base,
        case.requested_action,
        history,
        tokenizer=tokenizer,
        model=model,
        torch=torch,
        max_steps=max_steps,
        max_length=max_length,
    )
    replacement = run_branch_policy(
        base,
        case.replacement_action,
        history,
        tokenizer=tokenizer,
        model=model,
        torch=torch,
        max_steps=max_steps,
        max_length=max_length,
    )
    return {
        "case": {
            "case_id": case.case_id,
            "game": case.game,
            "game_id": case.game_id,
            "action_num": case.action_num,
            "requested_action": case.requested_action,
            "replacement_action": case.replacement_action,
            "event_path": str(event_path.resolve()),
        },
        "replay": replay,
        "requested": requested,
        "replacement": replacement,
        "delta_replacement_minus_requested": {
            "score": replacement["score"] - requested["score"],
            "level_index": (
                replacement["level_index"] - requested["level_index"]
            ),
            "deaths": replacement["deaths"] - requested["deaths"],
        },
    }


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    payload = json.loads(args.config.read_text(encoding="utf-8"))
    cases = [
        ReplacementCase.from_payload(row)
        for row in payload.get("cases") or []
    ]
    tokenizer, model, torch = load_policy(
        args.model,
        args.adapter,
        device=args.device,
    )
    rows = [
        run_case(
            case,
            environments=args.environments,
            artifacts_path=args.artifacts,
            tokenizer=tokenizer,
            model=model,
            torch=torch,
            max_steps=args.max_steps,
            max_length=args.max_length,
        )
        for case in cases
    ]
    deltas = [
        row["delta_replacement_minus_requested"]["level_index"]
        for row in rows
    ]
    wins = sum(delta > 0 for delta in deltas)
    ties = sum(delta == 0 for delta in deltas)
    losses = sum(delta < 0 for delta in deltas)
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "model": {
            "base": str(args.model.resolve()),
            "adapter": str(args.adapter.resolve()),
            "device": args.device,
            "max_steps": int(args.max_steps),
            "max_length": int(args.max_length),
        },
        "protocol": {
            "branches": "requested and replacement first actions",
            "continuation": (
                "the same frozen local Qwen policy observes each branch and "
                "selects every following primitive action"
            ),
            "automatic_game_over_reset": True,
            "primary_metric": "final completed levels",
        },
        "summary": {
            "cases": len(rows),
            "replacement_wins": wins,
            "ties": ties,
            "replacement_losses": losses,
            "mean_level_delta_replacement_minus_requested": (
                statistics.mean(deltas) if deltas else 0.0
            ),
            "decision": (
                "insufficient_for_dev"
                if wins < 2 or losses > 0
                else "requires_production_model_replication"
            ),
        },
        "cases": rows,
        "claim_boundary": (
            "The local Qwen3-1.7B LoRA is an independent continuation "
            "surrogate trained by imitation on public traces. It is not the "
            "production Qwen3.8-Flash-Next policy and does not estimate hidden "
            "score. Complete-game capability of this policy is unproven."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 Safe-Arbiter Branch Policy Audit",
        "",
        f"Recorded: `{report['created_at']}`",
        "",
        "## Protocol",
        "",
        "- Restore the exact pre-action native environment.",
        "- Apply the requested action on one branch and the replacement on the",
        "  other.",
        "- Let the same frozen Qwen3-1.7B LoRA policy observe and choose every",
        "  subsequent primitive action independently on each branch.",
        "- Automatically reset a branch after `GAME_OVER` and continue.",
        "",
        "| Case | Requested score/level | Replacement score/level | Level delta | Deaths req/repl |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in report["cases"]:
        case = row["case"]
        requested = row["requested"]
        replacement = row["replacement"]
        delta = row["delta_replacement_minus_requested"]
        lines.append(
            f"| `{case['case_id']}` | "
            f"{requested['score']}/{requested['level_index']} | "
            f"{replacement['score']}/{replacement['level_index']} | "
            f"{delta['level_index']:+d} | "
            f"{requested['deaths']}/{replacement['deaths']} |"
        )
    summary = report["summary"]
    lines.extend(
        [
            "",
            "## Result",
            "",
            f"- Cases: `{summary['cases']}`.",
            f"- Replacement wins/ties/losses: "
            f"`{summary['replacement_wins']}/"
            f"{summary['ties']}/"
            f"{summary['replacement_losses']}`.",
            f"- Mean level delta: "
            f"`{summary['mean_level_delta_replacement_minus_requested']:+.3f}`.",
            f"- Decision: `{summary['decision']}`.",
            "",
            report["claim_boundary"],
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--environments", type=Path, default=DEFAULT_ENVIRONMENTS)
    parser.add_argument("--artifacts", type=Path, default=DEFAULT_ARTIFACTS)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--adapter", type=Path, default=DEFAULT_ADAPTER)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--max-steps", type=int, default=32)
    parser.add_argument("--max-length", type=int, default=4096)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--output-markdown", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()
    report = build_report(args)
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.output_markdown.write_text(
        render_markdown(report) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
