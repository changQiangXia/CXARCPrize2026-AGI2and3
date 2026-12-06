"""Build the goal-first epistemic extension of the ARC3 frontier candidate."""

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

from src.build_arc3_frontier_controller_candidate import (
    build_metadata as build_frontier_metadata,
    build_notebook as build_frontier_notebook,
)


OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_memory_fork_retry_frontier_epistemic"
)
NOTEBOOK_NAME = "candidate_duck_memory_fork_retry_frontier_epistemic.ipynb"
EPISTEMIC_MODULE = ROOT / "src" / "arc3_epistemic_controller.py"
EFFECT_MODEL = (
    ROOT / "models" / "arc3_counterfactual_effect_logistic_v1.json"
)
CLICK_MODEL = ROOT / "models" / "arc3_click_effect_extratrees_v1.json"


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


def click_model_payload() -> dict:
    raw = json.loads(CLICK_MODEL.read_text(encoding="utf-8"))
    return {
        key: raw[key]
        for key in (
            "schema_version",
            "created_at",
            "model",
            "training_records",
            "feature_names",
            "trees",
            "training_policy",
            "claim_boundary",
        )
    }


def find_unique(cells: list[dict], predicate) -> int:
    matches = [
        index for index, cell in enumerate(cells) if predicate(source(cell))
    ]
    if len(matches) != 1:
        raise RuntimeError(f"expected exactly one cell, found {len(matches)}")
    return matches[0]


