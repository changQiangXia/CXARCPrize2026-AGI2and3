"""Build the epistemic lean arm with an observed-goal predicate verifier."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from src.build_arc3_frontier_epistemic_lean_candidate import (
    build_metadata as build_lean_metadata,
    build_notebook as build_lean_notebook,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_memory_goalpred_fork_retry_frontier_epistemic_lean"
)
NOTEBOOK_NAME = "candidate_duck_memory_fork_retry_frontier_epistemic.ipynb"
GOAL_MODULE = ROOT / "src" / "arc3_goal_predicate_verifier.py"
LEAN_MODULE = ROOT / "src" / "arc3_epistemic_controller.py"
RUNTIME_MODULE = ROOT / "src" / "arc3_runtime_postprocess.py"
HARNESS_PATCH = ROOT / "research" / "dprime_harness_changes.patch"
EFFECT_MODEL = (
    ROOT / "models" / "arc3_counterfactual_effect_logistic_v1.json"
)
CLICK_MODEL = ROOT / "models" / "arc3_click_effect_extratrees_v1.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def find_unique(cells: list[dict], predicate) -> int:
    matches = [
        index for index, cell in enumerate(cells) if predicate(source(cell))
    ]
    if len(matches) != 1:
        raise RuntimeError(f"expected exactly one cell, found {len(matches)}")
    return matches[0]


def build_notebook() -> dict:
    notebook = build_lean_notebook()
    cells = copy.deepcopy(notebook["cells"])
    title_index = find_unique(
        cells,
        lambda text: text.startswith(
            "# ARC3 Franzen Deterministic Epistemic Lean Arm"
        ),
    )
    cells[title_index]["source"] = lines(
        "# ARC3 Franzen Lean + Observed Goal Predicate Verifier\n\n"
        "This candidate changes one advisory mechanism relative to the "
        "deterministic epistemic lean arm. The model may write a deterministic "
        "`goal_fn(frame, history) -> bool` and validate it against every "
        "observable transition in the selected level.\n\n"
        "A predicate is ready for planning only when it is true before every "
        "observed level boundary, false on observed non-boundaries, returns a "
        "bool on the current frame, and raises no errors. The helper reports "
        "the earliest counterexample and temporarily removes the snippet's "
        "action entry point while evaluating a predicate, so validation cannot "
        "spend environment actions.\n\n"
        "The frozen model, serving stack, solved-level memory, fork/retry, "
        "frontier evidence, deterministic epistemic tools, prediction gate, "
        "and runtime guards are otherwise identical to the lean arm. Learned "
        "effect and click priors remain disabled.\n"
    )
    epistemic_index = find_unique(
        cells,
        lambda text: text.startswith(
            "%%writefile /kaggle/arc3_epistemic_controller.py\n"
        ),
    )
    cells.insert(
        epistemic_index + 1,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(
                "%%writefile /kaggle/arc3_goal_predicate_verifier.py\n"
                + GOAL_MODULE.read_text(encoding="utf-8")
            ),
        },
    )
    activation_index = find_unique(
        cells,
        lambda text: "ARC3_EPISTEMIC_CONTROLLER" in text
        and "epistemic_controller_status.json" in text
        and "install(" in text,
    )
    activation = r'''
# Install the advisory observed-goal predicate verifier.
import json as _goal_json
import os as _goal_os
import sys as _goal_sys
from pathlib import Path as _GoalPath

_goal_os.environ.setdefault("ARC3_GOAL_PREDICATE_VERIFIER", "1")
_GOAL_ENABLED = (
    _goal_os.environ.get("ARC3_GOAL_PREDICATE_VERIFIER", "1")
    .strip()
    .lower()
    not in {"0", "false", "off", "no"}
)
_goal_sys.path.insert(0, "/kaggle")
import arc3_goal_predicate_verifier as _goal_verifier
import inference.agent.tool_agent as _goal_tool_agent
from inference.agent import python_tool_sandbox as _goal_sandbox

_GOAL_STATUS_PATH = _GoalPath(
    "/kaggle/working/goal_predicate_verifier_status.json"
)
try:
    _GOAL_STATUS = _goal_verifier.install(
        _goal_tool_agent.ToolAgent,
        _goal_sandbox,
        strict=True,
        status_path=_GOAL_STATUS_PATH,
        enabled=_GOAL_ENABLED,
    )
except Exception as _goal_exc:
    _GOAL_STATUS = {
        "installed": False,
        "enabled": True,
        "reason": f"activation_error: {_goal_exc!r}",
    }
    _GOAL_STATUS_PATH.write_text(
        _goal_json.dumps(_GOAL_STATUS, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    raise

print("GOAL_PREDICATE_VERIFIER_STATUS", _GOAL_STATUS, flush=True)
if _GOAL_ENABLED and not _GOAL_STATUS.get("installed"):
    raise RuntimeError(
        f"goal predicate verifier failed to install: {_GOAL_STATUS}"
    )
'''.strip()
    cells.insert(
        activation_index + 1,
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
    metadata = build_lean_metadata()
    metadata["id"] = (
        "intoxicatinglips/"
        "arc3-observed-goal-predicate-epistemic-lean"
    )
    metadata["title"] = "ARC3 Observed Goal Predicate Epistemic Lean"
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
        "base_candidate": (
            "candidate_duck_memory_fork_retry_frontier_epistemic_lean"
        ),
        "base_score": 30.23,
        "single_variable": True,
        "mechanism": [
            "all deterministic frontier evidence and runtime layers",
            "functional object roles and competing goal hypotheses",
            "hierarchical effect lookup and deterministic scene routing",
            "bounded candidate generation and advisory supervisor",
            "observed-history world-model replay verifier",
            "learned effect and click priors embedded but disabled",
            "model-authored goal predicate verified against observed boundaries",
        ],
        "default_switches": {
            "ARC3_EPISTEMIC_CONTROLLER": "1",
            "ARC3_EPISTEMIC_ROLES": "1",
            "ARC3_EPISTEMIC_GOALS": "1",
            "ARC3_EPISTEMIC_ROUTING": "1",
            "ARC3_EPISTEMIC_SUPERVISOR": "1",
            "ARC3_EPISTEMIC_CANDIDATES": "1",
            "ARC3_EPISTEMIC_WORLD_MODEL": "1",
            "ARC3_EPISTEMIC_EFFECT_MODEL": "0",
            "ARC3_EPISTEMIC_CLICK_MODEL": "0",
            "ARC3_SOLVED_LEVEL_MEMORY": "1",
            "ARC3_GOAL_PREDICATE_VERIFIER": "1",
        },
        "goal_predicate_contract": {
            "call": "goal_fn(frame, history) -> bool",
            "minimum_boundaries": 2,
            "minimum_negatives": 10,
            "reports_earliest_counterexample": True,
            "evaluates_current_frame": True,
            "planning_scope": "game_history_cross_level",
            "single_level_scope": "diagnostic_only",
            "requires_current_scope_match": True,
            "actions_blocked_during_evaluation": True,
            "claim": "observed_history_evidence_not_hidden_rule_proof",
        },
        "gates": {
            "matched_control": "ARC3_GOAL_PREDICATE_VERIFIER=0",
            "advisory_only": True,
            "direct_action_call_blocked_during_evaluation": True,
            "prediction_queue_remains_authoritative": True,
            "learned_priors_not_default": True,
            "large_bootstrap_uses_temp_script": True,
            "no_kaggle_polling": True,
            "no_remote_dev_or_submission": True,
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
            "goal_module": {
                "path": str(GOAL_MODULE),
                "sha256": sha256(GOAL_MODULE),
            },
            "epistemic_module": {
                "path": str(LEAN_MODULE),
                "sha256": sha256(LEAN_MODULE),
            },
            "runtime_module": {
                "path": str(RUNTIME_MODULE),
                "sha256": sha256(RUNTIME_MODULE),
            },
            "harness_patch": {
                "path": str(HARNESS_PATCH),
                "sha256": sha256(HARNESS_PATCH),
            },
            "effect_model": {
                "path": str(EFFECT_MODEL),
                "sha256": sha256(EFFECT_MODEL),
            },
            "click_model": {
                "path": str(CLICK_MODEL),
                "sha256": sha256(CLICK_MODEL),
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
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build(args.output, force=args.force),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
