"""Fail-closed validation for H84 adaptive toolkit click guard."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import nbformat

from src.build_arc3_adaptive_toolkit_candidate import _public_sources
from src.build_arc3_adaptive_toolkit_click_guard_candidate import (
    CLICK_LIMIT,
    CONTROL_NOTEBOOK,
    CONTROL_NOTEBOOK_SHA256,
    KERNEL_ID,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    _activation_source,
    build_notebook,
    patched_runtime_sha256,
    patched_runtime_source,
)
from src.build_arc3_composite_candidate import sha256, source
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    ORIGINAL_CANDIDATE,
    ORIGINAL_NOTEBOOK_SHA256,
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)
from src.validate_arc3_adaptive_floor_stable_restore_candidate import (
    _compile_payload,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_ADAPTIVE_TOOLKIT_CLICK_GUARD_VALIDATION.json"
)
DEFAULT_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_scoring_prompt_vs_adaptive_toolkit_click_guard_dev_1p.json"
)
DEFAULT_EXPOSURE = (
    ROOT / "research" / "ARC3_CLICK_COORDINATE_CYCLES_20261030.json"
)
DEFAULT_RUNTIME_CHECK = (
    ROOT / "research" / "ARC3_CLICK_GUARD_RUNTIME_20261030.json"
)


def validate(
    candidate_dir: Path = OUTPUT_DIR,
    *,
    plan_path: Path = DEFAULT_PLAN,
    output: Path | None = None,
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    notebook_path = candidate_dir / NOTEBOOK_NAME
    metadata_path = candidate_dir / "kernel-metadata.json"
    manifest_path = candidate_dir / "candidate_manifest.json"
    readme_path = candidate_dir / "README.md"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    original = json.loads(ORIGINAL_CANDIDATE.read_text(encoding="utf-8"))
    expected = build_notebook()
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    exposure = json.loads(DEFAULT_EXPOSURE.read_text(encoding="utf-8"))
    runtime_check = json.loads(DEFAULT_RUNTIME_CHECK.read_text(encoding="utf-8"))
    sources = [source(cell) for cell in notebook["cells"]]
    control_sources = [source(cell) for cell in control["cells"]]
    all_source = "\n".join(sources)
    changed = [
        index
        for index, (left, right) in enumerate(zip(control_sources, sources))
        if left != right
    ]
    activation = sources[24] if len(sources) > 24 else ""
    tool_source, base_runtime_source = _public_sources()
    runtime_source = patched_runtime_source()
    compile_errors = []
    for index, (cell, text) in enumerate(zip(notebook["cells"], sources)):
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
    startup = exposure["runs"][
        "arc3_memory_v3_startup_hardened_v1"
    ]["summary"]["caps"][str(CLICK_LIMIT)]
    adaptive = exposure["runs"][
        "arc3_memory_v3_adaptive_floor_v1"
    ]["summary"]["caps"][str(CLICK_LIMIT)]
    control_arm = plan["arms"]["control"]
    treatment_arm = plan["arms"]["treatment"]
    checks = {
        "h83_control_hash_unchanged": (
            sha256(CONTROL_NOTEBOOK) == CONTROL_NOTEBOOK_SHA256
        ),
        "original_scored_notebook_hash_unchanged": (
            sha256(ORIGINAL_CANDIDATE) == ORIGINAL_NOTEBOOK_SHA256
        ),
        "candidate_matches_deterministic_builder": notebook == expected,
        "same_cell_count": len(sources) == len(control_sources),
        "only_title_runtime_activation_changed": changed == [0, 23, 24],
        "activation_byte_exact": activation == _activation_source(),
        "tools_cell_preserved": (
            sources[22]
            == "%%writefile /kaggle/arc3_adaptive_tools.py\n" + tool_source
        ),
        "runtime_cell_is_patched": (
            sources[23]
            == "%%writefile /kaggle/arc3_adaptive_runtime.py\n"
            + runtime_source
        ),
        "base_runtime_is_exact_public_source": (
            hashlib.sha256(base_runtime_source.encode("utf-8")).hexdigest()
            == "ef5d6d73e029cdbde45275cd9b7c49b05729ae3b67b4421e23c938551b36d767"
        ),
        "runtime_patch_hash_exact": (
            hashlib.sha256(runtime_source.encode("utf-8")).hexdigest()
            == patched_runtime_sha256()
        ),
        "click_guard_env_once": all_source.count(
            'ARC3_CLICK_COORDINATE_CAP"] ='
        )
        == 1,
        "repeat_guard_preserved": all_source.count(
            'ARC3_REPEAT_STATE_GUARD"] = "1"'
        )
        == 1,
        "level1_noop_guard_preserved": all_source.count(
            'ARC3_NOOP_REPEAT_GUARD"] = "1"'
        )
        == 1,
        "guard_scope_level1_preserved": all_source.count(
            'ARC3_GUARDS_FROM_LEVEL"] = "1"'
        )
        == 1,
        "scoring_prompt_preserved_once": all_source.count(
            'ARC3_SYSTEM_PROMPT_PREFIX"] ='
        )
        == 1,
        "toolkit_install_once": all_source.count(
            "_adaptive_runtime.install("
        )
        == 1,
        "runtime_wraps_normal_action": (
            'runtime_globals["action"] = _guarded_click_action'
            in runtime_source
        ),
        "runtime_wraps_verified_executor": (
            "follow_plan=make_verified_executor(" in runtime_source
            and "_guarded_click_action" in runtime_source
        ),
        "runtime_guidance_present": (
            "Repeated click-coordinate guard" in runtime_source
        ),
        "scored_memory_byte_exact": (
            _memory_source(notebook) == _memory_source(original)
        ),
        "control_memory_byte_exact": (
            _memory_source(notebook) == _memory_source(control)
        ),
        "scored_harness_patch_byte_exact": (
            _extract_uncompressed_writefile_hash(
                notebook,
                "/kaggle/harness-changes.patch",
            )
            == _extract_uncompressed_writefile_hash(
                original,
                "/kaggle/harness-changes.patch",
            )
        ),
        "control_harness_patch_byte_exact": (
            _extract_uncompressed_writefile_hash(
                notebook,
                "/kaggle/harness-changes.patch",
            )
            == _extract_uncompressed_writefile_hash(
                control,
                "/kaggle/harness-changes.patch",
            )
        ),
        "scored_gameplay_policy_exact": (
            _policy_spans(notebook) == _policy_spans(original)
        ),
        "control_gameplay_policy_exact": (
            _policy_spans(notebook) == _policy_spans(control)
        ),
        "exposure_startup_exact": (
            startup == {
                "groups_hit": 1,
                "actions_after_first_exceed": 5,
                "affected_games": 1,
                "groups_with_completion_after_first_exceed": 0,
            }
        ),
        "exposure_adaptive_exact": (
            adaptive == {
                "groups_hit": 2,
                "actions_after_first_exceed": 2,
                "affected_games": 1,
                "groups_with_completion_after_first_exceed": 0,
            }
        ),
        "runtime_behavior_check_ok": runtime_check.get("ok") is True,
        "runtime_eleven_loop_stops_after_ten": runtime_check.get(
            "checks", {}
        ).get("eleven_loop_stops_after_ten")
        is True,
        "runtime_next_snippet_clears": runtime_check.get(
            "checks", {}
        ).get("next_snippet_clears_counts")
        is True,
        "runtime_oversize_batch_rejected": runtime_check.get(
            "checks", {}
        ).get("oversize_batch_rejected_before_action")
        is True,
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
        "manifest_click_guard_exact": (
            manifest["single_treatment"]["value"] == str(CLICK_LIMIT)
            and manifest["single_treatment"]["runtime_patch_sha256"]
            == patched_runtime_sha256()
        ),
        "manifest_exposure_exact": manifest["single_treatment"][
            "local_exposure"
        ]
        == {
            "startup_mouse_actions": 783,
            "startup_groups_hit": 1,
            "startup_affected_games": 1,
            "startup_actions_after_first_exceed": 5,
            "adaptive_mouse_actions": 928,
            "adaptive_groups_hit": 2,
            "adaptive_affected_games": 1,
            "adaptive_actions_after_first_exceed": 2,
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
            == "97c9e8d6cac67e4969eb32fce562bae3783684c6c3c88c0676e94904d8a85fe8"
        ),
        "plan_treatment_is_h84": (
            treatment_arm["kernel"] == KERNEL_ID
            and treatment_arm["notebook_sha256"] == sha256(notebook_path)
        ),
        "plan_is_one_pass": (
            plan["panel"] == "dev_default_10"
            and plan["target_passes"] == 1
            and plan["seeds"] == [0]
        ),
        "plan_carries_click_exposure": (
            plan["evidence"]["click_cap_10_startup_groups_hit"] == 1
            and plan["evidence"][
                "click_cap_10_startup_actions_after_first_exceed"
            ]
            == 5
            and plan["evidence"][
                "click_cap_10_startup_groups_with_completion_after_first_exceed"
            ]
            == 0
            and plan["evidence"]["click_cap_10_adaptive_groups_hit"] == 2
            and plan["evidence"][
                "click_cap_10_adaptive_actions_after_first_exceed"
            ]
            == 2
            and plan["evidence"][
                "click_cap_10_adaptive_groups_with_completion_after_first_exceed"
            ]
            == 0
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
        "runtime_patch_sha256": patched_runtime_sha256(),
        "compile_errors": compile_errors,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_dev_request": not failed,
        "confirmed_delta_vs_h71": 0.0,
        "claim_boundary": (
            "Composite package, recorded click-loop exposure, and real sandbox "
            "guard behavior only. No remote dev or score exists."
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
    parser.add_argument("--plan", type=Path, default=DEFAULT_PLAN)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(
        args.candidate_dir,
        plan_path=args.plan,
        output=args.output,
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
