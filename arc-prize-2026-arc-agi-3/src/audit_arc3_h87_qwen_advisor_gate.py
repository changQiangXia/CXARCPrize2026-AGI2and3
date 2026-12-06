"""Retrospectively map and gate H87 Qwen-advisor decisions."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN = ROOT / "remote_outputs" / "arc3_h87_qwen_advisor_v7"
DEFAULT_MODEL = (
    ROOT
    / "models"
    / "arc3_qwen3_1_7b_action_advisor_final_merged"
)
DEFAULT_JSON = ROOT / "research" / "ARC3_H87_QWEN_ADVISOR_GATE_20261031.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_H87_QWEN_ADVISOR_GATE_20261031.md"


def _effect(before: dict[str, Any], after: dict[str, Any]) -> str:
    if after.get("run_complete") or after.get("done"):
        return "run_complete"
    if after.get("level_completed"):
        return "level_completed"
    if after.get("game_over"):
        return "game_over"
    if str(after.get("action_display") or "").upper() == "RESET":
        return "reset"
    if after.get("board_changed") is False:
        return "noop"
    return "gameplay_change"


def _entry(row: dict[str, Any]) -> SimpleNamespace:
    return SimpleNamespace(
        frame=SimpleNamespace(
            ascii=row.get("board_ascii"),
            level=row.get("level"),
        ),
        result=SimpleNamespace(
            board_changed=row.get("board_changed"),
            gameplay_changed=row.get("gameplay_changed"),
            level_completed=row.get("level_completed"),
            game_over=row.get("game_over"),
            run_complete=row.get("run_complete"),
        ),
        action=str(row.get("action_display") or "").upper(),
    )


def _candidate_rows(run_dir: Path) -> list[dict[str, Any]]:
    rows = []
    for path in sorted((run_dir / "artifacts").glob("*_events.jsonl")):
        actions = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
            and json.loads(line).get("type") == "action"
        ]
        game = path.name[:4]
        for action_index, current in enumerate(actions):
            if action_index < 3:
                continue
            entries = actions[: action_index + 1]
            window = entries[-9:]
            evidence = []
            last_effect = ""
            for index in range(1, len(window)):
                action = str(
                    window[index].get("action_display") or ""
                ).upper()
                effect = _effect(window[index - 1], window[index])
                evidence.append(f"{action}={effect}")
                last_effect = effect
            current_board = str(current.get("board_ascii") or "")
            prior_boards = [
                str(item.get("board_ascii") or "")
                for item in entries[:-1][-16:]
            ]
            rows.append(
                {
                    "game": game,
                    "action_index": action_index,
                    "level": current.get("level"),
                    "last_action": str(
                        current.get("action_display") or ""
                    ).upper(),
                    "last_effect": last_effect,
                    "visual_repeat": bool(current_board)
                    and current_board in prior_boards,
                    "evidence": evidence,
                    "current": current,
                    "entries": entries,
                    "next_batch_actions": _next_batch_actions(
                        actions,
                        action_index,
                    ),
                }
            )
    return rows


def _next_batch_actions(
    actions: list[dict[str, Any]],
    action_index: int,
) -> list[str]:
    current_step = actions[action_index].get("analysis_step")
    output = []
    next_step = None
    for row in actions[action_index + 1 :]:
        step = row.get("analysis_step")
        if step == current_step:
            continue
        if next_step is None:
            next_step = step
        if step != next_step:
            break
        output.append(str(row.get("action_display") or "").upper())
    return output


def _valid_controls(game: str) -> list[str]:
    if game == "sb26":
        return ["SPACE"]
    return ["UP", "DOWN", "LEFT", "RIGHT"]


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
    ).to("cuda").eval()
    return tokenizer, model, torch


def _infer(
    *,
    current: dict[str, Any],
    entries: list[dict[str, Any]],
    valid_actions: list[str],
    tokenizer: Any,
    model: Any,
    torch: Any,
) -> tuple[str, float]:
    from src.arc3_qwen_action_advisor import _parse_action, _render_prompt

    prompt = _render_prompt(
        SimpleNamespace(
            ascii=current.get("board_ascii"),
            level=current.get("level"),
        ),
        [_entry(row) for row in entries],
        valid_actions,
    )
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
        max_length=4096,
    ).to("cuda")
    with torch.inference_mode():
        generation = model.generate(
            **inputs,
            max_new_tokens=8,
            do_sample=False,
            pad_token_id=tokenizer.pad_token_id,
            eos_token_id=tokenizer.eos_token_id,
            use_cache=True,
            return_dict_in_generate=True,
            output_scores=True,
        )
    width = inputs["input_ids"].shape[1]
    text = tokenizer.decode(
        generation.sequences[0, width:],
        skip_special_tokens=True,
    )
    action = _parse_action(text, valid_actions)
    margin = 0.0
    if generation.scores:
        token_ids = []
        for candidate in valid_actions:
            encoded = tokenizer.encode(
                candidate,
                add_special_tokens=False,
            )
            if len(encoded) == 1:
                token_ids.append(int(encoded[0]))
        if len(token_ids) >= 2:
            probabilities = torch.softmax(
                generation.scores[0][0, token_ids].float(),
                dim=-1,
            )
            ordered = sorted(probabilities.tolist(), reverse=True)
            margin = float(ordered[0] - ordered[1])
    return action, margin


def audit(
    run_dir: Path = DEFAULT_RUN,
    model_dir: Path = DEFAULT_MODEL,
) -> dict[str, Any]:
    artifacts = [
        json.loads(line)
        for line in (
            run_dir / "qwen_action_advisor" / "artifacts.jsonl"
        ).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    candidates = _candidate_rows(run_dir)
    matches = []
    unmatched = []
    for artifact_index, artifact in enumerate(artifacts):
        found = [
            candidate
            for candidate in candidates
            if candidate["level"] == artifact.get("level")
            and candidate["last_action"] == artifact.get("last_action")
            and candidate["last_effect"] == artifact.get("last_effect")
            and candidate["visual_repeat"]
            == bool(artifact.get("visual_repeat"))
            and candidate["evidence"] == artifact.get("evidence")
        ]
        if len(found) == 1:
            matches.append(
                {
                    "artifact_index": artifact_index,
                    "artifact": artifact,
                    "candidate": found[0],
                }
            )
        else:
            unmatched.append(
                {
                    "artifact_index": artifact_index,
                    "artifact": artifact,
                    "match_count": len(found),
                }
            )

    tokenizer, model, torch = _load_model(model_dir)
    for match in matches:
        if match["artifact"].get("status") != "accepted":
            continue
        candidate = match["candidate"]
        valid = _valid_controls(candidate["game"])
        action, margin = _infer(
            current=candidate["current"],
            entries=candidate["entries"],
            valid_actions=valid,
            tokenizer=tokenizer,
            model=model,
            torch=torch,
        )
        evidence_effects: dict[str, set[str]] = {}
        for item in candidate["evidence"]:
            name, separator, effect = item.partition("=")
            if separator:
                evidence_effects.setdefault(name, set()).add(effect)
        match["reproduced_action"] = action
        match["margin"] = margin
        match["single_control"] = len(valid) == 1
        match["prior_effects"] = sorted(
            evidence_effects.get(action, set())
        )
        match["evidence_blocked"] = bool(
            evidence_effects.get(action, set())
            & {"noop", "game_over"}
        )
        match["followed_next_batch"] = (
            str(match["artifact"].get("action") or "").upper()
            in candidate["next_batch_actions"]
        )

    accepted = [
        match for match in matches
        if match["artifact"].get("status") == "accepted"
    ]
    threshold_rows = []
    for threshold in (0.0, 0.025, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5):
        kept = [
            match for match in accepted
            if match["single_control"] or match["margin"] >= threshold
        ]
        kept = [
            match for match in kept
            if not match["evidence_blocked"]
        ]
        threshold_rows.append(
            {
                "margin_threshold": threshold,
                "kept_matched_accepted": len(kept),
                "kept_tu93": sum(
                    match["candidate"]["game"] == "tu93"
                    for match in kept
                ),
                "kept_sb26": sum(
                    match["candidate"]["game"] == "sb26"
                    for match in kept
                ),
                        "kept_sc25": sum(
                    match["candidate"]["game"] == "sc25"
                            for match in kept
                        ),
                        "kept_followed_next_batch": sum(
                            match.get("followed_next_batch") is True
                            for match in kept
                        ),
                    }
                )
    return {
        "schema_version": 1,
        "run_dir": str(run_dir),
        "artifacts": len(artifacts),
        "exact_matched": len(matches),
        "unmatched": unmatched,
        "accepted_exact_matched": len(accepted),
        "accepted_by_game": {
            game: sum(
                match["candidate"]["game"] == game
                for match in accepted
            )
            for game in sorted(
                {match["candidate"]["game"] for match in accepted}
            )
        },
        "accepted_rows": [
            {
                "artifact_index": match["artifact_index"],
                "game": match["candidate"]["game"],
                "action_index": match["candidate"]["action_index"],
                "level": match["candidate"]["level"],
                "action": match["artifact"].get("action"),
                "reproduced_action": match.get("reproduced_action"),
                "margin": match.get("margin"),
                "single_control": match.get("single_control"),
                "prior_effects": match.get("prior_effects"),
                "evidence_blocked": match.get("evidence_blocked"),
                "next_batch_actions": match["candidate"][
                    "next_batch_actions"
                ],
                "followed_next_batch": match.get(
                    "followed_next_batch"
                ),
            }
            for match in accepted
        ],
        "thresholds": threshold_rows,
        "claim_boundary": (
            "Retrospective mapping of H87 v7 advisor decisions. Margin and "
            "evidence-gate counts are diagnostic only; removing an injection "
            "does not establish the counterfactual game score."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 H87 Qwen Advisor Gate Audit",
        "",
        f"- Artifacts: `{report['artifacts']}`",
        f"- Exact state matches: `{report['exact_matched']}`",
        f"- Exact accepted matches: `{report['accepted_exact_matched']}`",
        f"- Unmatched artifacts: `{len(report['unmatched'])}`",
        "",
        "## Accepted decisions",
        "",
        "| Artifact | Game | Index | Level | Action | Margin | Evidence blocked | Followed |",
        "|---:|---|---:|---:|---|---:|---|---|",
    ]
    for row in report["accepted_rows"]:
        lines.append(
            f"| {row['artifact_index']} | `{row['game']}` | "
            f"{row['action_index']} | {row['level']} | "
            f"`{row['action']}` | "
            f"{float(row['margin'] or 0):.4f} | "
            f"{str(bool(row['evidence_blocked'])).lower()} | "
            f"{str(bool(row['followed_next_batch'])).lower()} |"
        )
    lines.extend(
        [
            "",
            "## Gate curve",
            "",
            "| Margin | Kept mapped accepts | Followed next batch | tu93 | sb26 | sc25 |",
            "|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in report["thresholds"]:
        lines.append(
            f"| {row['margin_threshold']:.3f} | "
            f"{row['kept_matched_accepted']} | "
            f"{row['kept_followed_next_batch']} | "
            f"{row['kept_tu93']} | {row['kept_sb26']} | "
            f"{row['kept_sc25']} |"
        )
    lines.extend(
        [
            "",
            "The dangerous tu93 recommendations either had low first-token "
            "margin or proposed an action already observed to cause "
            "`game_over` in the same evidence window. Single-control games "
            "are treated as confidence-neutral because a margin cannot be "
            "computed from one candidate.",
            "",
        ]
    )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = audit(args.run_dir, args.model_dir)
    args.output_json.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.output_markdown.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "exact_matched": report["exact_matched"],
                "accepted": report["accepted_exact_matched"],
                "thresholds": report["thresholds"],
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
