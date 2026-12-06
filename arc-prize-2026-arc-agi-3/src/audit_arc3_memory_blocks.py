"""Audit rendered solved-level-memory blocks from saved request prompts."""

from __future__ import annotations

import argparse
import json
import re
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.arc3_epistemic_controller import EpistemicConfig, render_prompt


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN_DIR = ROOT / "remote_outputs" / "memory_candidate_dev_v3_retry"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_MEMORY_TOKEN_AUDIT.json"
BLOCK_RE = re.compile(
    r"=== SOLVED LEVELS.*?===\n(.*?)=== END SOLVED LEVELS ===",
    re.DOTALL,
)
LEVEL_RE = re.compile(r"^Level \d+ - cleared after \d+ actions\.$", re.MULTILINE)
LEVEL_RECORD_RE = re.compile(
    r"^Level (\d+) - cleared after (\d+) actions\.\n"
    r"(.*?)(?=^Level \d+ - cleared|^Reuse these|\Z)",
    re.MULTILINE | re.DOTALL,
)
RULE_RE = re.compile(
    r"^  Your rule:\s*(.*?)(?=^  Last actions before it cleared:)",
    re.MULTILINE | re.DOTALL,
)
ACTION_TAIL_RE = re.compile(
    r"^  Last actions before it cleared[^:]*:\s*(.*?)"
    r"(?=^  Your reasoning in the turn that cleared it:)",
    re.MULTILINE | re.DOTALL,
)
REASONING_RE = re.compile(
    r"^  Your reasoning in the turn that cleared it:\s*(.*?)"
    r"(?=^Reuse these|\Z)",
    re.MULTILINE | re.DOTALL,
)
RULE_BLOCK_RE = re.compile(
    r"^  Your rule:\s*.*?"
    r"(?=^  Last actions before it cleared:|"
    r"^  Your reasoning in the turn that cleared it:|"
    r"^Level \d+ - cleared|^Reuse these|\Z)",
    re.MULTILINE | re.DOTALL,
)
ACTION_TAIL_BLOCK_RE = re.compile(
    r"^  Last actions before it cleared[^:]*:\s*.*?"
    r"(?=^  Your reasoning in the turn that cleared it:|"
    r"^Level \d+ - cleared|^Reuse these|\Z)",
    re.MULTILINE | re.DOTALL,
)
REASONING_BLOCK_RE = re.compile(
    r"^  Your reasoning in the turn that cleared it:\s*.*?"
    r"(?=^Level \d+ - cleared|^Reuse these|\Z)",
    re.MULTILINE | re.DOTALL,
)
REASONING_LABEL = "  Your reasoning in the turn that cleared it: "


def audit_prompt(prompt: str) -> dict[str, Any]:
    blocks = [match.group(1) for match in BLOCK_RE.finditer(prompt)]
    rule_chars = []
    action_tail_chars = []
    reasoning_chars = []
    for block in blocks:
        for record in LEVEL_RECORD_RE.finditer(block):
            body = record.group(3)
            rule = RULE_RE.search(body)
            action_tail = ACTION_TAIL_RE.search(body)
            reasoning = REASONING_RE.search(body)
            rule_chars.append(len(rule.group(1).strip()) if rule else 0)
            action_tail_chars.append(
                len(action_tail.group(1).strip()) if action_tail else 0
            )
            reasoning_chars.append(
                len(reasoning.group(1).strip()) if reasoning else 0
            )
    return {
        "blocks": len(blocks),
        "unique_blocks": len(set(blocks)),
        "levels": sum(len(LEVEL_RE.findall(block)) for block in blocks),
        "action_tails": sum(bool(value) for value in action_tail_chars),
        "reasoning_tails": sum(bool(value) for value in reasoning_chars),
        "rule_chars": sum(rule_chars),
        "action_tail_chars": sum(action_tail_chars),
        "reasoning_chars": sum(reasoning_chars),
        "char_lengths": [len(block) for block in blocks],
    }


def strip_component(block: str, pattern: re.Pattern[str]) -> str:
    """Remove one rendered memory component from every level record."""

    return pattern.sub("", block)


def truncate_reasoning(block: str, max_chars: int) -> str:
    """Keep only the final ``max_chars`` of each rendered reasoning tail."""

    def replace(match: re.Match[str]) -> str:
        if max_chars <= 0:
            return ""
        rendered = match.group(0).strip()
        body = rendered[len(REASONING_LABEL):].strip()
        if not body:
            return ""
        return REASONING_LABEL + body[-max_chars:].strip() + "\n"

    return REASONING_BLOCK_RE.sub(replace, block)


