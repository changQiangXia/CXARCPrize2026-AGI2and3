"""Evaluate generic vs structured ARC3 summary prompts with a local model."""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

from src.build_arc3_adaptive_floor_structured_summary_candidate import (
    COMPACT_SUMMARY_PROMPT_PREFIX,
    HANDOFF_STATUS_SUMMARY_PROMPT_PREFIX,
    HANDOFF_SUMMARY_PROMPT_PREFIX,
    STRICT_HANDOFF_SUMMARY_PROMPT_PREFIX,
    SUMMARY_PROMPT_PREFIX,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = ROOT / "external/models/qwen3_1_7b"
DEFAULT_OUTPUT = ROOT / "research/ARC3_SUMMARY_PROMPT_LOCAL_EVAL.json"
DEFAULT_CASES = ROOT / "research/ARC3_SUMMARY_CHECKPOINT_CASES_20261029.json"
TOOL_AGENT_ROOT = ROOT / "research/work/dprime-patched/ARC3-Inference"
if str(TOOL_AGENT_ROOT) not in sys.path:
    sys.path.insert(0, str(TOOL_AGENT_ROOT))
from inference.agent.prompts import SUMMARY_REQUEST_PROMPT  # noqa: E402


CASES: tuple[dict[str, Any], ...] = (
    {
        "id": "navigation_key",
        "context": """We are on level 3 at action 47.
Action 42 proved that collecting the blue key opens the red gate.
From the current position (12,18), UP at action 45 was blocked by a wall.
The remaining explanations are a lever somewhere on the lower row or a timed switch.
The next plan is to move to (7,9), press INTERACT, and inspect whether the lower row moves.
The blue key is consumed and cannot be recovered.
Remaining visible time is 1540 seconds; the switch cooldown is 2 actions.""",
        "facts": [
            "level 3",
            "47",
            "blue key",
            "red gate",
            "(12,18)",
            "lever",
            "timed switch",
            "(7,9)",
            "1540",
            "cooldown",
            "consumed",
        ],
    },
    {
        "id": "click_selection",
        "context": """Level 2 is at action 19. Clicking the green 3x3 object at (24,31) changed only the HUD score.
The two plausible targets are the left cyan diamond and the lower yellow triangle.
The current plan is to click the cyan diamond at (18,41), then compare the gameplay board with the HUD.
We verified that MOUSE coordinates use row then column.
No irreversible state exists yet. Remaining time is 2100 seconds.""",
        "facts": [
            "level 2",
            "19",
            "(24,31)",
            "HUD",
            "cyan diamond",
            "yellow triangle",
            "(18,41)",
            "row then column",
            "2100",
        ],
    },
    {
        "id": "counter_phase",
        "context": """Level 4 action 88: the visible counter cycles every four actions.
Actions with phase 1 moved the platform; phase 3 returned it.
The key uncertainty is whether INTERACT must be used exactly at phase 2.
The plan is to wait two actions, use INTERACT, and inspect the next transition.
One attempt already failed at phase 0 and is unsafe to repeat.
Time remaining is 930 seconds. A failed INTERACT consumes the active token.""",
        "facts": [
            "level 4",
            "88",
            "every four actions",
            "phase 1",
            "phase 3",
            "phase 2",
            "INTERACT",
            "phase 0",
            "930",
            "consumes",
        ],
    },
    {
        "id": "wrong_goal",
        "context": """At level 1 action 31, we established that shrinking the red energy bar is not the level goal.
The real goal is to align three white markers while the energy bar is only a timer.
The previous action batch tried repeated clicks and was refuted.
Remaining hypotheses are rotating the center object or moving the player to the right edge.
The next probes are DOWN, then inspect the white marker positions.
Remaining time 2500 seconds; no irreversible action has been taken.""",
        "facts": [
            "level 1",
            "31",
            "energy bar",
            "not the level goal",
            "three white markers",
            "timer",
            "rotating",
            "right edge",
            "DOWN",
            "2500",
            "irreversible",
        ],
    },
)

FIELD_PATTERNS = {
    "level_or_action": r"\b(?:level|action)s?\b",
    "verified_evidence": r"\b(?:verified|confirmed|established|evidence)\b",
    "refuted": r"\b(?:refuted|ruled out|unsafe|failed|blocked)\b",
    "hypotheses": r"\b(?:hypothes\w*|uncertain|alternatives?|explanations?)\b",
    "plan_or_probes": r"\b(?:plan|probes?|next)\b",
    "budget_or_counters": (
        r"\b(?:budget|counter|cooldown|remaining|irreversible|timer)\b"
    ),
    "observation_vs_assumption": (
        r"\b(?:observed|observations?|assumptions?|assumed|established)\b"
    ),
}


def score_summary(summary: str, facts: list[str]) -> dict[str, Any]:
    normalized = " ".join(summary.lower().split())
    matched_facts = [
        fact for fact in facts if " ".join(fact.lower().split()) in normalized
    ]
    fields = {
        name: bool(re.search(pattern, summary, re.IGNORECASE))
        for name, pattern in FIELD_PATTERNS.items()
    }
    labels = (
        "CURRENT",
        "VERIFIED",
        "REFUTED",
        "OPEN",
        "PLAN",
        "BUDGET",
        "LIMITS",
    )
    present_labels = {
        label: bool(
            re.search(
                rf"(?im)^\s*[-*]?\s*{label}\s*:",
                summary,
            )
        )
        for label in labels
    }
    board_dump_lines = sum(
        bool(
            re.fullmatch(
                r"[WwGgCcBbMmPpRrSsYyOoNn]{40,}",
                line.strip(),
            )
        )
        for line in summary.splitlines()
    )
    return {
        "summary": summary,
        "summary_chars": len(summary),
        "matched_facts": matched_facts,
        "fact_recall": len(matched_facts) / max(1, len(facts)),
        "field_coverage": fields,
        "field_coverage_rate": sum(fields.values()) / len(fields),
        "label_coverage": present_labels,
        "label_coverage_rate": sum(present_labels.values()) / len(labels),
        "nonempty_line_count": sum(
            bool(line.strip()) for line in summary.splitlines()
        ),
        "char_budget_pass": len(summary) <= 900,
        "board_dump_lines": board_dump_lines,
    }


def build_prompts() -> dict[str, str]:
    return {
        "generic": SUMMARY_REQUEST_PROMPT,
        "structured": f"{SUMMARY_PROMPT_PREFIX}\n\n{SUMMARY_REQUEST_PROMPT}",
        "compact": (
            f"{COMPACT_SUMMARY_PROMPT_PREFIX}\n\n"
            f"{SUMMARY_REQUEST_PROMPT}"
        ),
        "handoff": (
            f"{HANDOFF_SUMMARY_PROMPT_PREFIX}\n\n"
            f"{SUMMARY_REQUEST_PROMPT}"
        ),
        "strict": (
            f"{STRICT_HANDOFF_SUMMARY_PROMPT_PREFIX}\n\n"
            f"{SUMMARY_REQUEST_PROMPT}"
        ),
        "handoff_status": (
            f"{HANDOFF_STATUS_SUMMARY_PROMPT_PREFIX}\n\n"
            f"{SUMMARY_REQUEST_PROMPT}"
        ),
    }


def load_cases(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    raw_cases = payload.get("cases") if isinstance(payload, dict) else payload
    if not isinstance(raw_cases, list) or not raw_cases:
        raise ValueError(f"case file contains no cases: {path}")
    cases = []
    seen = set()
    for raw in raw_cases:
        if not isinstance(raw, dict):
            raise ValueError(f"case must be an object: {raw!r}")
        case_id = str(raw.get("id") or "").strip()
        context = raw.get("context")
        facts = raw.get("facts")
        if not case_id or case_id in seen:
            raise ValueError(f"missing or duplicate case id: {case_id!r}")
        if not isinstance(context, str) or not context.strip():
            raise ValueError(f"case {case_id} has no context")
        if not isinstance(facts, list) or not all(
            isinstance(fact, str) and fact for fact in facts
        ):
            raise ValueError(f"case {case_id} has invalid facts")
        seen.add(case_id)
        cases.append(
            {
                **raw,
                "id": case_id,
                "game": str(raw.get("game") or case_id.split("_", 1)[0]),
            }
        )
    return cases


def _load_model(model_dir: Path):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        model_dir,
        local_files_only=True,
        trust_remote_code=True,
    )
    model = AutoModelForCausalLM.from_pretrained(
        model_dir,
        local_files_only=True,
        trust_remote_code=True,
        torch_dtype=torch.bfloat16,
        device_map="cuda",
    )
    model.eval()
    return torch, tokenizer, model


def _generate(
    *,
    torch,
    tokenizer,
    model,
    context: str,
    prompt: str,
    max_new_tokens: int,
) -> tuple[str, int]:
    messages = [
        {
            "role": "system",
            "content": (
                "You maintain compact continuation state for an ARC-AGI-3 "
                "interactive-game agent."
            ),
        },
        {"role": "user", "content": f"{context}\n\n{prompt}"},
    ]
    text = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )
    inputs = tokenizer(text, return_tensors="pt").to(model.device)
    with torch.inference_mode():
        output = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            pad_token_id=tokenizer.eos_token_id,
        )
    new_tokens = output[0, inputs["input_ids"].shape[1] :]
    summary = tokenizer.decode(new_tokens, skip_special_tokens=True).strip()
    return summary, int(new_tokens.numel())


