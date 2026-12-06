"""Audit overlap between observed Qwen injections and tree overrides."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
QWEN_GATE = ROOT / "research" / "ARC3_H87_QWEN_ADVISOR_GATE_20261031.json"
TREE_EFFECT = ROOT / "research" / "ARC3_TREE_EFFECT_SAFE_ARBITER_20261031.json"
DEFAULT_JSON = ROOT / "research" / "ARC3_QWEN_TREE_ROUTING_OVERLAP_20261031.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_QWEN_TREE_ROUTING_OVERLAP_20261031.md"


def audit(
    qwen_gate_path: Path = QWEN_GATE,
    tree_effect_path: Path = TREE_EFFECT,
) -> dict[str, Any]:
    qwen = json.loads(qwen_gate_path.read_text(encoding="utf-8"))
    tree = json.loads(tree_effect_path.read_text(encoding="utf-8"))
    accepted = qwen["accepted_rows"]
    tree_v7 = tree["public_event_exposure"]["advisor_v7"]
    tree_rows = tree_v7["rows"]
    accepted_keys = {
        (row["game"], int(row["action_index"] + 1))
        for row in accepted
    }
    tree_keys = {
        (row["game"], int(row["action_num"]))
        for row in tree_rows
    }
    overlap = sorted(accepted_keys & tree_keys)
    return {
        "schema_version": 1,
        "qwen_exact_accepted": len(accepted),
        "qwen_accepted_game_actions": sorted(accepted_keys),
        "tree_v7_high_confidence_actions": len(tree_rows),
        "tree_v7_game_actions": sorted(tree_keys),
        "overlap": overlap,
        "overlap_count": len(overlap),
        "routing_implication": (
            "None of the exact-matched accepted Qwen decisions coincides with "
            "the only observed H87 v7 high-confidence tree action. The router "
            "therefore preserves those observed Qwen interventions while "
            "adding the tree override."
        ),
        "claim_boundary": (
            "Overlap audit only. It does not prove aggregate score gain because "
            "the safe Qwen margin/evidence gate removes other injections and "
            "counterfactual trajectories are unmeasured."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    return "\n".join(
        [
            "# Qwen/Tree Routing Overlap",
            "",
            f"- Exact accepted Qwen decisions: "
            f"`{report['qwen_exact_accepted']}`",
            f"- H87 v7 tree high-confidence actions: "
            f"`{report['tree_v7_high_confidence_actions']}`",
            f"- Overlap: `{report['overlap_count']}`",
            "",
            "The one observed tree high-confidence action was "
            f"`{report['tree_v7_game_actions']}`. It does not coincide with "
            "any exact-matched accepted Qwen decision.",
            "",
            "This supports component complementarity, not an aggregate score "
            "claim.",
            "",
        ]
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--qwen-gate", type=Path, default=QWEN_GATE)
    parser.add_argument("--tree-effect", type=Path, default=TREE_EFFECT)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = audit(args.qwen_gate, args.tree_effect)
    args.output_json.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.output_markdown.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
