"""Render patched ToolAgent prompts for scoring-prompt candidates."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from src.arc3_prompt_addenda import COMPETITION_SCORING_AND_PACING_PROMPT
from src.build_arc3_composite_candidate import source


ROOT = Path(__file__).resolve().parents[1]
HARNESS_ROOT = ROOT / "research/work/dprime-patched/ARC3-Inference"
DEFAULT_OUTPUT = ROOT / "research/ARC3_SCORING_PROMPT_RUNTIME_CHECK.json"
CANDIDATES = {
    "H71": (
        (
            ROOT
            / "kaggle_kernels"
            / "arc3_length_stub_scoring_prompt"
            / "arc3_length_stub_scoring_prompt.ipynb"
        ),
        False,
        False,
    ),
    "H72": (
        (
            ROOT
            / "kaggle_kernels"
            / "arc3_balanced_summary_scoring_prompt"
            / "arc3_balanced_summary_scoring_prompt.ipynb"
        ),
        False,
        False,
    ),
    "H73": (
        (
            ROOT
            / "kaggle_kernels"
            / "arc3_length_stub_scoring_step_verify"
            / "arc3_length_stub_scoring_step_verify.ipynb"
        ),
        True,
        False,
    ),
    "H74": (
        (
            ROOT
            / "kaggle_kernels"
            / "arc3_length_stub_scoring_auto_diff"
            / "arc3_length_stub_scoring_auto_diff.ipynb"
        ),
        False,
        True,
    ),
    "H75": (
        (
            ROOT
            / "kaggle_kernels"
            / "arc3_length_stub_scoring_action_loop"
            / "arc3_length_stub_scoring_action_loop.ipynb"
        ),
        True,
        True,
    ),
    "H76": (
        (
            ROOT
            / "kaggle_kernels"
            / "arc3_length_stub_scoring_memory_off"
            / "arc3_length_stub_scoring_memory_off.ipynb"
        ),
        False,
        False,
    ),
    "H77": (
        (
            ROOT
            / "kaggle_kernels"
            / "arc3_length_stub_scoring_rule_only_memory"
            / "arc3_length_stub_scoring_rule_only_memory.ipynb"
        ),
        False,
        False,
    ),
    "H78": (
        (
            ROOT
            / "kaggle_kernels"
            / "arc3_length_stub_scoring_memory_no_reasoning"
            / "arc3_length_stub_scoring_memory_no_reasoning.ipynb"
        ),
        False,
        False,
    ),
    "H79": (
        (
            ROOT
            / "kaggle_kernels"
            / "arc3_rule_only_memory_action_loop"
            / "arc3_rule_only_memory_action_loop.ipynb"
        ),
        True,
        True,
    ),
    "H80": (
        (
            ROOT
            / "kaggle_kernels"
            / "arc3_length_stub_scoring_noop_guard"
            / "arc3_length_stub_scoring_noop_guard.ipynb"
        ),
        False,
        False,
    ),
}


def _activation_source(notebook_path: Path) -> str:
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    matches = [
        source(cell)
        for cell in notebook["cells"]
        if "ARC3_SCORING_PROMPT_STATUS" in source(cell)
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one scoring activation cell in {notebook_path}, "
            f"found {len(matches)}"
        )
    return matches[0]


def check_candidate(
    name: str,
    notebook_path: Path,
    *,
    expect_step_verification: bool,
    expect_auto_frame_diff: bool,
) -> dict[str, Any]:
    activation = _activation_source(notebook_path)
    environment = dict(os.environ)
    environment.update(
        {
            "ARC3_MEMORY_SECTIONS": "off",
            "LOCAL_ANALYZER_TOOL_OUTPUT_TOKENS": "3072",
            "PYTHONPATH": os.pathsep.join(
                filter(
                    None,
                    [
                        str(HARNESS_ROOT),
                        str(ROOT),
                        environment.get("PYTHONPATH", ""),
                    ],
                )
            ),
        }
    )
    code = r"""
import json
import os

activation = __ACTIVATION__
expected = __EXPECTED__
expect_step_verification = __EXPECT_STEP__
expect_auto_frame_diff = __EXPECT_AUTO_DIFF__
exec(activation, {"__name__": "__candidate_activation__"})

from inference.agent.tool_agent import _build_system_prompt

rendered = _build_system_prompt(tool_output_tokens=3072)
assert rendered.startswith(expected), rendered[:500]
assert rendered.count(expected) == 1
assert "human_baseline_actions / your_actions" in rendered
assert "time_remaining_seconds" in rendered
step_verification_present = (
    "During a multi-action plan, verify important effects" in rendered
)
assert step_verification_present is expect_step_verification
auto_frame_diff_present = (
    "Each turn's message includes an 'Auto frame diff' section" in rendered
)
assert auto_frame_diff_present is expect_auto_frame_diff
print(
    json.dumps(
        {
            "prefix_start": 0,
            "prefix_chars": len(expected),
            "prefix_occurrences": rendered.count(expected),
            "rendered_chars": len(rendered),
            "scoring_prompt_present": expected in rendered,
            "step_verification_present": step_verification_present,
            "auto_frame_diff_present": auto_frame_diff_present,
        },
        sort_keys=True,
    )
)
"""
    code = code.replace("__ACTIVATION__", repr(activation))
    code = code.replace(
        "__EXPECTED__",
        repr(COMPETITION_SCORING_AND_PACING_PROMPT),
    )
    code = code.replace(
        "__EXPECT_STEP__",
        repr(bool(expect_step_verification)),
    )
    code = code.replace(
        "__EXPECT_AUTO_DIFF__",
        repr(bool(expect_auto_frame_diff)),
    )
    completed = subprocess.run(
        [sys.executable, "-c", code],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if completed.returncode:
        raise RuntimeError(
            f"{name} runtime prompt check failed: "
            f"stdout={completed.stdout}\nstderr={completed.stderr}"
        )
    lines = [line for line in completed.stdout.splitlines() if line.strip()]
    payload = json.loads(lines[-1])
    return {
        "name": name,
        "notebook": str(notebook_path),
        "activation_chars": len(activation),
        "expected_step_verification": expect_step_verification,
        "expected_auto_frame_diff": expect_auto_frame_diff,
        **payload,
        "ok": (
            payload["prefix_start"] == 0
            and payload["prefix_occurrences"] == 1
            and payload["scoring_prompt_present"]
            and payload["step_verification_present"]
            is expect_step_verification
            and payload["auto_frame_diff_present"]
            is expect_auto_frame_diff
        ),
    }


def run_checks() -> dict[str, Any]:
    candidates = {
        name: check_candidate(
            name,
            path,
            expect_step_verification=expect_step_verification,
            expect_auto_frame_diff=expect_auto_frame_diff,
        )
        for (
            name,
            (path, expect_step_verification, expect_auto_frame_diff),
        ) in CANDIDATES.items()
    }
    return {
        "schema_version": 1,
        "prompt_chars": len(COMPETITION_SCORING_AND_PACING_PROMPT),
        "candidates": candidates,
        "ok": all(candidate["ok"] for candidate in candidates.values()),
        "claim_boundary": (
            "Patched local ToolAgent prompt-rendering check only. It proves "
            "activation and prompt placement, not full-game quality."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = run_checks()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
