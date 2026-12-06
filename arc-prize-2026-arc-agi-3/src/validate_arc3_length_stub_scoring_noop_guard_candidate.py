"""Fail-closed validation for H71 plus the exact no-op repeat guard."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import nbformat

from src.build_arc3_composite_candidate import sha256, source
from src.build_arc3_length_stub_scoring_noop_guard_candidate import (
    CONTROL_NOTEBOOK,
    CONTROL_NOTEBOOK_SHA256,
    KERNEL_ID,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    _activation_source,
    build_notebook,
)
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)
from src.validate_arc3_adaptive_floor_stable_restore_candidate import (
    _compile_payload,
)
from src.validate_arc3_memory_v3_length_stub_safe_candidate import (
    _setup_env_block,
)


ROOT = Path(__file__).resolve().parents[1]
HARNESS_ROOT = ROOT / "research/work/dprime-patched/ARC3-Inference"
V83_NOTEBOOK = (
    ROOT
    / "research/external_notebooks/the_agi_boys"
    / "v083__scriptVersionId-359573474/source.ipynb"
)
PLAN = (
    ROOT
    / "research/experiments/plans"
    / "arc3_scoring_prompt_vs_noop_guard_dev_1p.json"
)
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_LENGTH_STUB_SCORING_NOOP_GUARD_VALIDATION.json"
)


def _guard_behavior() -> dict[str, Any]:
    if str(HARNESS_ROOT) not in sys.path:
        sys.path.insert(0, str(HARNESS_ROOT))
    from inference.agent.noop_repeat_guard import NoopRepeatGuard

    guard = NoopRepeatGuard()
    guard.observe("state", "UP", gameplay_changed=False)
    first_block = guard.should_block("state", "UP")
    override_allows = not guard.should_block("state", "UP")
    guard.observe("state", "UP", gameplay_changed=True)
    stale_removed = not guard.should_block("state", "UP")

    other = NoopRepeatGuard()
    other.observe("state", "LEFT", gameplay_changed=False)
    other.note_level(2)
    level_cleared = not other.should_block("state", "LEFT")
    return {
        "known_noop_blocked": first_block,
        "immediate_reissue_overrides": override_allows,
        "gameplay_change_removes_verdict": stale_removed,
        "level_change_clears_store": level_cleared,
    }


def validate(
    candidate_dir: Path = OUTPUT_DIR,
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    notebook_path = candidate_dir / NOTEBOOK_NAME
    metadata_path = candidate_dir / "kernel-metadata.json"
    manifest_path = candidate_dir / "candidate_manifest.json"
    readme_path = candidate_dir / "README.md"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    v83 = json.loads(V83_NOTEBOOK.read_text(encoding="utf-8"))
    expected = build_notebook()
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    candidate_sources = [source(cell) for cell in notebook["cells"]]
    control_sources = [source(cell) for cell in control["cells"]]
    all_source = "\n".join(candidate_sources)
    changed = [
        index
        for index, (left, right) in enumerate(
            zip(control_sources, candidate_sources, strict=True)
        )
        if left != right
    ]
    activation = (
        candidate_sources[22] if len(candidate_sources) > 22 else ""
    )
    guard_behavior = _guard_behavior()
    compile_errors = []
    for index, (cell, text) in enumerate(
        zip(notebook["cells"], candidate_sources)
    ):
        if cell.get("cell_type") != "code":
            continue
        error = _compile_payload(text)
        if error:
            compile_errors.append(f"cell {index}: {error}")
    try:
        nbformat.validate(nbformat.from_dict(notebook))
        nbformat_valid = True
    except Exception:
        nbformat_valid = False

    arm = plan["arms"]["treatment"]
    control_arm = plan["arms"]["control"]
    checks = {
        "h71_control_hash_unchanged": (
            sha256(CONTROL_NOTEBOOK) == CONTROL_NOTEBOOK_SHA256
        ),
        "candidate_matches_deterministic_builder": notebook == expected,
        "same_cell_count": len(candidate_sources) == len(control_sources),
        "only_title_and_activation_changed": changed == [0, 22],
        "activation_byte_exact": activation == _activation_source(),
        "noop_guard_enabled_once": all_source.count(
            'ARC3_NOOP_REPEAT_GUARD"] = "1"'
        )
        == 1,
        "identity_border_remains_default_zero": (
            "ARC3_STATE_IDENTITY_BORDER" not in activation
        ),
        "scoring_prompt_preserved": (
            "human_baseline_actions / your_actions" in activation
        ),
        "length_patch_preserved": (
            "ARC3_LENGTH_NUDGE_PATCH_APPLIED" in all_source
        ),
        "dead_stub_preserved": (
            '"ARC3_STUB_DEAD_REASONING"] = "1"' in activation
        ),
        "summary_still_disabled": (
            "ARC3_SUMMARY_INTERVAL_TOKENS" not in activation
            and "ARC3_SUMMARY_PROMPT_PREFIX" not in all_source
        ),
        "adaptive_still_absent": (
            "ARC3_ADAPTIVE_CONTEXT_BUDGET" not in all_source
            and "arc3_adaptive_context_budget" not in all_source
        ),
        "public_v83_setup_env_byte_exact": (
            _setup_env_block(notebook) == _setup_env_block(v83)
        ),
        "solved_memory_byte_exact": (
            _memory_source(notebook) == _memory_source(control)
        ),
        "harness_patch_byte_exact": (
            _extract_uncompressed_writefile_hash(
                notebook,
                "/kaggle/harness-changes.patch",
            )
            == _extract_uncompressed_writefile_hash(
                control,
                "/kaggle/harness-changes.patch",
            )
        ),
        "gameplay_policy_env_exact": (
            _policy_spans(notebook) == _policy_spans(control)
        ),
        "known_noop_blocked": guard_behavior["known_noop_blocked"] is True,
        "immediate_reissue_overrides": (
            guard_behavior["immediate_reissue_overrides"] is True
        ),
        "gameplay_change_removes_verdict": (
            guard_behavior["gameplay_change_removes_verdict"] is True
        ),
        "level_change_clears_store": (
            guard_behavior["level_change_clears_store"] is True
        ),
        "code_cells_compile": not compile_errors,
        "nbformat_valid": nbformat_valid,
        "notebook_under_limit": notebook_path.stat().st_size < 1_000_000,
        "metadata_kernel_id_exact": metadata.get("id") == KERNEL_ID,
        "metadata_private": metadata.get("is_private") is True,
        "metadata_offline": metadata.get("enable_internet") is False,
        "metadata_rtx": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "metadata_byod_digest_pinned": str(
            metadata.get("docker_image", "")
        ).startswith("gcr.io/kaggle-private-byod/python@sha256:"),
        "no_competition_submit_call": (
            "competitions submit" not in all_source
            and "competition_submit(" not in all_source
        ),
        "manifest_control_hash": manifest["control"]["notebook_sha256"]
        == CONTROL_NOTEBOOK_SHA256,
        "manifest_treatment_exact": manifest["single_treatment"]
        == {
            "name": "overridable_exact_noop_repeat_guard",
            "env": "ARC3_NOOP_REPEAT_GUARD",
            "value": "1",
            "state_identity_border": 0,
            "guards_from_level": 2,
            "override": "immediate re-issue executes once",
            "activation_cell": 22,
            "local_exposure": manifest["single_treatment"][
                "local_exposure"
            ],
        },
        "manifest_exposure_exact": manifest["single_treatment"][
            "local_exposure"
        ]
        == {
            "actions": 68682,
            "exact_noop_rate": 0.114368,
            "positive_score_noop_rate": 0.060644,
            "zero_score_noop_rate": 0.157886,
            "repeated_state_action_rate": 0.096823,
            "repeated_noop_state_action_rate": 0.033080,
            "actionable_repeated_noop": 387,
            "actionable_repeated_noop_rate": 0.005635,
            "actionable_positive_rate": 0.012591,
            "actionable_zero_rate": 0.0,
        },
        "manifest_notebook_hash": manifest["files"]["notebook"]["sha256"]
        == sha256(notebook_path),
        "manifest_metadata_hash": manifest["files"]["metadata"]["sha256"]
        == sha256(metadata_path),
        "manifest_readme_hash": manifest["files"]["readme"]["sha256"]
        == sha256(readme_path),
        "artifact_does_not_grant_remote_actions": all(
            value is False
            for value in manifest["authorization"].values()
        ),
        "plan_control_is_h71": (
            control_arm["kernel"]
            == "intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt"
            and control_arm["notebook_sha256"]
            == CONTROL_NOTEBOOK_SHA256
        ),
        "plan_treatment_is_candidate": (
            arm["kernel"] == KERNEL_ID
            and arm["notebook_sha256"] == sha256(notebook_path)
        ),
        "plan_is_one_pass": (
            plan["panel"] == "dev_default_10"
            and plan["target_passes"] == 1
            and plan["seeds"] == [0]
        ),
        "plan_does_not_authorize_remote_actions": all(
            value is False
            for value in plan["authorization"].values()
        ),
    }
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "candidate_dir": str(candidate_dir),
        "control_notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        "candidate_notebook_sha256": sha256(notebook_path),
        "candidate_notebook_bytes": notebook_path.stat().st_size,
        "changed_cell_indices": changed,
        "guard_behavior": guard_behavior,
        "compile_errors": compile_errors,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_dev_request": not failed,
        "confirmed_delta_vs_h71": 0.0,
        "claim_boundary": (
            "Single-variable exact no-op guard package validation only. "
            "Observational cycle rates are not a score result."
        ),
    }
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(args.candidate_dir, output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
