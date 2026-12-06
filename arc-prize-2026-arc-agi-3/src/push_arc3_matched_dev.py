"""Push the ARC3 matched dev pair with an explicit RTX PRO 6000 request.

This launcher performs only kernel pushes. It never submits competition
scoring and never polls Kaggle. The explicit ``--accelerator`` argument is
required: relying only on ``machine_shape`` in kernel metadata has produced
CPU-only workers despite remote metadata retaining the RTX value.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
ACCELERATOR = "NvidiaRtxPro6000"
COMPETITION = "arc-prize-2026-arc-agi-3"
DOCKER_IMAGE = (
    "gcr.io/kaggle-private-byod/python@"
    "sha256:57e612b484cf3df5026ee4dcc3cb176974b22b2bc0937fb1e16132a8be4cb13c"
)
ARMS = (
    (
        "control",
        ROOT / "kaggle_kernels" / "candidate_duck_agi_boys_cache_safe",
        "intoxicatinglips/arc3-agi-boys-cache-safe-playbook",
    ),
    (
        "treatment",
        ROOT
        / "kaggle_kernels"
        / "candidate_duck_agi_boys_cache_safe_noop_guard",
        "intoxicatinglips/arc3-agi-boys-cache-safe-noop-guard",
    ),
)
SUMMARY_RESCUE_ARMS = (
    (
        "control",
        ROOT / "kaggle_kernels" / "arc3_memory_v3_startup_hardened",
        "intoxicatinglips/arc3-memory-v3-startup-hardened",
    ),
    (
        "treatment",
        ROOT / "kaggle_kernels" / "arc3_pure_summary_current_bounded",
        "intoxicatinglips/arc3-memory-v3-pure-summary-current-bounded",
    ),
)
LENGTH_STUB_SAFE_ARMS = (
    (
        "control",
        ROOT / "kaggle_kernels" / "arc3_memory_v3_startup_hardened",
        "intoxicatinglips/arc3-memory-v3-startup-hardened",
    ),
    (
        "treatment",
        ROOT / "kaggle_kernels" / "arc3_length_stub_safe",
        "intoxicatinglips/arc3-memory-v3-length-stub-safe",
    ),
)
LENGTH_STUB_SCORING_PROMPT_ARMS = (
    (
        "control",
        ROOT / "kaggle_kernels" / "arc3_length_stub_safe",
        "intoxicatinglips/arc3-memory-v3-length-stub-safe",
    ),
    (
        "treatment",
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_prompt",
        "intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt",
    ),
)
LENGTH_STUB_SCORING_STEP_VERIFY_ARMS = (
    (
        "control",
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_prompt",
        "intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt",
    ),
    (
        "treatment",
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_step_verify",
        "intoxicatinglips/arc3-memory-v3-length-stub-scoring-step-verify",
    ),
)
LENGTH_STUB_SCORING_AUTO_DIFF_ARMS = (
    (
        "control",
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_prompt",
        "intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt",
    ),
    (
        "treatment",
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_auto_diff",
        "intoxicatinglips/arc3-memory-v3-length-stub-scoring-auto-diff",
    ),
)
LENGTH_STUB_SCORING_MEMORY_OFF_ARMS = (
    (
        "control",
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_prompt",
        "intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt",
    ),
    (
        "treatment",
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_memory_off",
        "intoxicatinglips/arc3-memory-v3-length-stub-scoring-memory-off",
    ),
)
LENGTH_STUB_SCORING_RULE_ONLY_MEMORY_ARMS = (
    (
        "control",
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_prompt",
        "intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt",
    ),
    (
        "treatment",
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_rule_only_memory",
        "intoxicatinglips/arc3-memory-v3-length-stub-scoring-rule-only-memory",
    ),
)
LENGTH_STUB_SCORING_MEMORY_NO_REASONING_ARMS = (
    (
        "control",
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_prompt",
        "intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt",
    ),
    (
        "treatment",
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_memory_no_reasoning",
        "intoxicatinglips/arc3-memory-v3-length-stub-scoring-memory-no-reasoning",
    ),
)
LENGTH_STUB_SCORING_NOOP_GUARD_ARMS = (
    (
        "control",
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_prompt",
        "intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt",
    ),
    (
        "treatment",
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_noop_guard",
        "intoxicatinglips/arc3-memory-v3-length-stub-scoring-noop-guard",
    ),
)
LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_ARMS = (
    (
        "control",
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_prompt",
        "intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt",
    ),
    (
        "treatment",
        ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_composite",
        "intoxicatinglips/arc3-adaptive-toolkit-composite",
    ),
)
LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_CYCLEBREAKER_ARMS = (
    (
        "control",
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_prompt",
        "intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt",
    ),
    (
        "treatment",
        ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_cyclebreaker",
        "intoxicatinglips/arc3-adaptive-toolkit-cyclebreaker",
    ),
)
LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_REPEAT_GUARD_ARMS = (
    (
        "control",
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_prompt",
        "intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt",
    ),
    (
        "treatment",
        ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_repeat_guard",
        "intoxicatinglips/arc3-adaptive-toolkit-repeat-guard",
    ),
)
LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_CLICK_GUARD_ARMS = (
    (
        "control",
        ROOT / "kaggle_kernels" / "arc3_length_stub_scoring_prompt",
        "intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt",
    ),
    (
        "treatment",
        ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_click_guard",
        "intoxicatinglips/arc3-adaptive-toolkit-click-guard",
    ),
)
LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_EFFECT_TABLE_ARMS = (
    (
        "control",
        ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_click_guard",
        "intoxicatinglips/arc3-adaptive-toolkit-click-guard",
    ),
    (
        "treatment",
        ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_effect_table",
        "intoxicatinglips/arc3-adaptive-toolkit-effect-table",
    ),
)
LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_AUTO_EVIDENCE_ARMS = (
    (
        "control",
        ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_effect_table",
        "intoxicatinglips/arc3-adaptive-toolkit-effect-table",
    ),
    (
        "treatment",
        ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_auto_evidence",
        "intoxicatinglips/arc3-adaptive-toolkit-auto-evidence",
    ),
)
MATCHED_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "composite_cache_safe_playbook_stage0.json"
)
EVIDENCE_SMOKE_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "evidence_loop_trimfix_smoke.json"
)
SCORING_HARDENING_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "scoring_startup_hardening_stage0.json"
)
SUMMARY_RESCUE_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_startup_vs_pure_summary_bounded_dev_1p.json"
)
LENGTH_STUB_SAFE_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_startup_vs_length_stub_safe_dev_1p.json"
)
LENGTH_STUB_SCORING_PROMPT_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_length_stub_vs_scoring_prompt_dev_1p.json"
)
LENGTH_STUB_SCORING_STEP_VERIFY_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_scoring_prompt_vs_step_verify_dev_1p.json"
)
LENGTH_STUB_SCORING_AUTO_DIFF_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_scoring_prompt_vs_auto_diff_dev_1p.json"
)
LENGTH_STUB_SCORING_MEMORY_OFF_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_scoring_prompt_vs_memory_off_dev_1p.json"
)
LENGTH_STUB_SCORING_RULE_ONLY_MEMORY_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_scoring_prompt_vs_rule_only_memory_dev_1p.json"
)
LENGTH_STUB_SCORING_MEMORY_NO_REASONING_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_scoring_prompt_vs_memory_no_reasoning_dev_1p.json"
)
LENGTH_STUB_SCORING_NOOP_GUARD_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_scoring_prompt_vs_noop_guard_dev_1p.json"
)
LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_scoring_prompt_vs_adaptive_toolkit_dev_1p.json"
)
LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_CYCLEBREAKER_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_scoring_prompt_vs_adaptive_toolkit_cyclebreaker_dev_1p.json"
)
LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_REPEAT_GUARD_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_scoring_prompt_vs_adaptive_toolkit_repeat_guard_dev_1p.json"
)
LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_CLICK_GUARD_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_scoring_prompt_vs_adaptive_toolkit_click_guard_dev_1p.json"
)
LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_EFFECT_TABLE_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_click_guard_vs_effect_table_dev_1p.json"
)
LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_AUTO_EVIDENCE_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_effect_table_vs_auto_evidence_dev_1p.json"
)


def validate_arm(
    name: str,
    directory: Path,
    expected_kernel: str,
) -> dict[str, Any]:
    metadata_path = directory / "kernel-metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    checks = {
        "kernel_id": metadata.get("id") == expected_kernel,
        "private": metadata.get("is_private") is True,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "rtx_machine_shape": metadata.get("machine_shape") == ACCELERATOR,
        "internet_disabled": metadata.get("enable_internet") is False,
        "competition_scope": metadata.get("competition_sources")
        == [COMPETITION],
        "verified_rtx_docker_image": metadata.get("docker_image")
        == DOCKER_IMAGE,
    }
    failed = [check for check, passed in checks.items() if not passed]
    return {
        "arm": name,
        "directory": str(directory.resolve()),
        "kernel": metadata.get("id"),
        "checks": checks,
        "failed": failed,
        "ok": not failed,
    }


def push_arm(directory: Path) -> str:
    command = [
        "conda",
        "run",
        "-n",
        "kaggle",
        "kaggle",
        "kernels",
        "push",
        "-p",
        str(directory.resolve()),
        "--accelerator",
        ACCELERATOR,
    ]
    completed = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    output = (completed.stdout + completed.stderr).strip()
    if completed.returncode:
        raise RuntimeError(
            f"kernel push failed with rc={completed.returncode}: {output}"
        )
    return output


def validate_plan(path: Path, *, execute: bool) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    authorization = payload.get("authorization") or {}
    checks = {
        "competition_submission_disabled": (
            authorization.get("competition_submission_authorized") is False
        ),
    }
    if execute:
        checks.update(
            {
                "kernel_push_authorized": authorization.get(
                    "kernel_push_authorized"
                )
                is True,
                "remote_dev_authorized": authorization.get(
                    "remote_dev_authorized"
                )
                is True,
            }
        )
    failed = [name for name, passed in checks.items() if not passed]
    return {
        "path": str(path.resolve()),
        "plan_id": payload.get("plan_id"),
        "status": payload.get("status"),
        "checks": checks,
        "failed": failed,
        "ok": not failed,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode",
        choices=(
            "matched",
            "evidence-smoke",
            "scoring-hardening-smoke",
            "summary-rescue",
            "length-stub-safe",
            "length-stub-scoring-prompt",
            "length-stub-scoring-step-verify",
            "length-stub-scoring-auto-diff",
            "length-stub-scoring-memory-off",
            "length-stub-scoring-rule-only-memory",
            "length-stub-scoring-memory-no-reasoning",
            "length-stub-scoring-noop-guard",
            "length-stub-scoring-adaptive-toolkit",
            "length-stub-scoring-adaptive-toolkit-cyclebreaker",
            "length-stub-scoring-adaptive-toolkit-repeat-guard",
            "length-stub-scoring-adaptive-toolkit-click-guard",
            "length-stub-scoring-adaptive-toolkit-effect-table",
            "length-stub-scoring-adaptive-toolkit-auto-evidence",
        ),
        default="matched",
        help="Select the two-arm matched push or one-arm evidence smoke.",
    )
    parser.add_argument(
        "--plan",
        type=Path,
        help="Authorization plan; defaults to the selected mode's plan.",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Perform the two pushes; otherwise validate and print only.",
    )
    args = parser.parse_args()

    selected_arms = {
        "matched": ARMS,
        "evidence-smoke": ARMS[:1],
        "scoring-hardening-smoke": ARMS[:1],
        "summary-rescue": SUMMARY_RESCUE_ARMS,
        "length-stub-safe": LENGTH_STUB_SAFE_ARMS,
        "length-stub-scoring-prompt": LENGTH_STUB_SCORING_PROMPT_ARMS,
        "length-stub-scoring-step-verify": (
            LENGTH_STUB_SCORING_STEP_VERIFY_ARMS
        ),
        "length-stub-scoring-auto-diff": LENGTH_STUB_SCORING_AUTO_DIFF_ARMS,
        "length-stub-scoring-memory-off": (
            LENGTH_STUB_SCORING_MEMORY_OFF_ARMS
        ),
        "length-stub-scoring-rule-only-memory": (
            LENGTH_STUB_SCORING_RULE_ONLY_MEMORY_ARMS
        ),
        "length-stub-scoring-memory-no-reasoning": (
            LENGTH_STUB_SCORING_MEMORY_NO_REASONING_ARMS
        ),
        "length-stub-scoring-noop-guard": (
            LENGTH_STUB_SCORING_NOOP_GUARD_ARMS
        ),
        "length-stub-scoring-adaptive-toolkit": (
            LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_ARMS
        ),
        "length-stub-scoring-adaptive-toolkit-cyclebreaker": (
            LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_CYCLEBREAKER_ARMS
        ),
        "length-stub-scoring-adaptive-toolkit-repeat-guard": (
            LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_REPEAT_GUARD_ARMS
        ),
        "length-stub-scoring-adaptive-toolkit-click-guard": (
            LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_CLICK_GUARD_ARMS
        ),
        "length-stub-scoring-adaptive-toolkit-effect-table": (
            LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_EFFECT_TABLE_ARMS
        ),
        "length-stub-scoring-adaptive-toolkit-auto-evidence": (
            LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_AUTO_EVIDENCE_ARMS
        ),
    }[args.mode]
    default_plan = {
        "matched": MATCHED_PLAN,
        "evidence-smoke": EVIDENCE_SMOKE_PLAN,
        "scoring-hardening-smoke": SCORING_HARDENING_PLAN,
        "summary-rescue": SUMMARY_RESCUE_PLAN,
        "length-stub-safe": LENGTH_STUB_SAFE_PLAN,
        "length-stub-scoring-prompt": LENGTH_STUB_SCORING_PROMPT_PLAN,
        "length-stub-scoring-step-verify": (
            LENGTH_STUB_SCORING_STEP_VERIFY_PLAN
        ),
        "length-stub-scoring-auto-diff": LENGTH_STUB_SCORING_AUTO_DIFF_PLAN,
        "length-stub-scoring-memory-off": (
            LENGTH_STUB_SCORING_MEMORY_OFF_PLAN
        ),
        "length-stub-scoring-rule-only-memory": (
            LENGTH_STUB_SCORING_RULE_ONLY_MEMORY_PLAN
        ),
        "length-stub-scoring-memory-no-reasoning": (
            LENGTH_STUB_SCORING_MEMORY_NO_REASONING_PLAN
        ),
        "length-stub-scoring-noop-guard": (
            LENGTH_STUB_SCORING_NOOP_GUARD_PLAN
        ),
        "length-stub-scoring-adaptive-toolkit": (
            LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_PLAN
        ),
        "length-stub-scoring-adaptive-toolkit-cyclebreaker": (
            LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_CYCLEBREAKER_PLAN
        ),
        "length-stub-scoring-adaptive-toolkit-repeat-guard": (
            LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_REPEAT_GUARD_PLAN
        ),
        "length-stub-scoring-adaptive-toolkit-click-guard": (
            LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_CLICK_GUARD_PLAN
        ),
        "length-stub-scoring-adaptive-toolkit-effect-table": (
            LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_EFFECT_TABLE_PLAN
        ),
        "length-stub-scoring-adaptive-toolkit-auto-evidence": (
            LENGTH_STUB_SCORING_ADAPTIVE_TOOLKIT_AUTO_EVIDENCE_PLAN
        ),
    }[args.mode]
    plan_path = args.plan or default_plan
    reports = [
        validate_arm(name, directory, expected_kernel)
        for name, directory, expected_kernel in selected_arms
    ]
    plan = validate_plan(plan_path, execute=args.execute)
    print(
        json.dumps(
            {
                "mode": args.mode,
                "accelerator": ACCELERATOR,
                "plan": plan,
                "arms": reports,
            },
            indent=2,
        )
    )
    if not plan["ok"]:
        raise SystemExit("plan authorization failed; no kernel was pushed")
    if not all(report["ok"] for report in reports):
        raise SystemExit("metadata validation failed; no kernel was pushed")
    if not args.execute:
        print(
            f"DRY RUN: add --execute to push {len(selected_arms)} "
            "dev kernel(s)."
        )
        return

    for (name, directory, _), report in zip(selected_arms, reports):
        print(f"PUSH {name}: {report['kernel']}", flush=True)
        print(push_arm(directory), flush=True)


if __name__ == "__main__":
    main()
