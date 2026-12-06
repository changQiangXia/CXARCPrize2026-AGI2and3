"""Audit whether H87 Qwen advice changed behavior versus H84 control."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GATE = ROOT / "research" / "ARC3_H87_QWEN_ADVISOR_GATE_20261031.json"
DEFAULT_V7 = ROOT / "remote_outputs" / "arc3_h87_qwen_advisor_v7"
DEFAULT_CONTROL = ROOT / "remote_outputs" / "arc3_h84_control_v1"
DEFAULT_JSON = ROOT / "research" / "ARC3_QWEN_BEHAVIORAL_EFFECT_20261031.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_QWEN_BEHAVIORAL_EFFECT_20261031.md"


def _events(directory: Path) -> dict[str, list[dict[str, Any]]]:
    output = {}
    for path in sorted((directory / "artifacts").glob("*_events.jsonl")):
        output[path.name[:4]] = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
            and json.loads(line).get("type") == "action"
        ]
    return output


def _next_batch(rows: list[dict[str, Any]], index: int) -> list[str]:
    current_step = rows[index].get("analysis_step")
    next_step = None
    output = []
    for row in rows[index + 1 :]:
        step = row.get("analysis_step")
        if step == current_step:
            continue
        if next_step is None:
            next_step = step
        if step != next_step:
            break
        output.append(str(row.get("action_display") or "").upper())
    return output


def audit(
    gate_path: Path = DEFAULT_GATE,
    v7_dir: Path = DEFAULT_V7,
    control_dir: Path = DEFAULT_CONTROL,
) -> dict[str, Any]:
    gate = json.loads(gate_path.read_text(encoding="utf-8"))
    v7 = _events(v7_dir)
    control = _events(control_dir)
    rows = []
    for accepted in gate["accepted_rows"]:
        game = accepted["game"]
        index = int(accepted["action_index"])
        current = v7[game][index]
        v7_next = _next_batch(v7[game], index)
        matches = []
        for control_index, candidate in enumerate(control[game]):
            if (
                candidate.get("level") == current.get("level")
                and candidate.get("board_ascii")
                == current.get("board_ascii")
            ):
                matches.append(
                    {
                        "action_index": control_index,
                        "next_batch": _next_batch(
                            control[game],
                            control_index,
                        ),
                    }
                )
        control_first_actions = sorted(
            {
                match["next_batch"][0]
                for match in matches
                if match["next_batch"]
            }
        )
        v7_first = v7_next[0] if v7_next else None
        rows.append(
            {
                "artifact_index": accepted["artifact_index"],
                "game": game,
                "level": accepted["level"],
                "recommendation": accepted["action"],
                "v7_next_batch": v7_next,
                "v7_first_action": v7_first,
                "control_matches": matches,
                "control_first_actions": control_first_actions,
                "comparable": bool(v7_first and matches),
                "same_first_as_control": (
                    bool(v7_first)
                    and bool(matches)
                    and v7_first in control_first_actions
                ),
                "recommendation_followed": (
                    accepted["action"] in v7_next
                ),
            }
        )
    comparable = [row for row in rows if row["comparable"]]
    followed = [
        row for row in comparable if row["recommendation_followed"]
    ]
    return {
        "schema_version": 1,
        "accepted_exact": len(rows),
        "accepted_with_control_state": sum(
            bool(row["control_matches"]) for row in rows
        ),
        "comparable_accepted": len(comparable),
        "same_first_as_control": sum(
            row["same_first_as_control"] for row in comparable
        ),
        "followed_comparable": len(followed),
        "followed_but_same_as_control": sum(
            row["same_first_as_control"] for row in followed
        ),
        "causal_action_divergences": sum(
            row["recommendation_followed"]
            and not row["same_first_as_control"]
            for row in comparable
        ),
        "rows": rows,
        "decision": (
            "No exact-state accepted recommendation demonstrates a causal "
            "action change versus the H84 control at a matching board/level."
        ),
        "claim_boundary": (
            "Board/level matching can merge different hidden runtime states. "
            "The audit therefore rejects a causal advisor claim but does not "
            "prove that every hidden-state effect is zero."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 Qwen Behavioral Effect Audit",
        "",
        f"- Exact accepted decisions: `{report['accepted_exact']}`",
        f"- Accepted with control state: "
        f"`{report['accepted_with_control_state']}`",
        f"- Comparable accepted: `{report['comparable_accepted']}`",
        f"- Same first action as control: "
        f"`{report['same_first_as_control']}`",
        f"- Followed recommendations: `{report['followed_comparable']}`",
        f"- Followed but already control's first action: "
        f"`{report['followed_but_same_as_control']}`",
        f"- Causal action divergences: "
        f"`{report['causal_action_divergences']}`",
        "",
        "| Artifact | Game | Recommendation | Control first | V7 first | Followed |",
        "|---:|---|---|---|---|---|",
    ]
    for row in report["rows"]:
        lines.append(
            f"| {row['artifact_index']} | `{row['game']}` | "
            f"`{row['recommendation']}` | "
            f"`{','.join(row['control_first_actions']) or '-'}` | "
            f"`{row['v7_first_action'] or '-'}` | "
            f"{str(row['recommendation_followed']).lower()} |"
        )
    lines.extend(
        [
            "",
            "H87 v7's aggregate gain cannot be attributed to the Qwen advisor "
            "from these exact-state comparisons. The safe-gate and router "
            "candidates are downgraded until a behavioral effect is observed.",
            "",
        ]
    )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gate", type=Path, default=DEFAULT_GATE)
    parser.add_argument("--v7-dir", type=Path, default=DEFAULT_V7)
    parser.add_argument("--control-dir", type=Path, default=DEFAULT_CONTROL)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = audit(args.gate, args.v7_dir, args.control_dir)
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