def build_notebook() -> dict:
    notebook = build_frontier_notebook()
    cells = copy.deepcopy(notebook["cells"])
    title_index = find_unique(
        cells,
        lambda text: text.startswith("# ARC3 Franzen Frontier Controller"),
    )
    cells[title_index]["source"] = lines(
        "# ARC3 Franzen Goal-First Epistemic Frontier\n\n"
        "This candidate preserves the frozen Franzen/Duck/Qwen serving stack, "
        "solved-level memory, level-1 fork and retry, lossless evidence, "
        "prediction-checked queues, and reversible runtime guards. It adds the "
        "next observable-state layer from the 2026-10-25 research bundle:\n\n"
        "- a functional role table inferred from object-relative motion and "
        "observed action effects;\n"
        "- competing goal hypotheses with evidence IDs and discriminating "
        "probe guidance;\n"
        "- exact-to-coarse hierarchical effect lookup and forecasts;\n"
        "- a bounded candidate generator over current legal actions and "
        "role-ranked click targets;\n"
        "- an advisory BOOTSTRAP/EXPLORE/EXPLOIT/RECOVER/FINALIZE supervisor.\n\n"
        "Every helper is advisory. None can execute an action, reset a game, "
        "promote a lookup to a permanent rule, or bypass prediction checks. "
        "No remote dev run or submission is performed by the notebook.\n"
    )
    runtime_module_index = find_unique(
        cells,
        lambda text: text.startswith(
            "%%writefile /kaggle/arc3_runtime_postprocess.py\n"
        ),
    )
    cells.insert(
        runtime_module_index + 1,
        module_cell(
            "arc3_epistemic_controller.py",
            EPISTEMIC_MODULE.read_text(encoding="utf-8"),
        ),
    )
    epistemic_module_index = find_unique(
        cells,
        lambda text: text.startswith(
            "%%writefile /kaggle/arc3_epistemic_controller.py\n"
        ),
    )
    cells.insert(
        epistemic_module_index + 1,
        module_cell(
            "arc3_click_effect_model.json",
            json.dumps(
                click_model_payload(),
                separators=(",", ":"),
                sort_keys=True,
            ),
        ),
    )
    frontier_activation = find_unique(
        cells,
        lambda text: "_FRONTIER_STATUS" in text
        and "frontier_controller_install.json" in text,
    )
    activation = r'''
# Install advisory goal-first tools after the evidence/runtime controller.
import json as _epistemic_json
import os as _epistemic_os
import sys as _epistemic_sys
from pathlib import Path as _EpistemicPath

_epistemic_os.environ.setdefault("ARC3_EPISTEMIC_CONTROLLER", "1")
_epistemic_os.environ.setdefault("ARC3_EPISTEMIC_ROLES", "1")
_epistemic_os.environ.setdefault("ARC3_EPISTEMIC_GOALS", "1")
_epistemic_os.environ.setdefault("ARC3_EPISTEMIC_ROUTING", "1")
_epistemic_os.environ.setdefault("ARC3_EPISTEMIC_SUPERVISOR", "1")
_epistemic_os.environ.setdefault("ARC3_EPISTEMIC_CANDIDATES", "1")
_epistemic_os.environ.setdefault("ARC3_EPISTEMIC_WORLD_MODEL", "1")
_epistemic_os.environ.setdefault("ARC3_EPISTEMIC_EFFECT_MODEL", "1")
_epistemic_os.environ.setdefault("ARC3_EPISTEMIC_CLICK_MODEL", "1")
_epistemic_os.environ.setdefault(
    "ARC3_EPISTEMIC_CLICK_MODEL_PATH",
    "/kaggle/arc3_click_effect_model.json",
)
_epistemic_os.environ.setdefault("ARC3_EPISTEMIC_ROLE_WINDOW", "32")
_epistemic_os.environ.setdefault("ARC3_EPISTEMIC_MAX_PROMPT_CHARS", "2500")

def _epistemic_enabled(name):
    return _epistemic_os.environ.get(name, "1").strip().lower() not in {
        "0", "false", "off", "no",
    }

_epistemic_sys.path.insert(0, "/kaggle")
import arc3_epistemic_controller as _epistemic
import inference.agent.tool_agent as _epistemic_tool_agent

if _epistemic_enabled("ARC3_EPISTEMIC_CONTROLLER"):
    _EPISTEMIC_STATUS = _epistemic.install(
        _epistemic_tool_agent.ToolAgent,
        strict=True,
        status_path=_EpistemicPath(
            "/kaggle/working/epistemic_controller_install.json"
        ),
    )
else:
    _EPISTEMIC_STATUS = {
        "installed": False,
        "enabled": False,
        "reason": "disabled_by_config",
    }

_EpistemicPath("/kaggle/working/epistemic_controller_status.json").write_text(
    _epistemic_json.dumps(_EPISTEMIC_STATUS, indent=2, sort_keys=True) + "\n",
    encoding="utf-8",
)
print("ARC3_EPISTEMIC_CONTROLLER_STATUS", _EPISTEMIC_STATUS, flush=True)
if _epistemic_enabled("ARC3_EPISTEMIC_CONTROLLER") and not _EPISTEMIC_STATUS.get("installed"):
    raise RuntimeError(f"epistemic controller failed to install: {_EPISTEMIC_STATUS}")
'''.strip()
    cells.insert(
        frontier_activation + 1,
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
    metadata = build_frontier_metadata()
    metadata["id"] = (
        "intoxicatinglips/"
        "arc3-franzen-goal-first-epistemic-frontier"
    )
    metadata["title"] = "ARC3 Franzen Goal-First Epistemic Frontier"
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
        "base_candidate": "candidate_duck_memory_fork_retry_frontier",
        "base_score": 30.23,
        "mechanism": [
            "all frozen ARC3 frontier-controller layers",
            "functional object-role hypotheses from relative motion evidence",
            "competing evidence-linked goal hypotheses",
            "exact-to-coarse hierarchical action-effect lookup",
            "bounded legal-action and click-target candidate generation",
            "advisory five-phase supervisor without autonomous reset or stop",
            "observable transition-model replay verifier",
            "official-public counterfactual effect safety prior",
            "official-public counterfactual click-target safety prior",
        ],
        "switches": {
            "epistemic_controller": "ARC3_EPISTEMIC_CONTROLLER",
            "object_roles": "ARC3_EPISTEMIC_ROLES",
            "goal_hypotheses": "ARC3_EPISTEMIC_GOALS",
            "hierarchical_lookup": "ARC3_EPISTEMIC_ROUTING",
            "supervisor": "ARC3_EPISTEMIC_SUPERVISOR",
            "candidate_generation": "ARC3_EPISTEMIC_CANDIDATES",
            "world_model_verifier": "ARC3_EPISTEMIC_WORLD_MODEL",
            "counterfactual_effect_model": "ARC3_EPISTEMIC_EFFECT_MODEL",
            "counterfactual_click_model": "ARC3_EPISTEMIC_CLICK_MODEL",
        },
        "gates": {
            "model_and_serving_frozen": True,
            "advisory_tools_cannot_execute_actions": True,
            "lookup_is_not_permanent_truth": True,
            "goal_hypotheses_require_observable_evidence": True,
            "supervisor_cannot_autonomously_reset_or_stop": True,
            "simulator_guided_planning_requires_exact_observed_replay": True,
            "effect_model_is_goal_agnostic_safety_prior_only": True,
            "click_model_is_goal_agnostic_target_prior_only": True,
            "prediction_queue_remains_authoritative": True,
            "no_game_source_or_hidden_state_access": True,
            "no_kaggle_polling": True,
            "no_remote_dev_or_submission": True,
        },
        "status_artifacts": {
            "controller_install": (
                "/kaggle/working/epistemic_controller_install.json"
            ),
            "controller_status": (
                "/kaggle/working/epistemic_controller_status.json"
            ),
            "frontier_install": (
                "/kaggle/working/frontier_controller_install.json"
            ),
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
            "epistemic_module": {
                "path": str(EPISTEMIC_MODULE),
                "sha256": sha256(EPISTEMIC_MODULE),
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
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    print(json.dumps(build(args.output, force=args.force), indent=2))


if __name__ == "__main__":
    main()
