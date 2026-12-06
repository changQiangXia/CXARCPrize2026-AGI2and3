"""Matched Qwen prompt-variant audit for the ARC3 tree prior.

All arms reuse the same records, checkpoint, parser, greedy settings, and
production non-SPACE reorder. Only the placement or strength of the top-two
advice changes.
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

from src.eval_arc3_tree_prompt_proxy_qwen import (
    DEFAULT_DATASET,
    DEFAULT_MODEL,
    DEFAULT_OOF,
    _parse_action,
    _records,
    _treatment_prompt,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_TREE_PROMPT_VARIANTS_QWEN_20261031.json"
)
MARKER = "Return only JSON:"
BASE_SYSTEM = (
    "You are a precise ARC-AGI-3 action selector. "
    "Return only the requested JSON object."
)
ARMS = (
    "base",
    "soft_reordered",
    "explicit_choice",
    "json_enum",
    "system_prior",
    "system_narrow",
    "system_effect",
    "system_effect_narrow",
    "system_effect_unordered",
    "system_effect_scored",
    "system_effect_short",
    "system_effect_short_margin_020",
    "system_effect_short_margin_025",
    "system_effect_short_margin_030",
    "system_effect_tiered",
    "system_effect_top1",
    "system_effect_margin_015",
    "system_effect_margin_020",
    "system_unordered",
    "system_highmargin_010",
    "system_highmargin_015",
    "reverse_diagnostic",
)


def _safe_top2_reordered(
    record: dict[str, Any],
    oof_row: dict[str, Any],
) -> list[str]:
    last = (
        str(record["recent_actions"][-1]).upper()
        if record.get("recent_actions")
        else ""
    )
    probabilities = oof_row["probabilities"]
    ranked = sorted(
        record["valid_actions"],
        key=lambda action: (
            -float(probabilities[action]),
            record["valid_actions"].index(action),
        ),
    )
    safe = [action for action in ranked if action != last][:2]
    if (
        len(safe) == 2
        and safe[0] == "SPACE"
        and safe[1] != "SPACE"
    ):
        safe = [safe[1], safe[0]]
    return safe


def _safe_margin(
    oof_row: dict[str, Any],
    safe_actions: list[str],
) -> float:
    if len(safe_actions) != 2:
        return 0.0
    probabilities = oof_row["probabilities"]
    return float(
        probabilities[safe_actions[0]]
        - probabilities[safe_actions[1]]
    )


def _insert_before_output(prompt: str, text: str) -> str:
    if prompt.count(MARKER) != 1:
        raise ValueError("prompt output instruction changed")
    return prompt.replace(MARKER, text + "\n\n" + MARKER, 1)


def _explicit_prompt(prompt: str, actions: list[str]) -> str:
    first, second = actions
    return _insert_before_output(
        prompt,
        (
            f"Private candidate set: {first}, {second}. "
            "Select exactly one of these two unless direct observed evidence "
            "proves both are ineffective."
        ),
    )


def _enum_prompt(prompt: str, actions: list[str]) -> str:
    first, second = actions
    advice = (
        f"Private candidate set: {first}, {second}. "
        "The response enum is restricted to this candidate set."
    )
    prefix, separator, suffix = prompt.rpartition(MARKER)
    if not separator:
        raise ValueError("prompt output instruction changed")
    del suffix
    return (
        prefix
        + advice
        + "\n\n"
        + MARKER
        + f' {{"action":"{first}|{second}"}}'
    )


def _reverse_prompt(prompt: str, actions: list[str]) -> str:
    return _treatment_prompt(prompt, list(reversed(actions)))


def build_prompt_arms(
    record: dict[str, Any],
    actions: list[str],
    margin: float = 1.0,
    effect_probabilities: tuple[float, float] | None = None,
) -> tuple[dict[str, str], dict[str, str]]:
    prompt = record["prompt"]
    if len(actions) != 2:
        raise ValueError("tree prior needs exactly two actions")
    first, second = actions
    user_prompts = {
        "base": prompt,
        "soft_reordered": _treatment_prompt(prompt, actions),
        "explicit_choice": _explicit_prompt(prompt, actions),
        "json_enum": _enum_prompt(prompt, actions),
        "system_prior": prompt,
        "reverse_diagnostic": _reverse_prompt(prompt, actions),
    }
    for arm in (
        "system_narrow",
        "system_effect",
        "system_effect_narrow",
        "system_effect_unordered",
        "system_effect_scored",
        "system_effect_short",
        "system_effect_short_margin_020",
        "system_effect_short_margin_025",
        "system_effect_short_margin_030",
        "system_effect_tiered",
        "system_effect_top1",
        "system_effect_margin_015",
        "system_effect_margin_020",
        "system_unordered",
        "system_highmargin_010",
        "system_highmargin_015",
    ):
        user_prompts[arm] = prompt
    system_prompts = {
        arm: BASE_SYSTEM for arm in ARMS
    }
    system_prompts["system_prior"] = (
        BASE_SYSTEM
        + f" A private runtime prior ranks {first}, then {second}. "
        "Default to one of these two unless direct observed evidence proves "
        "both are ineffective."
    )
    system_prompts["system_narrow"] = (
        BASE_SYSTEM
        + " On a confirmed no-visible-change turn, avoid repeating the "
        f"previous action without new evidence. Test {first} or {second} "
        "unless direct observed evidence rules both out."
    )
    system_prompts["system_effect"] = (
        BASE_SYSTEM
        + " A read-only immediate-effect model predicts that "
        f"{first} and {second} are the two most likely board-changing "
        "actions. If no direct observation contradicts them, test one before "
        "repeating a no-op action."
    )
    system_prompts["system_effect_narrow"] = (
        BASE_SYSTEM
        + " When the preceding action produced no visible change, do not "
        f"repeat it without new evidence. The immediate-effect model ranks "
        f"{first}, then {second}. Test one unless direct observed evidence "
        "rules both out."
    )
    system_prompts["system_effect_unordered"] = (
        BASE_SYSTEM
        + " On a confirmed no-visible-change turn, the read-only "
        f"immediate-effect candidate set is {{{first}, {second}}}. At least "
        "one is likely to change the board; test one from this set without "
        "assuming order."
    )
    if effect_probabilities is None:
        effect_probabilities = (0.0, 0.0)
    probability_text = (
        f"{first}={effect_probabilities[0]:.2f}, "
        f"{second}={effect_probabilities[1]:.2f}"
    )
    system_prompts["system_effect_scored"] = (
        BASE_SYSTEM
        + " A read-only immediate-effect model estimates the probability of "
        f"an observable change as {probability_text}. On a stalled turn, "
        "prefer the higher candidate unless direct observed evidence rules "
        "both out, and do not repeat the no-op action."
    )
    system_prompts["system_effect_short"] = (
        BASE_SYSTEM
        + f" Previous action caused no visible change. Highest "
        f"immediate-effect candidates: {first}, {second}. Test one before "
        "repeating that no-op."
    )
    short_effect = system_prompts["system_effect_short"]
    system_prompts["system_effect_short_margin_020"] = (
        short_effect if margin >= 0.20 else BASE_SYSTEM
    )
    system_prompts["system_effect_short_margin_025"] = (
        short_effect if margin >= 0.25 else BASE_SYSTEM
    )
    system_prompts["system_effect_short_margin_030"] = (
        short_effect if margin >= 0.30 else BASE_SYSTEM
    )
    system_prompts["system_effect_tiered"] = (
        short_effect if margin >= 0.20 else system_prompts["system_effect"]
    )
    system_prompts["system_effect_top1"] = (
        BASE_SYSTEM
        + " The immediate-effect model predicts "
        f"{first} is most likely to change the board and {second} is second. "
        "After a confirmed no-op, choose "
        f"{first} unless direct observed evidence contradicts it."
    )
    system_effect = system_prompts["system_effect"]
    system_prompts["system_effect_margin_015"] = (
        system_effect if margin >= 0.15 else BASE_SYSTEM
    )
    system_prompts["system_effect_margin_020"] = (
        system_effect if margin >= 0.20 else BASE_SYSTEM
    )
    system_prompts["system_unordered"] = (
        BASE_SYSTEM
        + f" The private candidate set is {{{first}, {second}}}; at least one "
        "is likely to change the board. On a stalled turn choose one from "
        "this set without assuming which is first."
    )
    system_prior = system_prompts["system_prior"]
    system_prompts["system_highmargin_010"] = (
        system_prior if margin >= 0.10 else BASE_SYSTEM
    )
    system_prompts["system_highmargin_015"] = (
        system_prior if margin >= 0.15 else BASE_SYSTEM
    )
    return user_prompts, system_prompts


def paired_game_bootstrap(
    rows: list[dict[str, Any]],
    treatment: str,
    control: str,
    *,
    seed: int = 20261030,
    repeats: int = 10_000,
) -> list[float]:
    by_game: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        by_game[row["game"]].append(
            float(
                row[f"{treatment}_action"] in row["positive_actions"]
            )
            - float(
                row[f"{control}_action"] in row["positive_actions"]
            )
        )
    means = np.asarray(
        [
            statistics.mean(by_game[game])
            for game in sorted(by_game)
        ],
        dtype=float,
    )
    rng = np.random.default_rng(seed)
    sampled = rng.choice(
        means,
        size=(repeats, len(means)),
        replace=True,
    ).mean(axis=1)
    return [
        float(value)
        for value in np.quantile(sampled, [0.025, 0.975])
    ]


def arm_metrics(
    rows: list[dict[str, Any]],
    arm: str,
) -> dict[str, Any]:
    by_game: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_game[row["game"]].append(row)
    per_game = {
        game: {
            "states": len(game_rows),
            "accuracy": statistics.mean(
                row[f"{arm}_action"] in row["positive_actions"]
                for row in game_rows
            ),
            "invalid": sum(
                not row[f"{arm}_action"] for row in game_rows
            ),
            "adherence": statistics.mean(
                row[f"{arm}_action"] in row["advice_actions"]
                for row in game_rows
            ),
        }
        for game, game_rows in sorted(by_game.items())
    }
    return {
        "states": len(rows),
        "games": len(by_game),
        "sample_accuracy": statistics.mean(
            row[f"{arm}_action"] in row["positive_actions"]
            for row in rows
        ),
        "game_macro_accuracy": statistics.mean(
            game["accuracy"] for game in per_game.values()
        ),
        "invalid": sum(not row[f"{arm}_action"] for row in rows),
        "adherence": statistics.mean(
            row[f"{arm}_action"] in row["advice_actions"]
            for row in rows
        ),
        "per_game": per_game,
    }


def comparison(
    rows: list[dict[str, Any]],
    base_metrics: dict[str, Any],
    treatment_metrics: dict[str, Any],
    treatment: str,
) -> dict[str, Any]:
    game_deltas = {
        game: (
            treatment_metrics["per_game"][game]["accuracy"]
            - base_metrics["per_game"][game]["accuracy"]
        )
        for game in base_metrics["per_game"]
    }
    wins = sum(delta > 1e-12 for delta in game_deltas.values())
    losses = sum(delta < -1e-12 for delta in game_deltas.values())
    return {
        "sample_delta": (
            treatment_metrics["sample_accuracy"]
            - base_metrics["sample_accuracy"]
        ),
        "game_macro_delta": (
            treatment_metrics["game_macro_accuracy"]
            - base_metrics["game_macro_accuracy"]
        ),
        "game_deltas": game_deltas,
        "game_wins": wins,
        "game_ties": len(game_deltas) - wins - losses,
        "game_losses": losses,
        "invalid_delta": (
            treatment_metrics["invalid"] - base_metrics["invalid"]
        ),
        "adherence_delta": (
            treatment_metrics["adherence"]
            - base_metrics["adherence"]
        ),
        "game_cluster_bootstrap_95": paired_game_bootstrap(
            rows,
            treatment,
            "base",
        ),
    }


def _batched(items: list[int], size: int):
    for start in range(0, len(items), size):
        yield items[start : start + size]


def generate_arm(
    model,
    tokenizer,
    records: list[dict[str, Any]],
    user_prompts: list[str],
    system_prompts: list[str],
    *,
    arm: str,
    batch_size: int,
    max_new_tokens: int,
) -> list[dict[str, Any]]:
    outputs = []
    batches = (len(records) + batch_size - 1) // batch_size
    started = time.monotonic()
    for batch_number, indices in enumerate(
        _batched(list(range(len(records))), batch_size),
        start=1,
    ):
        texts = []
        for index in indices:
            messages = [
                {"role": "system", "content": system_prompts[index]},
                {"role": "user", "content": user_prompts[index]},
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
            texts.append(rendered)
        encoded = tokenizer(
            texts,
            return_tensors="pt",
            padding=True,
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
        for index, sequence in zip(indices, generated):
            raw = tokenizer.decode(
                sequence[prefix:],
                skip_special_tokens=True,
            ).strip()
            record = records[index]
            outputs.append(
                {
                    "action": _parse_action(
                        raw,
                        record["valid_actions"],
                    ),
                    "raw": raw[:300],
                }
            )
        if (
            batch_number == 1
            or batch_number % 10 == 0
            or batch_number == batches
        ):
            print(
                json.dumps(
                    {
                        "arm": arm,
                        "batch": batch_number,
                        "batches": batches,
                        "elapsed_seconds": round(
                            time.monotonic() - started,
                            2,
                        ),
                    }
                ),
                flush=True,
            )
    return outputs


def run(args: argparse.Namespace) -> dict[str, Any]:
    arms = tuple(args.arms)
    records = []
    seen_record_ids = set()
    datasets = [args.dataset, *args.extra_dataset]
    for dataset in datasets:
        for record in _records(dataset):
            record_id = record["record_id"]
            if record_id in seen_record_ids:
                continue
            seen_record_ids.add(record_id)
            records.append(record)
    if args.require_last_noop:
        records = [
            record
            for record in records
            if record.get("recent_actions")
            and record["recent_actions"][-1]
            in set(record.get("negative_actions") or [])
        ]
    oof = json.loads(args.oof.read_text(encoding="utf-8"))
    oof_rows = {
        row["record_id"]: row for row in oof["oof_rows"]
    }
    records = [
        record
        for record in records
        if record["record_id"] in oof_rows
    ]
    advice = {
        record["record_id"]: _safe_top2_reordered(
            record,
            oof_rows[record["record_id"]],
        )
        for record in records
    }
    margins = {
        record["record_id"]: _safe_margin(
            oof_rows[record["record_id"]],
            advice[record["record_id"]],
        )
        for record in records
    }
    effect_probabilities = {
        record["record_id"]: (
            float(
                oof_rows[record["record_id"]]["probabilities"][
                    advice[record["record_id"]][0]
                ]
            ),
            float(
                oof_rows[record["record_id"]]["probabilities"][
                    advice[record["record_id"]][1]
                ]
            ),
        )
        for record in records
    }
    prompt_arms = {
        record["record_id"]: build_prompt_arms(
            record,
            advice[record["record_id"]],
            margins[record["record_id"]],
            effect_probabilities[record["record_id"]],
        )
        for record in records
    }

    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)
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
    arm_outputs = {}
    for arm in arms:
        arm_outputs[arm] = generate_arm(
            model,
            tokenizer,
            records,
            [
                prompt_arms[record["record_id"]][0][arm]
                for record in records
            ],
            [
                prompt_arms[record["record_id"]][1][arm]
                for record in records
            ],
            arm=arm,
            batch_size=args.batch_size,
            max_new_tokens=args.max_new_tokens,
        )
    elapsed = time.monotonic() - started

    rows = []
    for index, record in enumerate(records):
        row = {
            "record_id": record["record_id"],
            "game": record["game"],
            "positive_actions": record["positive_actions"],
            "valid_actions": record["valid_actions"],
            "advice_actions": advice[record["record_id"]],
            "safe_margin": margins[record["record_id"]],
        }
        for arm in arms:
            row[f"{arm}_action"] = arm_outputs[arm][index]["action"]
            row[f"{arm}_raw"] = arm_outputs[arm][index]["raw"]
            row[f"{arm}_system_prior_present"] = (
                "private runtime prior"
                in prompt_arms[record["record_id"]][1][arm].lower()
            )
        rows.append(row)

    metrics = {
        arm: arm_metrics(rows, arm) for arm in arms
    }
    comparisons = (
        {
            arm: comparison(
                rows,
                metrics["base"],
                metrics[arm],
                arm,
            )
            for arm in arms
            if arm != "base"
        }
        if "base" in metrics
        else {}
    )
    hypothesis_by_arm = {
        "explicit_choice": "H91_explicit_choice",
        "json_enum": "H92_json_enum",
        "system_prior": "H93_system_prior",
        "system_narrow": "H94_system_narrow",
        "system_effect": "H95_system_effect",
        "system_effect_narrow": "H99_system_effect_narrow",
        "system_effect_unordered": "H100_system_effect_unordered",
        "system_effect_scored": "H101_system_effect_scored",
        "system_effect_short": "H102_system_effect_short",
        "system_effect_short_margin_020": (
            "H106_system_effect_short_margin_020"
        ),
        "system_effect_short_margin_025": (
            "H107_system_effect_short_margin_025"
        ),
        "system_effect_short_margin_030": (
            "H108_system_effect_short_margin_030"
        ),
        "system_effect_tiered": "H109_system_effect_tiered",
        "system_effect_top1": "H103_system_effect_top1",
        "system_effect_margin_015": "H104_system_effect_margin_015",
        "system_effect_margin_020": "H105_system_effect_margin_020",
        "system_unordered": "H96_system_unordered",
        "system_highmargin_010": "H97_system_highmargin_010",
        "system_highmargin_015": "H98_system_highmargin_015",
    }
    decisions = {}
    for arm, hypothesis in hypothesis_by_arm.items():
        if arm not in arms:
            continue
        if arm not in comparisons:
            continue
        result = comparisons[arm]
        support = (
            result["game_macro_delta"] >= 0.05
            and result["game_wins"] >= 4
            and result["game_losses"] <= 1
            and result["invalid_delta"] <= 0
            and result["adherence_delta"] > 0
        )
        decisions[arm] = {
            "hypothesis": hypothesis,
            "decision": "support" if support else "reject",
        }

    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(args.dataset.resolve()),
        "extra_datasets": [
            str(path.resolve()) for path in args.extra_dataset
        ],
        "require_last_noop": args.require_last_noop,
        "oof": str(args.oof.resolve()),
        "model": str(args.model.resolve()),
        "configuration": {
            "seed": args.seed,
            "batch_size": args.batch_size,
            "max_new_tokens": args.max_new_tokens,
            "decode": "greedy",
            "advice_order": (
                "production top-two after non-SPACE second reorder"
            ),
            "arms": list(arms),
            "elapsed_seconds": round(elapsed, 3),
            "generations": len(records) * len(arms),
        },
        "metrics": metrics,
        "comparisons_vs_base": comparisons,
        "decisions": decisions,
        "rows": rows,
        "claim_boundary": (
            "Qwen3-1.7B prompt-adherence proxy only. "
            "It is not the production Flash-Next model and does not "
            "measure complete-game score."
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
    parser.add_argument(
        "--extra-dataset",
        type=Path,
        nargs="*",
        default=[],
    )
    parser.add_argument("--require-last-noop", action="store_true")
    parser.add_argument("--oof", type=Path, default=DEFAULT_OOF)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--seed", type=int, default=20261030)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--max-new-tokens", type=int, default=24)
    parser.add_argument(
        "--arms",
        nargs="+",
        choices=ARMS,
        default=list(ARMS),
    )
    args = parser.parse_args()
    for name in ("dataset", "oof", "model", "output"):
        setattr(args, name, getattr(args, name).expanduser().resolve())
    args.extra_dataset = [
        path.expanduser().resolve() for path in args.extra_dataset
    ]
    report = run(args)
    print(
        json.dumps(
            {
                "runtime": report["configuration"],
                "metrics": {
                    arm: {
                        key: report["metrics"][arm][key]
                        for key in (
                            "sample_accuracy",
                            "game_macro_accuracy",
                            "invalid",
                            "adherence",
                        )
                    }
                    for arm in report["configuration"]["arms"]
                },
                "comparisons": report["comparisons_vs_base"],
                "decisions": report["decisions"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