def evaluate(
    model_dir: Path,
    *,
    max_new_tokens: int = 384,
    cases: list[dict[str, Any]] | None = None,
    prompt_names: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    if not model_dir.is_dir():
        raise FileNotFoundError(f"model directory not found: {model_dir}")
    resolved_cases = list(cases or CASES)
    if not resolved_cases:
        raise ValueError("evaluation requires at least one case")
    all_prompts = build_prompts()
    selected_names = tuple(prompt_names or all_prompts)
    unknown = sorted(set(selected_names) - set(all_prompts))
    if unknown:
        raise ValueError(f"unknown prompts: {', '.join(unknown)}")
    prompts = {name: all_prompts[name] for name in selected_names}
    torch, tokenizer, model = _load_model(model_dir)
    results: dict[str, list[dict[str, Any]]] = {name: [] for name in prompts}
    started = time.monotonic()
    for case_index, case in enumerate(resolved_cases, start=1):
        for prompt_name, prompt in prompts.items():
            summary, completion_tokens = _generate(
                torch=torch,
                tokenizer=tokenizer,
                model=model,
                context=case["context"],
                prompt=prompt,
                max_new_tokens=max_new_tokens,
            )
            scored = score_summary(summary, case["facts"])
            results[prompt_name].append(
                {
                    "case_id": case["id"],
                    "game": str(
                        case.get("game") or case["id"].split("_", 1)[0]
                    ),
                    "completion_tokens": completion_tokens,
                    **scored,
                }
            )
        if case_index % 10 == 0 or case_index == len(resolved_cases):
            elapsed = time.monotonic() - started
            print(
                "summary_eval_progress "
                f"cases={case_index}/{len(resolved_cases)} "
                f"elapsed_seconds={elapsed:.1f}",
                flush=True,
            )

    cases_by_id = {str(case["id"]): case for case in resolved_cases}

    def aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
        by_game: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            by_game[row["game"]].append(row)
        game_fact = {
            game: sum(item["fact_recall"] for item in game_rows)
            / len(game_rows)
            for game, game_rows in by_game.items()
        }
        game_field = {
            game: sum(item["field_coverage_rate"] for item in game_rows)
            / len(game_rows)
            for game, game_rows in by_game.items()
        }
        game_chars = {
            game: sum(item["summary_chars"] for item in game_rows)
            / len(game_rows)
            for game, game_rows in by_game.items()
        }
        return {
            "mean_fact_recall": sum(row["fact_recall"] for row in rows)
            / len(rows),
            "mean_field_coverage_rate": sum(
                row["field_coverage_rate"] for row in rows
            )
            / len(rows),
            "mean_summary_chars": sum(row["summary_chars"] for row in rows)
            / len(rows),
            "mean_completion_tokens": sum(
                row["completion_tokens"] for row in rows
            )
            / len(rows),
            "mean_label_coverage_rate": sum(
                row["label_coverage_rate"] for row in rows
            )
            / len(rows),
            "char_budget_pass_rate": sum(
                row["char_budget_pass"] for row in rows
            )
            / len(rows),
            "board_dump_case_rate": sum(
                row["board_dump_lines"] > 0 for row in rows
            )
            / len(rows),
            "mean_nonempty_line_count": sum(
                row["nonempty_line_count"] for row in rows
            )
            / len(rows),
            "game_macro_fact_recall": sum(game_fact.values())
            / len(game_fact),
            "game_macro_field_coverage_rate": sum(game_field.values())
            / len(game_field),
            "game_macro_summary_chars": sum(game_chars.values())
            / len(game_chars),
            "worst_game_fact_recall": min(game_fact.values()),
            "game_count": len(by_game),
            "game_metrics": {
                game: {
                    "cases": len(by_game[game]),
                    "mean_fact_recall": game_fact[game],
                    "mean_field_coverage_rate": game_field[game],
                    "mean_summary_chars": game_chars[game],
                }
                for game in sorted(by_game)
            },
            "rows": rows,
        }
    aggregates = {
        name: aggregate(rows) for name, rows in results.items()
    }
    generic = aggregates.get("generic")

    def paired_game_deltas(
        left: str,
        right: str,
        metric: str,
    ) -> list[float]:
        right_rows = {
            row["case_id"]: row for row in results[right]
        }
        by_game: dict[str, list[float]] = defaultdict(list)
        for row in results[left]:
            other = right_rows[row["case_id"]]
            by_game[row["game"]].append(
                float(row[metric]) - float(other[metric])
            )
        return [
            sum(values) / len(values)
            for _, values in sorted(by_game.items())
        ]

    def clustered_interval(values: list[float]) -> list[float]:
        rng = random.Random(20261029)
        means = []
        for _ in range(5_000):
            sample = [values[rng.randrange(len(values))] for _ in values]
            means.append(sum(sample) / len(sample))
        means.sort()
        return [means[124], means[4_874]]

    deltas = {}
    if generic is not None:
        deltas = {
            name: {
            "mean_fact_recall": (
                aggregate_row["mean_fact_recall"]
                - generic["mean_fact_recall"]
            ),
            "mean_field_coverage_rate": (
                aggregate_row["mean_field_coverage_rate"]
                - generic["mean_field_coverage_rate"]
            ),
            "mean_summary_chars_ratio": (
                aggregate_row["mean_summary_chars"]
                / generic["mean_summary_chars"]
            ),
            "game_macro_fact_recall": (
                aggregate_row["game_macro_fact_recall"]
                - generic["game_macro_fact_recall"]
            ),
            "game_macro_field_coverage_rate": (
                aggregate_row["game_macro_field_coverage_rate"]
                - generic["game_macro_field_coverage_rate"]
            ),
            "fact_recall_cluster_bootstrap_95": clustered_interval(
                paired_game_deltas(name, "generic", "fact_recall")
            ),
            "field_coverage_cluster_bootstrap_95": clustered_interval(
                paired_game_deltas(
                    name,
                    "generic",
                    "field_coverage_rate",
                )
            ),
            }
            for name, aggregate_row in aggregates.items()
            if name != "generic"
        }
    pairwise = {}
    if "compact" in aggregates and "handoff" in aggregates:
        pairwise["handoff_minus_compact"] = {
            "mean_fact_recall": (
                aggregates["handoff"]["mean_fact_recall"]
                - aggregates["compact"]["mean_fact_recall"]
            ),
            "mean_field_coverage_rate": (
                aggregates["handoff"]["mean_field_coverage_rate"]
                - aggregates["compact"]["mean_field_coverage_rate"]
            ),
            "mean_summary_chars_ratio": (
                aggregates["handoff"]["mean_summary_chars"]
                / aggregates["compact"]["mean_summary_chars"]
            ),
            "game_macro_fact_recall": (
                aggregates["handoff"]["game_macro_fact_recall"]
                - aggregates["compact"]["game_macro_fact_recall"]
            ),
            "game_macro_field_coverage_rate": (
                aggregates["handoff"]["game_macro_field_coverage_rate"]
                - aggregates["compact"][
                    "game_macro_field_coverage_rate"
                ]
            ),
            "fact_recall_cluster_bootstrap_95": clustered_interval(
                paired_game_deltas(
                    "handoff",
                    "compact",
                    "fact_recall",
                )
            ),
            "field_coverage_cluster_bootstrap_95": clustered_interval(
                paired_game_deltas(
                    "handoff",
                    "compact",
                    "field_coverage_rate",
                )
            ),
            "game_count": len(
                paired_game_deltas(
                    "handoff",
                    "compact",
                    "fact_recall",
                )
            ),
        }
    return {
        "schema_version": 1,
        "model_dir": str(model_dir.resolve()),
        "max_new_tokens": max_new_tokens,
        "cases": len(resolved_cases),
        "games": len(
            {
                str(case.get("game") or case["id"].split("_", 1)[0])
                for case in resolved_cases
            }
        ),
        "prompts": list(selected_names),
        "elapsed_seconds": round(time.monotonic() - started, 3),
        **aggregates,
        "delta": deltas,
        "pairwise": pairwise,
        "claim_boundary": (
            "Small local Qwen3-1.7B surrogate only. This evaluates summary "
            "field and exact-fact retention on recorded and controlled "
            "histories; it is not a production-model or hidden-score result."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--cases", type=Path)
    parser.add_argument(
        "--prompts",
        default="generic,structured,compact,handoff",
        help="comma-separated prompt names",
    )
    parser.add_argument("--max-new-tokens", type=int, default=384)
    args = parser.parse_args()
    cases = load_cases(args.cases) if args.cases else list(CASES)
    prompt_names = tuple(
        name.strip() for name in args.prompts.split(",") if name.strip()
    )
    report = evaluate(
        args.model_dir,
        max_new_tokens=args.max_new_tokens,
        cases=cases,
        prompt_names=prompt_names,
    )
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
