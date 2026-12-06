"""Validate the same-source solved-memory on/off attribution pair."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.validate_arc3_phase_guard_arms import (
    direct_assignments,
    source,
)


DEFAULT_ARMS = ROOT / "kaggle_kernels" / "arc3_memory_attribution_arms"
BASE_DIR = ROOT / "kaggle_kernels" / "candidate_duck_memory"
BASE_NOTEBOOK = BASE_DIR / "candidate_duck_memory.ipynb"
BASE_METADATA = BASE_DIR / "kernel-metadata.json"
MEMORY_MODULE = ROOT / "src" / "solved_level_memory.py"
PUBLIC_SOURCE = (
    ROOT
    / "research"
    / "public_arc3"
    / "dfranzen"
    / "v001__scriptVersionId-354090904"
    / "source.ipynb"
)
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_MEMORY_ATTRIBUTION_READINESS.json"
PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "memory_attribution_4p.json"
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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


def _memory_configs(memory_source: str) -> dict[str, Any]:
    namespace: dict[str, Any] = {}
    exec(
        compile(memory_source, "<memory-module>", "exec"),
        namespace,
    )
    config_class = namespace["MemoryConfig"]
    off = config_class.from_env({"ARC3_SOLVED_LEVEL_MEMORY": "0"})
    on = config_class.from_env({"ARC3_SOLVED_LEVEL_MEMORY": "1"})
    return {
        "off_enabled": bool(off.enabled),
        "on_enabled": bool(on.enabled),
    }


def _memory_install_behavior(memory_source: str) -> dict[str, Any]:
    namespace: dict[str, Any] = {}
    exec(
        compile(memory_source, "<memory-module>", "exec"),
        namespace,
    )
    config_class = namespace["MemoryConfig"]
    install = namespace["install_solved_level_memory"]
    loader = lambda _path: (None, [])

    class OffAgent:
        def analyze(self, *_args, **_kwargs):
            return None

        def _build_user_prompt(self, *_args, **_kwargs):
            return ""

        def _note_history_evicted(self, *_args, **_kwargs):
            return None

        def _trim_messages_for_context(self, messages, *_args, **_kwargs):
            return messages

    class OnAgent(OffAgent):
        pass

    off_status = install(
        OffAgent,
        loader,
        config=config_class.from_env(
            {"ARC3_SOLVED_LEVEL_MEMORY": "0"}
        ),
        strict=True,
    )
    on_status = install(
        OnAgent,
        loader,
        config=config_class.from_env(
            {"ARC3_SOLVED_LEVEL_MEMORY": "1"}
        ),
        strict=True,
    )
    return {
        "off_status": off_status,
        "on_status": on_status,
        "off_patched": bool(
            getattr(OffAgent, "_solved_level_memory_installed", False)
        ),
        "on_patched": bool(
            getattr(OnAgent, "_solved_level_memory_installed", False)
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
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    base_notebook = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    base_metadata = json.loads(BASE_METADATA.read_text(encoding="utf-8"))
    public_notebook = json.loads(
        PUBLIC_SOURCE.read_text(encoding="utf-8")
    )
    loaded = {}
    for arm in ("memory_off", "memory_on"):
        arm_dir = arms_dir / arm
        notebook_path = arm_dir / f"{arm}.ipynb"
        metadata_path = arm_dir / "kernel-metadata.json"
        manifest_path = arm_dir / "candidate_manifest.json"
        loaded[arm] = {
            "notebook": json.loads(
                notebook_path.read_text(encoding="utf-8")
            ),
            "metadata": json.loads(
                metadata_path.read_text(encoding="utf-8")
            ),
            "manifest": json.loads(
                manifest_path.read_text(encoding="utf-8")
            ),
            "notebook_path": notebook_path,
            "metadata_path": metadata_path,
            "manifest_path": manifest_path,
        }
    title_index = _find_single_cell(
        loaded["memory_off"]["notebook"],
        lambda cell: cell.get("cell_type") == "markdown"
        and source(cell).startswith("# ARC3 Memory Attribution:"),
        "arm title",
    )
    activation_index = _find_single_cell(
        loaded["memory_off"]["notebook"],
        lambda cell: 'os.environ["ARC3_SOLVED_LEVEL_MEMORY"]'
        in source(cell)
        and "install_solved_level_memory(" in source(cell),
        "memory activation",
    )
    memory_index = _find_single_cell(
        loaded["memory_off"]["notebook"],
        lambda cell: source(cell).startswith(
            "%%writefile /kaggle/arc3_solved_level_memory.py\n"
        ),
        "memory module",
    )
    base_activation_index = _find_single_cell(
        base_notebook,
        lambda cell: 'os.environ.setdefault("ARC3_SOLVED_LEVEL_MEMORY", "1")'
        in source(cell)
        and "install_solved_level_memory(" in source(cell),
        "base memory activation",
    )
    base_title_index = _find_single_cell(
        base_notebook,
        lambda cell: cell.get("cell_type") == "markdown"
        and source(cell).startswith("# ARC3 Franzen Memory Candidate"),
        "base title",
    )
    arm_diff = [
        index
        for index, (left, right) in enumerate(
            zip(
                loaded["memory_off"]["notebook"]["cells"],
                loaded["memory_on"]["notebook"]["cells"],
                strict=True,
            )
        )
        if left != right
    ]
    memory_source = source(
        loaded["memory_off"]["notebook"]["cells"][memory_index]
    )[len("%%writefile /kaggle/arc3_solved_level_memory.py\n") :]
    behavior = _memory_configs(memory_source)
    install_behavior = _memory_install_behavior(memory_source)
    public_cells = [
        source(cell) for cell in public_notebook["cells"]
    ]
    base_cells = [source(cell) for cell in base_notebook["cells"]]
    source_opcodes = [
        [tag, i1, i2, j1, j2]
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(
            a=public_cells,
            b=base_cells,
            autojunk=False,
        ).get_opcodes()
        if tag != "equal"
    ]
    expected_source_opcodes = [
        ["insert", 0, 0, 0, 1],
        ["replace", 4, 5, 5, 6],
        ["insert", 11, 11, 12, 13],
        ["replace", 12, 13, 14, 15],
        ["insert", 17, 17, 19, 20],
    ]
    arm_reports = {}
    for arm, spec in (("memory_off", "0"), ("memory_on", "1")):
        data = loaded[arm]
        notebook = data["notebook"]
        metadata = data["metadata"]
        manifest = data["manifest"]
        env = direct_assignments(
            source(notebook["cells"][activation_index])
        )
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
        expected_metadata = {
            **base_metadata,
            "id": (
                "intoxicatinglips/arc3-memory-attribution-off"
                if arm == "memory_off"
                else "intoxicatinglips/arc3-memory-attribution-on"
            ),
            "title": matrix["arms"][arm]["title"],
            "code_file": f"{arm}.ipynb",
        }
        checks = {
            "activation_matches_arm": env.get(
                "ARC3_SOLVED_LEVEL_MEMORY"
            )
            == spec,
            "memory_module_exact": memory_source
            == MEMORY_MODULE.read_text(encoding="utf-8"),
            "only_title_module_and_activation_differ_from_base": (
                base_diff
                == [base_title_index, base_activation_index]
            ),
            "metadata_matches": metadata == expected_metadata,
            "manifest_notebook_hash": manifest["files"][
                "notebook_sha256"
            ]
            == sha256(data["notebook_path"]),
            "manifest_metadata_hash": manifest["files"][
                "metadata_sha256"
            ]
            == sha256(data["metadata_path"]),
            "manifest_base_notebook_hash": manifest["files"][
                "base_notebook_sha256"
            ]
            == sha256(BASE_NOTEBOOK),
            "manifest_base_metadata_hash": manifest["files"][
                "base_metadata_sha256"
            ]
            == sha256(BASE_METADATA),
            "manifest_memory_module_hash": manifest["files"][
                "memory_module_sha256"
            ]
            == sha256(MEMORY_MODULE),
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
        "expected_arms": set(matrix["arms"])
        == {"memory_off", "memory_on"},
        "arms_differ_only_title_and_activation": arm_diff
        == [title_index, activation_index],
        "base_hashes_match": matrix["base_artifacts"]
        == {
            "notebook_sha256": sha256(BASE_NOTEBOOK),
            "metadata_sha256": sha256(BASE_METADATA),
            "memory_module_sha256": sha256(MEMORY_MODULE),
        },
        "comparison_is_off_to_on": matrix["comparison"]
        == ["memory_off", "memory_on"],
        "behavior_off_disabled": behavior["off_enabled"] is False,
        "behavior_on_enabled": behavior["on_enabled"] is True,
        "public_dfranzen_diff_shape_matches": source_opcodes
        == expected_source_opcodes,
        "installer_off_does_not_patch": (
            install_behavior["off_status"].get("installed") is False
            and install_behavior["off_status"].get("enabled") is False
            and install_behavior["off_patched"] is False
        ),
        "installer_on_patches_hooks": (
            install_behavior["on_status"].get("installed") is True
            and install_behavior["on_status"].get("enabled") is True
            and install_behavior["on_patched"] is True
        ),
        "plan_status_local_ready": plan.get("status")
        == "local_ready_remote_not_started",
        "plan_matrix_matches": plan["shared"]["matrix"]
        == "kaggle_kernels/arc3_memory_attribution_arms",
        "plan_target_passes_four": (
            plan["shared"]["target_passes_per_arm"] == 4
        ),
        "plan_stage0_gate_present": (
            plan["shared"]["stage0_gate"]
            == "src/arc3_memory_attribution_stage0_gate.py"
            and (ROOT / plan["shared"]["stage0_gate"]).is_file()
        ),
        "plan_result_gate_present": (
            plan["shared"]["result_gate"]
            == "src/arc3_memory_attribution_gate.py"
            and (ROOT / plan["shared"]["result_gate"]).is_file()
        ),
        "plan_stage0_is_one_pass": (
            plan["execution_protocol"]["stage0_passes_per_arm"] == 1
            and plan["execution_protocol"]["stage0_score_gate"] is False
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
        "source_relation": {
            "public_source": str(PUBLIC_SOURCE),
            "memory_v3_source": str(BASE_NOTEBOOK),
            "opcodes": source_opcodes,
        },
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
