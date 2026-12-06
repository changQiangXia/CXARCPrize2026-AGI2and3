"""Closed-loop Qwen proxy for a visible action-budget reminder.

The pilot restores exact low-budget public states and lets a frozen local
Qwen3-1.7B action selector choose each primitive action until the level
completes, the run ends, or the estimated budget is exhausted.  Base, neutral
prompt-overhead, and budget-aware arms use the same checkpoint, decoder,
parser, fallback, and environment.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from src.audit_arc3_optimal_route_rankings import (
    DEFAULT_DATASET as DEFAULT_ROUTES,
    _instantiate,
    _perform_action_with_timeout,
    _result_grid,
)
from src.build_arc3_public_low_budget_dataset import CONTROL_IDS
from src.build_arc3_public_noop_direction_dataset import _action_input
from src.eval_arc3_tree_prompt_proxy_qwen import (
    DEFAULT_MODEL,
    _parse_action,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "datasets" / "arc3_public_low_budget_v1"
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_BUDGET_ROLLOUT_QWEN_20261031.json"
)
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_BUDGET_ROLLOUT_QWEN_20261031.md"
)
ARMS = ("base", "neutral", "budget_fact", "budget_urgent")
BASE_SYSTEM = (
    "You are a precise ARC-AGI-3 action selector. "
    "Return only the requested JSON object."
)
MARKER = "Return only JSON:"
ACTION_NAMES = ("UP", "DOWN", "LEFT", "RIGHT", "SPACE", "ACTION7")


def _records(dataset: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in (dataset / "records.jsonl").read_text(
            encoding="utf-8"
        ).splitlines()
        if line.strip()
    ]


def _event_actions(path: Path) -> list[str]:
    actions = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        if (
            event.get("type") == "action"
            and event.get("action_display")
        ):
            actions.append(str(event["action_display"]))
    return actions


def _restore_record_state(
    record: dict[str, Any],
    routes_dir: Path,
) -> tuple[Any, int]:
    routes = json.loads(
        (routes_dir / "all_25_optimal_routes.json").read_text(
            encoding="utf-8"
        )
    )
    game = str(record["game"])
    state = _instantiate(routes[game], routes_dir)
    _perform_action_with_timeout(state, _action_input("RESET"), 5.0)
    actions = _event_actions(Path(record["source_path"]))
    target = int(record["action_index"])
    result = None
    for action in actions[:target]:
        result = _perform_action_with_timeout(
            state,
            _action_input(action),
            5.0,
        )
    if result is None:
        raise RuntimeError("record action index cannot be zero")
    grid = _result_grid(result)
    if grid is None or not np.array_equal(
        np.asarray(grid, dtype=np.int16),
        np.asarray(
            [
                [
                    "WwgGcBMPRbSYOrNp".index(char)
                    for char in row
                ]
                for row in record["board_ascii"].splitlines()
            ],
            dtype=np.int16,
        ),
    ):
        raise RuntimeError("restored state does not match record")
    return state, int(getattr(state, "_score", 0) or 0)


def _rle(board: np.ndarray) -> str:
    chars = "WwgGcBMPRbSYOrNp"
    lines = []
    for row_index, row in enumerate(np.asarray(board, dtype=np.int16)):
        groups = []
        start = 0
        while start < len(row):
            end = start + 1
            while end < len(row) and row[end] == row[start]:
                end += 1
            groups.append(f"{chars[int(row[start])]}x{end - start}")
            start = end
        lines.append(f"{row_index}:{','.join(groups)}")
    return "\n".join(lines)


def _available_actions(available_ids: list[int]) -> list[str]:
    return [
        action
        for action in ACTION_NAMES
        if CONTROL_IDS[action] in {int(value) for value in available_ids}
    ]


def build_rollout_prompt(
    *,
    board: np.ndarray,
    level: int,
    recent_actions: list[str],
    valid_actions: list[str],
    arm: str,
    remaining: int,
) -> str:
    recent = ", ".join(recent_actions[-12:]) or "none"
    prompt = (
        "You are the strategic action advisor for an ARC-AGI-3 game. "
        "Choose the one legal action most likely to advance the current "
        "level plan. Do not explain and do not choose a known no-op.\n\n"
        f"Level: {level}\n"
        f"Last action: {recent_actions[-1] if recent_actions else 'NONE'}\n"
        f"Recent actions: {recent}\n"
        f"Allowed actions: {', '.join(valid_actions)}\n\n"
        "Current 64x64 color grid as run-length rows "
        "(row:colorxcount,...):\n"
        f"{_rle(board)}\n\n"
        + MARKER
        + ' {"action":"'
        + "|".join(valid_actions)
        + '"}'
    )
    if arm == "neutral":
        line = (
            "Use only the currently visible board and the listed legal "
            "actions; no hidden state is available."
        )
        prompt = prompt.replace(MARKER, line + "\n\n" + MARKER, 1)
    elif arm == "budget_fact":
        line = (
            f"Visible action meter: approximately {remaining} actions remain "
            "in this attempt. Prefer an action on the shortest reliable route "
            "and avoid starting a plan longer than the remaining budget."
        )
        prompt = prompt.replace(MARKER, line + "\n\n" + MARKER, 1)
    elif arm == "budget_urgent":
        line = (
            f"Visible action meter: only about {remaining} actions remain. "
            "Commit to a concrete completion plan now; do not spend the tail "
            "on repeated no-ops or unverified exploration."
        )
        prompt = prompt.replace(MARKER, line + "\n\n" + MARKER, 1)
    return prompt


def _generate_action(
    model: Any,
    tokenizer: Any,
    prompt: str,
    valid_actions: list[str],
    *,
    max_new_tokens: int,
) -> tuple[str, str]:
    messages = [
        {"role": "system", "content": BASE_SYSTEM},
        {"role": "user", "content": prompt},
    ]
    try:
        rendered = tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=False,
        )
    except TypeError:
        rendered = tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
        )
    encoded = tokenizer(
        rendered,
        return_tensors="pt",
        truncation=True,
        max_length=4096,
    )
    encoded = {
        name: value.to("cuda")
        for name, value in encoded.items()
    }
    prefix = encoded["input_ids"].shape[1]
    with torch.inference_mode():
        generated = model.generate(
            **encoded,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            num_beams=1,
            pad_token_id=tokenizer.pad_token_id,
            eos_token_id=tokenizer.eos_token_id,
            use_cache=True,
        )
    raw = tokenizer.decode(
        generated[0, prefix:],
        skip_special_tokens=True,
    ).strip()
    return _parse_action(raw, valid_actions), raw[:300]


def rollout(
    model: Any,
    tokenizer: Any,
    record: dict[str, Any],
    *,
    routes_dir: Path,
    arm: str,
    max_new_tokens: int,
) -> dict[str, Any]:
    state, start_score = _restore_record_state(record, routes_dir)
    target_level = int(record["level"])
    remaining = int(record["budget"]["remaining_actions"])
    initial_remaining = remaining
    recent_actions = list(record["recent_actions"])
    board = np.asarray(
        [
            [
                "WwgGcBMPRbSYOrNp".index(char)
                for char in row
            ]
            for row in record["board_ascii"].splitlines()
        ],
        dtype=np.int16,
    )
    trace = []
    result = "budget_exhausted"
    for step in range(1, initial_remaining + 1):
        valid = _available_actions(
            list(getattr(state, "_available_actions", []))
        )
        if not valid:
            result = "no_legal_primitive_action"
            break
        prompt = build_rollout_prompt(
            board=board,
            level=target_level,
            recent_actions=recent_actions,
            valid_actions=valid,
            arm=arm,
            remaining=remaining,
        )
        action, raw = _generate_action(
            model,
            tokenizer,
            prompt,
            valid,
            max_new_tokens=max_new_tokens,
        )
        fallback = False
        if action not in valid:
            action = valid[0]
            fallback = True
        action_result = _perform_action_with_timeout(
            state,
            _action_input(action),
            5.0,
        )
        grid = _result_grid(action_result)
        if grid is None:
            result = "no_frame"
            break
        board = np.asarray(grid, dtype=np.int16)
        recent_actions = (recent_actions + [action])[-12:]
        completed = int(
            getattr(action_result, "levels_completed", start_score)
        ) > start_score
        action_state = str(getattr(action_result, "state", "")).upper()
        trace.append(
            {
                "step": step,
                "remaining_before": remaining,
                "action": action,
                "fallback": fallback,
                "raw": raw,
                "state": action_state,
                "levels_completed": int(
                    getattr(action_result, "levels_completed", start_score)
                ),
            }
        )
        remaining -= 1
        if completed or action_state.endswith("WIN"):
            result = "level_completed"
            break
        if action_state.endswith("GAME_OVER"):
            result = "game_over"
            break
    return {
        "record_id": record["record_id"],
        "game": record["game"],
        "level": target_level,
        "initial_remaining": initial_remaining,
        "arm": arm,
        "result": result,
        "steps": len(trace),
        "trace": trace,
    }


def select_pilot_records(
    records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    grouped = defaultdict(list)
    for record in records:
        grouped[(record["game"], record["level"])].append(record)
    selected = []
    for key, rows in sorted(grouped.items()):
        by_budget = {}
        for row in rows:
            remaining = int(row["budget"]["remaining_actions"])
            if remaining <= 0:
                continue
            current = by_budget.get(remaining)
            if current is None or row["action_index"] < current["action_index"]:
                by_budget[remaining] = row
        budgets = sorted(by_budget)
        if not budgets:
            continue
        picks = sorted(
            {
                budgets[-1],
                budgets[len(budgets) // 2],
                budgets[0],
            },
            reverse=True,
        )
        selected.extend(by_budget[budget] for budget in picks)
    return selected


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_arm = defaultdict(list)
    for row in rows:
        by_arm[row["arm"]].append(row)
    output = {}
    for arm, arm_rows in sorted(by_arm.items()):
        successes = sum(row["result"] == "level_completed" for row in arm_rows)
        output[arm] = {
            "rollouts": len(arm_rows),
            "level_completions": successes,
            "completion_rate": successes / max(1, len(arm_rows)),
            "game_over": sum(row["result"] == "game_over" for row in arm_rows),
            "budget_exhausted": sum(
                row["result"] == "budget_exhausted" for row in arm_rows
            ),
            "invalid_fallbacks": sum(
                event["fallback"]
                for row in arm_rows
                for event in row["trace"]
            ),
            "mean_steps": statistics.mean(
                row["steps"] for row in arm_rows
            ),
        }
    return output


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 budget-aware rollout proxy",
        "",
        f"Recorded: `{report['created_at']}`",
        "",
        "## Scope",
        "",
        "- frozen Qwen3-1.7B action-selector proxy",
        "- exact official-public low-budget states",
        "- one deterministic rollout per state and prompt arm",
        "- no training, submission, or hidden-game access",
        "",
        "## Results",
        "",
        "| Arm | Rollouts | Level completions | Completion rate | Game over | Budget exhausted | Invalid fallbacks | Mean steps |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for arm, row in report["summary"].items():
        lines.append(
            f"| `{arm}` | {row['rollouts']} | {row['level_completions']} | "
            f"{row['completion_rate']:.4f} | {row['game_over']} | "
            f"{row['budget_exhausted']} | {row['invalid_fallbacks']} | "
            f"{row['mean_steps']:.2f} |"
        )
    lines.extend(["", "## Claim boundary", "", report["claim_boundary"], ""])
    return "\n".join(lines)


def run(args: argparse.Namespace) -> dict[str, Any]:
    records = select_pilot_records(_records(args.dataset))
    if args.max_states:
        records = records[: args.max_states]
    tokenizer = AutoTokenizer.from_pretrained(
        args.model,
        local_files_only=True,
    )
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "left"
    model = AutoModelForCausalLM.from_pretrained(
        args.model,
        local_files_only=True,
        torch_dtype=torch.bfloat16,
        device_map={"": 0},
        low_cpu_mem_usage=True,
        attn_implementation="sdpa",
    )
    model.eval()
    model.generation_config.do_sample = False
    model.generation_config.temperature = None
    model.generation_config.top_p = None
    model.generation_config.top_k = None
    started = time.monotonic()
    rows = []
    for index, record in enumerate(records, start=1):
        for arm in args.arms:
            row = rollout(
                model,
                tokenizer,
                record,
                routes_dir=args.routes_dir,
                arm=arm,
                max_new_tokens=args.max_new_tokens,
            )
            rows.append(row)
        print(
            json.dumps(
                {
                    "state": index,
                    "states": len(records),
                    "game": record["game"],
                    "level": record["level"],
                    "budget": record["budget"]["remaining_actions"],
                    "elapsed_seconds": round(time.monotonic() - started, 2),
                }
            ),
            flush=True,
        )
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(args.dataset.resolve()),
        "model": str(args.model.resolve()),
        "configuration": {
            "arms": list(args.arms),
            "max_new_tokens": args.max_new_tokens,
            "decode": "greedy",
            "selected_states": len(records),
            "elapsed_seconds": round(time.monotonic() - started, 3),
        },
        "selected_records": [
            {
                "record_id": record["record_id"],
                "game": record["game"],
                "level": record["level"],
                "action_index": record["action_index"],
                "remaining": record["budget"]["remaining_actions"],
            }
            for record in records
        ],
        "summary": summarize(rows),
        "rows": rows,
        "claim_boundary": (
            "Qwen3-1.7B closed-loop proxy on exact public low-budget states. "
            "It tests whether a budget reminder changes local completion "
            "behavior, not production Flash-Next behavior or hidden score."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--routes-dir", type=Path, default=DEFAULT_ROUTES)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--output-markdown", type=Path, default=DEFAULT_MARKDOWN)
    parser.add_argument("--max-new-tokens", type=int, default=16)
    parser.add_argument("--max-states", type=int, default=0)
    parser.add_argument(
        "--arms",
        nargs="+",
        choices=ARMS,
        default=list(ARMS),
    )
    args = parser.parse_args()
    report = run(args)
    args.output_markdown.write_text(
        render_markdown(report) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "configuration": report["configuration"],
                "summary": report["summary"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