def memory_variants(blocks: list[str]) -> dict[str, list[str]]:
    """Return static prompt variants for memory-factor ablations.

    M4 retrieves reasoning on demand, so its static prompt is intentionally the
    same as M3. The two variants differ only at tool-call time and cannot be
    distinguished by a prompt-only audit.
    """

    variants: dict[str, list[str]] = {
        "M0_off": [],
        "M1_action_tail_only": [],
        "M2_rule_only": [],
        "M3_action_tail_plus_rule": [],
        "M4_reasoning_on_demand_static": [],
        "R100_reasoning_suffix": [],
        "R200_reasoning_suffix": [],
    }
    for block in blocks:
        no_reasoning = strip_component(block, REASONING_BLOCK_RE)
        variants["M1_action_tail_only"].append(
            strip_component(no_reasoning, RULE_BLOCK_RE)
        )
        variants["M2_rule_only"].append(
            strip_component(no_reasoning, ACTION_TAIL_BLOCK_RE)
        )
        variants["M3_action_tail_plus_rule"].append(no_reasoning)
        variants["M4_reasoning_on_demand_static"].append(no_reasoning)
        variants["R100_reasoning_suffix"].append(
            truncate_reasoning(block, 100)
        )
        variants["R200_reasoning_suffix"].append(
            truncate_reasoning(block, 200)
        )
    return variants


def summarize_variant(
    blocks: list[str],
    baseline_mean_chars: float,
) -> dict[str, Any]:
    lengths = [len(block) for block in blocks]
    mean_chars = statistics.mean(lengths) if lengths else 0.0
    return {
        "rendered_blocks": len(blocks),
        "unique_blocks": len(set(blocks)),
        "min_chars": min(lengths, default=0),
        "median_chars": statistics.median(lengths) if lengths else 0.0,
        "mean_chars": mean_chars,
        "max_chars": max(lengths, default=0),
        "estimated_max_tokens_chars_div_4": max(lengths, default=0) / 4.0,
        "mean_reduction_vs_original": (
            1.0 - mean_chars / baseline_mean_chars
            if baseline_mean_chars
            else 0.0
        ),
    }


def build(run_dir: Path = DEFAULT_RUN_DIR) -> dict[str, Any]:
    prompt_dir = run_dir / "prompts"
    per_game = []
    all_blocks = []
    component_totals = {
        "rule_chars": 0,
        "action_tail_chars": 0,
        "reasoning_chars": 0,
    }
    for path in sorted(prompt_dir.glob("*_p0.log")):
        text = path.read_text(encoding="utf-8", errors="replace")
        result = audit_prompt(text)
        lengths = result.pop("char_lengths")
        process_blocks = BLOCK_RE.findall(text)
        all_blocks.extend(process_blocks)
        for key in component_totals:
            component_totals[key] += int(result[key])
        per_game.append(
            {
                "game": path.name.split("-", 1)[0],
                **result,
                "min_chars": min(lengths, default=0),
                "median_chars": statistics.median(lengths) if lengths else 0.0,
                "max_chars": max(lengths, default=0),
                "estimated_tokens_chars_div_4": max(lengths, default=0) / 4.0,
            }
        )
    lengths = [len(block) for block in all_blocks]
    baseline_mean_chars = statistics.mean(lengths) if lengths else 0.0
    variants = memory_variants(all_blocks)
    component_total = sum(component_totals.values())
    lean_prompt = render_prompt(
        EpistemicConfig(effect_model=False, click_model=False)
    )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "run_dir": str(run_dir),
        "games": len(per_game),
        "rendered_blocks": len(all_blocks),
        "unique_blocks": len(set(all_blocks)),
        "duplicate_renders": len(all_blocks) - len(set(all_blocks)),
        "levels_rendered_in_blocks": sum(
            row["levels"] for row in per_game
        ),
        "min_chars": min(lengths, default=0),
        "median_chars": statistics.median(lengths) if lengths else 0.0,
        "mean_chars": baseline_mean_chars,
        "max_chars": max(lengths, default=0),
        "component_chars": component_totals,
        "component_shares": {
            key: (
                value / component_total if component_total else 0.0
            )
            for key, value in component_totals.items()
        },
        "estimated_max_tokens_chars_div_4": max(lengths, default=0) / 4.0,
        "lean_epistemic_prompt_chars": len(lean_prompt),
        "max_memory_to_lean_prompt_ratio": (
            max(lengths, default=0) / max(1, len(lean_prompt))
        ),
        "static_variants": {
            name: summarize_variant(blocks, baseline_mean_chars)
            for name, blocks in variants.items()
        },
        "per_game": per_game,
        "claim_boundary": (
            "Rendered prompt-character audit from a non-submission public dev "
            "run. It does not establish a score effect and chars/4 is only a "
            "rough token estimate."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = build(args.run_dir.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
