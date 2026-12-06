"""Build the strongest local ARC3 frontier-controller candidate."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc3_fork_retry_stack_candidate import (
    build_metadata as build_base_metadata,
    build_notebook as build_base_notebook,
)


OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "candidate_duck_memory_fork_retry_frontier"
)
NOTEBOOK_NAME = "candidate_duck_memory_fork_retry_frontier.ipynb"
EPISODIC_MODULE = ROOT / "src" / "arc3_episodic_controller.py"
PREDICTION_MODULE = ROOT / "src" / "arc3_prediction_gate.py"
RUNTIME_MODULE = ROOT / "src" / "arc3_runtime_postprocess.py"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


def lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def module_cell(filename: str, text: str) -> dict:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": lines(f"%%writefile /kaggle/{filename}\n{text}"),
    }


def find_unique(cells: list[dict], predicate) -> int:
    matches = [
        index for index, cell in enumerate(cells) if predicate(source(cell))
    ]
    if len(matches) != 1:
        raise RuntimeError(f"expected exactly one cell, found {len(matches)}")
    return matches[0]


def build_notebook() -> dict:
    notebook = build_base_notebook()
    cells = copy.deepcopy(notebook["cells"])
    title_index = find_unique(
        cells,
        lambda text: text.startswith(
            "# ARC3 Franzen Memory + Early Fork + Level-1 Retry Stack"
        ),
    )
    cells[title_index]["source"] = lines(
        "# ARC3 Franzen Frontier Controller\n\n"
        "This candidate preserves the frozen Franzen/Duck/Qwen serving stack, "
        "solved-level memory, the eight-action level-1 fork, the one-shot "
        "140-action RESET retry, and the existing operator evidence. It adds "
        "only observable-state control layers:\n\n"
        "- a lossless per-game transition/frame ledger with stable evidence IDs;\n"
        "- sandbox helpers for history search, frame inspection, exact pixel "
        "readout, state-action lookup, and deterministic route hints;\n"
        "- an evidence-linked playbook that survives context compaction and "
        "invalidates unverified/level-specific facts;\n"
        "- prediction-checked queues: a single action may be exploratory, while "
        "multi-action queues require a prediction per step and stop at the "
        "first mismatch, no-op/HUD-only effect, level transition, or terminal;\n"
        "- reversible immediate no-op/HUD repeat guards and a first-action "
        "fallback deadline.\n\n"
        "Every layer has a matched off switch. No remote dev run or submission "
        "is performed by the notebook.\n"
    )
    insert_after = find_unique(
        cells,
        lambda text: text.startswith(
            "%%writefile /kaggle/arc3_state_evidence.py\n"
        ),
    )
    modules = [
        module_cell(
            "arc3_episodic_controller.py",
            EPISODIC_MODULE.read_text(encoding="utf-8"),
        ),
        module_cell(
            "arc3_prediction_gate.py",
            PREDICTION_MODULE.read_text(encoding="utf-8"),
        ),
        module_cell(
            "arc3_runtime_postprocess.py",
            RUNTIME_MODULE.read_text(encoding="utf-8"),
        ),
    ]
    cells[insert_after + 1 : insert_after + 1] = modules

    activation_anchor = find_unique(
        cells,
        lambda text: "install_hypothesis_probe(" in text
        and "HYPOTHESIS_PROBE_STATUS" in text,
    )
    activation = r'''
# Install observable-state control layers after the memory/probe stack.
import json as _frontier_json
import os as _frontier_os
import sys as _frontier_sys
from pathlib import Path as _FrontierPath

os.environ.setdefault("ARC3_PREDICTION_GATE", "1")
os.environ.setdefault("ARC3_QUEUE_BARRIER_POLICY", "hud_only")
os.environ.setdefault("ARC3_EPISODIC_MEMORY", "1")
os.environ.setdefault(
    "ARC3_EPISODIC_STORE_ROOT",
    "/kaggle/working/episodic_store",
)
os.environ.setdefault(
    "ARC3_EPISODIC_METRICS_ROOT",
    "/kaggle/working/episodic_metrics",
)
os.environ.setdefault("ARC3_RUNTIME_POSTPROCESS", "1")
os.environ.setdefault("ARC3_IMMEDIATE_REPEAT_LATCH", "1")
os.environ.setdefault("ARC3_FIRST_ACTION_GUARD", "1")
os.environ.setdefault("ARC3_FIRST_ACTION_DEADLINE_SECONDS", "1800")
os.environ.setdefault("ARC3_MAX_NO_ACTION_TURNS", "2")
os.environ.setdefault("ARC3_NOOP_REPEAT_GUARD", "1")
os.environ.setdefault("ARC3_REPEAT_STATE_GUARD", "1")
os.environ.setdefault("ARC3_GUARDS_FROM_LEVEL", "2")

_frontier_sys.path.insert(0, "/kaggle")
import arc3_episodic_controller as _episodic
import arc3_prediction_gate as _prediction
import arc3_runtime_postprocess as _runtime
import inference.agent.tool_agent as _frontier_tool_agent
from inference.agent.runtime_state import load_runtime_state as _frontier_load_state

def _frontier_enabled(name):
    return os.environ.get(name, "1").strip().lower() not in {
        "0", "false", "off", "no",
    }

_PREDICTION_ENABLED = _frontier_enabled("ARC3_PREDICTION_GATE")
_EPISODIC_ENABLED = _frontier_enabled("ARC3_EPISODIC_MEMORY")
_RUNTIME_ENABLED = _frontier_enabled("ARC3_RUNTIME_POSTPROCESS")
_SANDBOX_CLEANUP_STATUS = _runtime.install_sandbox_process_cleanup()

if _PREDICTION_ENABLED:
    _PREDICTION_STATUS = _prediction.install(
        status_path=_FrontierPath("/kaggle/working/prediction_gate_status.json"),
        metrics_path=_FrontierPath("/kaggle/working/prediction_gate_metrics.json"),
    )
    _PREDICTION_SELF_TEST = _prediction.run_self_test()
else:
    _PREDICTION_STATUS = {
        "installed": False,
        "enabled": False,
        "reason": "disabled_by_config",
    }
    _PREDICTION_SELF_TEST = {"ok": True, "skipped": True}

if _EPISODIC_ENABLED:
    _EPISODIC_STATUS = _episodic.install(
        _frontier_tool_agent.ToolAgent,
        _frontier_load_state,
        strict=True,
        status_path=_FrontierPath("/kaggle/working/episodic_install_status.json"),
    )
else:
    _EPISODIC_STATUS = {
        "installed": False,
        "enabled": False,
        "reason": "disabled_by_config",
    }

if _RUNTIME_ENABLED:
    _RUNTIME_STATUS = _runtime.install(
        _frontier_tool_agent.ToolAgent,
        strict=True,
        status_path=_FrontierPath("/kaggle/working/runtime_postprocess_status.json"),
    )
else:
    _RUNTIME_STATUS = {
        "installed": False,
        "enabled": False,
        "reason": "disabled_by_config",
    }
_FRONTIER_STATUS = {
    "prediction_gate": _PREDICTION_STATUS,
    "prediction_self_test": _PREDICTION_SELF_TEST,
    "episodic_controller": _EPISODIC_STATUS,
    "runtime_postprocess": _RUNTIME_STATUS,
    "sandbox_process_cleanup": _SANDBOX_CLEANUP_STATUS,
}
_FrontierPath("/kaggle/working/frontier_controller_install.json").write_text(
    _frontier_json.dumps(_FRONTIER_STATUS, indent=2, sort_keys=True) + "\n",
    encoding="utf-8",
)
print("ARC3_FRONTIER_CONTROLLER_STATUS", _FRONTIER_STATUS, flush=True)
if _PREDICTION_ENABLED and not _PREDICTION_STATUS.get("installed"):
    raise RuntimeError(f"prediction gate failed to install: {_PREDICTION_STATUS}")
if _PREDICTION_ENABLED and not _PREDICTION_SELF_TEST.get("ok"):
    raise RuntimeError(f"prediction gate self-test failed: {_PREDICTION_SELF_TEST}")
if _EPISODIC_ENABLED and not _EPISODIC_STATUS.get("installed"):
    raise RuntimeError(f"episodic controller failed to install: {_EPISODIC_STATUS}")
if _RUNTIME_ENABLED and not _RUNTIME_STATUS.get("installed"):
    raise RuntimeError(f"runtime postprocess failed to install: {_RUNTIME_STATUS}")
'''.strip()
    cells.insert(
        activation_anchor + 1,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(activation + "\n"),
        },
    )
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict:
    metadata = build_base_metadata()
    metadata["id"] = (
        "intoxicatinglips/arc3-franzen-memory-fork-retry-frontier-controller"
    )
    metadata["title"] = "ARC3 Franzen Frontier Evidence Controller"
    metadata["code_file"] = NOTEBOOK_NAME
    return metadata


def build(output_dir: Path = OUTPUT_DIR, *, force: bool = False) -> dict:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    manifest_path = output_dir / "candidate_manifest.json"
    if not force and any(
        path.exists()
        for path in (notebook_path, metadata_path, manifest_path)
    ):
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    notebook = build_notebook()
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "base_candidate": "candidate_duck_memory_fork_retry_stack",
        "base_score": 30.23,
        "mechanism": [
            "solved-level memory",
            "eight-action level-1 goal fork",
            "one-shot 140-action level-1 RESET retry",
            "operator/action-effect evidence",
            "lossless frame and transition ledger with stable evidence IDs",
            "programmatic history search and exact pixel inspection",
            "evidence-linked playbook with level invalidation",
            "prediction-checked action queues",
            "reversible no-op/HUD immediate-repeat latch",
            "exact-state no-op guard and same-snippet repeat-state guard",
            "first-action fallback deadline",
        ],
        "switches": {
            "hypothesis_probe": "ARC3_HYPOTHESIS_PROBE",
            "prediction_gate": "ARC3_PREDICTION_GATE",
            "episodic_memory": "ARC3_EPISODIC_MEMORY",
            "runtime_postprocess": "ARC3_RUNTIME_POSTPROCESS",
            "immediate_repeat_latch": "ARC3_IMMEDIATE_REPEAT_LATCH",
            "noop_repeat_guard": "ARC3_NOOP_REPEAT_GUARD",
            "repeat_state_guard": "ARC3_REPEAT_STATE_GUARD",
            "first_action_guard": "ARC3_FIRST_ACTION_GUARD",
        },
        "gates": {
            "verified_playbook_claim_requires_real_transition_id": True,
            "level_specific_playbook_facts_invalidated_on_level_change": True,
            "single_exploratory_action_prediction_optional": True,
            "multi_action_queue_requires_prediction_per_step": True,
            "queue_stops_on_mismatch_hud_transition_or_terminal": True,
            "queue_barrier_policy": "hud_only",
            "matched_noop_remains_recoverable": True,
            "same_action_latch_is_reversible": True,
            "first_action_fallback_uses_only_current_legal_actions": True,
            "no_kaggle_polling": True,
            "no_remote_dev_or_submission": True,
        },
        "status_artifacts": {
            "install": "/kaggle/working/frontier_controller_install.json",
            "prediction": "/kaggle/working/prediction_gate_status.json",
            "prediction_metrics": "/kaggle/working/prediction_gate_metrics.json",
            "episodic": "/kaggle/working/episodic_install_status.json",
            "runtime": "/kaggle/working/runtime_postprocess_status.json",
            "episodic_store": "/kaggle/working/episodic_store",
            "episodic_metrics": "/kaggle/working/episodic_metrics",
        },
        "files": {
            "notebook": {
                "path": str(notebook_path),
                "sha256": sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path),
                "sha256": sha256(metadata_path),
            },
            "episodic_module": {
                "path": str(EPISODIC_MODULE),
                "sha256": sha256(EPISODIC_MODULE),
            },
            "prediction_module": {
                "path": str(PREDICTION_MODULE),
                "sha256": sha256(PREDICTION_MODULE),
            },
            "runtime_module": {
                "path": str(RUNTIME_MODULE),
                "sha256": sha256(RUNTIME_MODULE),
            },
        },
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build(args.output_dir, force=args.force), indent=2))


if __name__ == "__main__":
    main()
