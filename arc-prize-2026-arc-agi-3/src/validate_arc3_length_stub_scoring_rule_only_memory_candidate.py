"""Fail-closed validation for H71 with rule-only solved-level memory."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import nbformat

from src.build_arc3_composite_candidate import sha256, source
from src.build_arc3_length_stub_scoring_rule_only_memory_candidate import (
    CONTROL_NOTEBOOK,
    CONTROL_NOTEBOOK_SHA256,
    KERNEL_ID,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    RULE_ONLY_LINES,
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
from src.validate_arc3_phase_guard_arms import direct_assignments


ROOT = Path(__file__).resolve().parents[1]
V83_NOTEBOOK = (
    ROOT
    / "research/external_notebooks/the_agi_boys"
    / "v083__scriptVersionId-359573474/source.ipynb"
)
PLAN = (
    ROOT
    / "research/experiments/plans"
    / "arc3_scoring_prompt_vs_rule_only_memory_dev_1p.json"
)
DEFAULT_OUTPUT = (
    ROOT
    / "research"
    / "ARC3_LENGTH_STUB_SCORING_RULE_ONLY_MEMORY_VALIDATION.json"
)


def _memory_behavior(memory_source: str) -> dict[str, Any]:
    namespace: dict[str, Any] = {}
    exec(compile(memory_source, "<memory-module>", "exec"), namespace)
    config_class = namespace["MemoryConfig"]
    install = namespace["install_solved_level_memory"]
    render = namespace["render_memory"]
    loader = lambda _path: (None, [])

    class Agent:
        def analyze(self, *_args, **_kwargs):
            return None

        def _build_user_prompt(self, *_args, **_kwargs):
            return ""

        def _note_history_evicted(self, *_args, **_kwargs):
            return None

        def _trim_messages_for_context(self, messages, *_args, **_kwargs):
            return messages

    config = config_class.from_env(
        {
            "ARC3_SOLVED_LEVEL_MEMORY": "1",
            "ARC3_SLM_FULL_LEVELS": "0",
        }
    )
    status = install(Agent, loader, config=config, strict=True)
    block = render(
        [
            {
                "level": 1,
                "n_actions": 7,
                "actions": ["RIGHT", "DOWN", "INTERACT"],
                "reasoning": "private winning reasoning tail",
                "rule": "Move the avatar to the matching goal object.",
            }
        ],
        config,
    )
    return {
        "enabled": bool(config.enabled),
        "max_actions": int(config.max_actions),
        "reasoning_chars": int(config.reasoning_chars),
        "full_levels": int(config.full_levels),
        "status": status,
        "patched": bool(getattr(Agent, "_solved_level_memory_installed", False)),
        "block": block,
        "contains_rule": "Your rule: Move the avatar" in block,
        "contains_action_count": "cleared after 7 actions" in block,
        "contains_actions": "Last actions before it cleared" in block,
        "contains_reasoning": "private winning reasoning tail" in block,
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
    memory_cell = candidate_sources[21] if len(candidate_sources) > 21 else ""
    scoring_cell = candidate_sources[22] if len(candidate_sources) > 22 else ""
    memory_source = _memory_source(notebook)
    behavior = _memory_behavior(memory_source)
    env = direct_assignments(memory_cell)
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
        "only_title_and_memory_cell_changed": changed == [0, 21],
        "memory_activation_byte_exact": memory_cell.count(RULE_ONLY_LINES) == 1,
        "memory_enabled": env.get("ARC3_SOLVED_LEVEL_MEMORY") == "1",
        "full_level_records_disabled": (
            env.get("ARC3_SLM_FULL_LEVELS") == "0"
        ),
        "scoring_activation_byte_exact": scoring_cell == control_sources[22],
        "scoring_prompt_preserved": (
            "human_baseline_actions / your_actions" in scoring_cell
        ),
        "length_patch_preserved": (
            "ARC3_LENGTH_NUDGE_PATCH_APPLIED" in all_source
        ),
        "dead_stub_preserved": (
            '"ARC3_STUB_DEAD_REASONING"] = "1"' in scoring_cell
        ),
        "summary_still_disabled": (
            "ARC3_SUMMARY_INTERVAL_TOKENS" not in scoring_cell
            and "ARC3_SUMMARY_PROMPT_PREFIX" not in all_source
        ),
        "adaptive_still_absent": (
            "ARC3_ADAPTIVE_CONTEXT_BUDGET" not in all_source
            and "arc3_adaptive_context_budget" not in all_source
        ),
        "public_v83_setup_env_byte_exact": (
            _setup_env_block(notebook) == _setup_env_block(v83)
        ),
        "solved_memory_module_byte_exact": (
            memory_source == _memory_source(control)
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
        "memory_behavior_enabled": (
            behavior["enabled"] is True
            and behavior["status"].get("installed") is True
            and behavior["status"].get("enabled") is True
            and behavior["patched"] is True
        ),
        "memory_config_rule_only": (
            behavior["full_levels"] == 0
        ),
        "rendered_rules_remain": behavior["contains_rule"] is True,
        "rendered_action_count_remains": (
            behavior["contains_action_count"] is True
        ),
        "rendered_actions_absent": behavior["contains_actions"] is False,
        "rendered_reasoning_absent": (
            behavior["contains_reasoning"] is False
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
        "manifest_treatment_exact": manifest["single_treatment"][
            "config"
        ]
        == {
            "ARC3_SOLVED_LEVEL_MEMORY": "1",
            "ARC3_SLM_FULL_LEVELS": "0",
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
        "memory_behavior": behavior,
        "compile_errors": compile_errors,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_dev_request": not failed,
        "confirmed_delta_vs_h71": 0.0,
        "claim_boundary": (
            "Single-variable rule-only memory ablation package validation only. "
            "No remote dev or score exists."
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
