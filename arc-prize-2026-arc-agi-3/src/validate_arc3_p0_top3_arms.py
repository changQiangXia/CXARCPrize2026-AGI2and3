"""Validate the minimal P0 top3-on/off arm pair."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc3_top3_action_prior_candidate import (
    MEMORY_MARKER,
    patched_memory_source,
)
from src.validate_arc3_phase_guard_arms import direct_assignments


DEFAULT_ARMS = ROOT / "kaggle_kernels" / "arc3_p0_top3_arms"
BASE_DIR = (
    ROOT
    / "kaggle_kernels"
    / "arc3_minimal_fork_retry_arms"
    / "retry_only"
)
BASE_NOTEBOOK = BASE_DIR / "retry_only.ipynb"
BASE_METADATA = BASE_DIR / "kernel-metadata.json"
BASE_MANIFEST = BASE_DIR / "candidate_manifest.json"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_P0_TOP3_ARMS_READINESS.json"
PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "p0_top3_minimal_4p.json"
)
SETDEFAULT_RE = re.compile(
    r'^os\.environ\.setdefault\("([^"]+)", "([^"]+)"\)$'
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def assignments(text: str) -> dict[str, str]:
    result = {}
    for line in text.splitlines():
        match = SETDEFAULT_RE.fullmatch(line)
        if match:
            result[match.group(1)] = match.group(2)
    return result


def _find_single_cell(
    notebook: dict[str, Any],
    predicate: Any,
    description: str,
) -> int:
    matches = [
        index
        for index, cell in enumerate(notebook["cells"])
        if predicate(cell)
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one {description} cell, found {matches}"
        )
    return matches[0]


def _memory_behavior(memory_source: str) -> dict[str, Any]:
    namespace: dict[str, Any] = {}
    exec(compile(memory_source, "<p0-top3-memory>", "exec"), namespace)
    config_class = namespace["MemoryConfig"]
    render_memory = namespace["render_memory"]
    levels = [
        {
            "level": 1,
            "n_actions": 32,
            "rule": "Move toward the goal and interact with matching objects.",
            "actions": ["RIGHT"] * 11 + ["UP"] * 21,
            "reasoning": "The right edge opened the route.",
        }
    ]
    off = render_memory(
        levels,
        config_class.from_env(
            {
                "ARC3_SOLVED_LEVEL_MEMORY": "1",
                "ARC3_SLM_ACTION_PRIOR": "0",
            }
        ),
    )
    on = render_memory(
        levels,
        config_class.from_env(
            {
                "ARC3_SOLVED_LEVEL_MEMORY": "1",
                "ARC3_SLM_ACTION_PRIOR": "1",
                "ARC3_SLM_ACTION_PRIOR_LIMIT": "3",
                "ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS": "30",
            }
        ),
    )
    marker = "Next-level control candidate prior (evidence, not command):"
    return {
        "off_has_prior": marker in off,
        "on_has_prior": marker in on,
        "on_prior_line": next(
            (line for line in on.splitlines() if marker in line),
            "",
        ),
    }


def validate(
    arms_dir: Path = DEFAULT_ARMS,
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    arms_dir = arms_dir.resolve()
    matrix = json.loads(
        (arms_dir / "matrix_manifest.json").read_text(encoding="utf-8")
    )
    base_notebook = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    base_metadata = json.loads(BASE_METADATA.read_text(encoding="utf-8"))
    base_manifest = json.loads(BASE_MANIFEST.read_text(encoding="utf-8"))
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    patched_memory = patched_memory_source()
    expected_arms = {"top3_off", "top3_on"}
    loaded = {}
    arm_reports = {}
    for arm in expected_arms:
        arm_dir = arms_dir / arm
        notebook_path = arm_dir / f"{arm}.ipynb"
        metadata_path = arm_dir / "kernel-metadata.json"
        manifest_path = arm_dir / "candidate_manifest.json"
        notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        loaded[arm] = {
            "notebook": notebook,
            "metadata": metadata,
            "manifest": manifest,
            "notebook_path": notebook_path,
            "metadata_path": metadata_path,
        }
    memory_index = _find_single_cell(
        loaded["top3_off"]["notebook"],
        lambda cell: source(cell).startswith(MEMORY_MARKER),
        "patched memory module",
    )
    activation_index = _find_single_cell(
        loaded["top3_off"]["notebook"],
        lambda cell: 'os.environ.setdefault("ARC3_SLM_ACTION_PRIOR"'
        in source(cell),
        "top3 activation",
    )
    h14_index = _find_single_cell(
        loaded["top3_off"]["notebook"],
        lambda cell: "HYPOTHESIS_PROBE_STATUS" in source(cell)
        and "install_hypothesis_probe(" in source(cell),
        "H14 activation",
    )
    base_h14_index = _find_single_cell(
        base_notebook,
        lambda cell: "HYPOTHESIS_PROBE_STATUS" in source(cell)
        and "install_hypothesis_probe(" in source(cell),
        "base H14 activation",
    )
    base_h14_env = direct_assignments(
        source(base_notebook["cells"][base_h14_index])
    )
    arm_diff = [
        index
        for index, (left, right) in enumerate(
            zip(
                loaded["top3_off"]["notebook"]["cells"],
                loaded["top3_on"]["notebook"]["cells"],
                strict=True,
            )
        )
        if left != right
    ]
    title_index = _find_single_cell(
        loaded["top3_off"]["notebook"],
        lambda cell: cell.get("cell_type") == "markdown"
        and source(cell).startswith("# ARC3 P0 Top3:"),
        "arm title",
    )
    behavior = _memory_behavior(patched_memory)
    for arm, data in loaded.items():
        notebook = data["notebook"]
        metadata = data["metadata"]
        manifest = data["manifest"]
        manifest_path = arms_dir / arm / "candidate_manifest.json"
        memory_source = source(notebook["cells"][memory_index])[
            len(MEMORY_MARKER) :
        ]
        activation = source(notebook["cells"][activation_index])
        env = assignments(activation)
        h14_env = direct_assignments(
            source(notebook["cells"][h14_index])
        )
        expected_prior = "1" if arm == "top3_on" else "0"
        expected_metadata = {
            **base_metadata,
            "id": (
                "intoxicatinglips/arc3-p0-top3-on"
                if arm == "top3_on"
                else "intoxicatinglips/arc3-p0-top3-off"
            ),
            "title": matrix["arms"][arm]["title"],
            "code_file": f"{arm}.ipynb",
        }
        base_diff = [
            index
            for index, (left, right) in enumerate(
                zip(
                    base_notebook["cells"],
                    notebook["cells"],
                    strict=True,
                )
            )
            if left != right
        ]
        checks = {
            "patched_memory_exact": memory_source == patched_memory,
            "action_prior_matches_arm": env.get(
                "ARC3_SLM_ACTION_PRIOR"
            )
            == expected_prior,
            "prior_limit_is_three": env.get(
                "ARC3_SLM_ACTION_PRIOR_LIMIT"
            )
            == "3",
            "prior_gate_is_thirty": env.get(
                "ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS"
            )
            == "30",
            "h14_switches_match_base": h14_env == base_h14_env,
            "only_staged_cells_differ_from_base": base_diff
            == [title_index, memory_index, activation_index],
            "metadata_matches": metadata == expected_metadata,
            "manifest_notebook_hash": manifest["files"][
                "notebook_sha256"
            ]
            == sha256(data["notebook_path"]),
            "manifest_metadata_hash": manifest["files"][
                "metadata_sha256"
            ]
            == sha256(data["metadata_path"]),
            "manifest_patched_memory_hash": manifest["files"][
                "patched_memory_sha256"
            ]
            == hashlib.sha256(
                patched_memory.encode("utf-8")
            ).hexdigest(),
            "manifest_base_notebook_hash": manifest["files"][
                "base_notebook_sha256"
            ]
            == sha256(BASE_NOTEBOOK),
            "manifest_base_metadata_hash": manifest["files"][
                "base_metadata_sha256"
            ]
            == sha256(BASE_METADATA),
            "manifest_exists": manifest_path.is_file(),
            "private_kernel": bool(metadata.get("is_private")),
            "gpu_enabled": bool(metadata.get("enable_gpu")),
            "internet_disabled": not bool(metadata.get("enable_internet")),
            "correct_competition": metadata.get("competition_sources")
            == ["arc-prize-2026-arc-agi-3"],
            "no_submission_call": "competition_submit"
            not in "\n".join(source(cell) for cell in notebook["cells"]),
        }
        failed = [name for name, ok in checks.items() if not ok]
        arm_reports[arm] = {
            "checks": checks,
            "failed": failed,
            "ok": not failed,
        }
    matrix_checks = {
        "expected_arms": set(matrix["arms"]) == expected_arms,
        "arms_differ_only_title_and_activation": arm_diff
        == [title_index, activation_index],
        "base_hashes_match": matrix["base_artifacts"]
        == {
            "notebook_sha256": sha256(BASE_NOTEBOOK),
            "metadata_sha256": sha256(BASE_METADATA),
            "patched_memory_sha256": hashlib.sha256(
                patched_memory.encode("utf-8")
            ).hexdigest(),
        },
        "comparison_is_off_to_on": matrix.get("comparison")
        == ["top3_off", "top3_on"],
        "fixed_retry_present": matrix["fixed"].get(
            "ARC3_HP_LEVEL1_RETRY"
        )
        == "1"
        and matrix["fixed"].get("ARC3_HP_LEVEL1_RETRY_ACTIONS") == "140",
        "fixed_fork_off": matrix["fixed"].get("ARC3_HP_EARLY_FORK")
        == "0",
        "behavior_off_has_no_prior": not behavior["off_has_prior"],
        "behavior_on_has_top3_prior": (
            behavior["on_has_prior"]
            and behavior["on_prior_line"].endswith("UP, RIGHT")
        ),
        "prior_telemetry_embedded": (
            "SOLVED_LEVEL_MEMORY action_prior active" in patched_memory
            and 'f"candidates={prior}"' in patched_memory
        ),
        "plan_status_local_ready": plan.get("status")
        == "local_ready_remote_not_started",
        "plan_matrix_matches": plan["shared"]["matrix"]
        == "kaggle_kernels/arc3_p0_top3_arms",
        "plan_target_passes_four": (
            plan["shared"]["target_passes_per_arm"] == 4
        ),
        "plan_result_gate_present": (
            plan["shared"]["result_gate"] == "src/arc3_p0_top3_gate.py"
            and (ROOT / plan["shared"]["result_gate"]).is_file()
        ),
        "plan_stage0_gate_present": (
            plan["shared"]["stage0_gate"]
            == "src/arc3_p0_top3_stage0_gate.py"
            and (ROOT / plan["shared"]["stage0_gate"]).is_file()
        ),
        "plan_stage0_is_one_pass": (
            plan["execution_protocol"]["stage0_passes_per_arm"] == 1
            and plan["execution_protocol"]["stage0_score_gate"] is False
        ),
        "plan_stage1_reuses_stage0": (
            plan["execution_protocol"][
                "stage1_total_passes_per_arm_if_stage0_passes"
            ]
            == 4
            and plan["execution_protocol"]["reuse_stage0_pass"] is True
        ),
        "plan_fixed_retry": (
            plan["fixed"]["ARC3_HP_LEVEL1_RETRY"] == "1"
            and plan["fixed"]["ARC3_HP_LEVEL1_RETRY_ACTIONS"] == "140"
        ),
        "plan_fixed_prior_contract": (
            plan["fixed"]["ARC3_SLM_ACTION_PRIOR_LIMIT"] == "3"
            and plan["fixed"]["ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS"] == "30"
        ),
        "all_arms_pass": all(row["ok"] for row in arm_reports.values()),
    }
    failed = [
        f"{arm}:{name}"
        for arm, row in arm_reports.items()
        for name in row["failed"]
    ]
    failed.extend(
        name for name, ok in matrix_checks.items() if not ok
    )
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "arms_dir": str(arms_dir),
        "arm_reports": arm_reports,
        "matrix_checks": matrix_checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_local_ab": not failed,
        "ready_for_remote_dev": False,
        "remote_dev_blocker": (
            "Matched model passes and explicit user approval are required."
        ),
    }
    target = output or DEFAULT_OUTPUT
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--arms", type=Path, default=DEFAULT_ARMS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(args.arms, output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
