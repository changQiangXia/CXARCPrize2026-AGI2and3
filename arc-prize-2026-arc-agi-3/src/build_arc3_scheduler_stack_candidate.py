"""Build the stacked operator plus level-1 scheduler candidate."""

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

from src.build_arc3_operator_stack_candidate import (
    build_metadata as build_operator_stack_metadata,
    build_notebook as build_operator_stack_notebook,
)


OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "candidate_duck_memory_scheduler_stack"
)
NOTEBOOK_NAME = "candidate_duck_memory_scheduler_stack.ipynb"
PROBE_MODULE = ROOT / "src" / "arc3_operator_stack_probe.py"
EVIDENCE_MODULE = ROOT / "src" / "arc3_state_evidence_v2.py"
PRIORITY_MODULE = ROOT / "src" / "arc3_level1_priority.py"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


def lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def build_notebook() -> dict:
    notebook = build_operator_stack_notebook()
    cells = copy.deepcopy(notebook["cells"])
    titles = [
        cell
        for cell in cells
        if source(cell).startswith(
            "# ARC3 Franzen Memory + Operator Stack Candidate"
        )
    ]
    if len(titles) != 1:
        raise RuntimeError(
            "operator-stack title must occur exactly once"
        )
    titles[0]["source"] = lines(
        "# ARC3 Franzen Memory + Operator + Coverage Scheduler\n\n"
        "This candidate preserves the exact `dfranzen` v1 base, the "
        "solved-level-memory layer, and the earlier hypothesis-probe recovery "
        "operators. It stacks one conservative scheduler trick on top: for "
        "level 1 only, the first 75 actions cannot fall below priority 250. "
        "This protects fresh-game discovery without changing later-level "
        "priority or the number of active streams.\n\n"
        "The operator stack keeps the early level-1 goal fork, mixed "
        "control/click branch, and two-probe-per-level cap. Each layer has an "
        "independent off switch for matched A/B testing.\n"
    )
    priority_text = PRIORITY_MODULE.read_text(encoding="utf-8")
    priority_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": lines(
            "%%writefile /kaggle/arc3_level1_priority.py\n"
            + priority_text
        ),
    }
    evidence_cells = [
        index
        for index, cell in enumerate(cells)
        if source(cell).startswith(
            "%%writefile /kaggle/arc3_state_evidence.py\n"
        )
    ]
    if len(evidence_cells) != 1:
        raise RuntimeError(
            "state evidence module cell must occur exactly once"
        )
    cells.insert(evidence_cells[0] + 1, priority_cell)
    activation_source = """
# Install the bounded level-1 priority floor after all scheduler imports.
import sys as _l1p_sys
from pathlib import Path as _L1PPath

_l1p_sys.path.insert(0, "/kaggle")
import arc3_level1_priority as _l1p
import inference.agent.priority_scheduler as _l1p_scheduler
import inference.agent.tool_agent as _l1p_tool_agent
import inference.framework.solver as _l1p_solver

os.environ.setdefault("ARC3_LEVEL1_PRIORITY_FLOOR", "1")
_L1P_CONFIG = _l1p.Level1PriorityConfig.from_env()
_L1P_STATUS_PATH = _L1PPath("/kaggle/working/level1_priority_status.json")
_L1P_STATUS = _l1p.install_level1_priority_floor(
    [_l1p_scheduler, _l1p_tool_agent, _l1p_solver],
    config=_L1P_CONFIG,
    status_path=_L1P_STATUS_PATH,
)
print("LEVEL1_PRIORITY_STATUS", _L1P_STATUS, flush=True)
if _L1P_CONFIG.enabled and not _L1P_STATUS.get("installed"):
    raise RuntimeError(
        f"level-1 priority floor failed to install: {_L1P_STATUS}"
    )
""".strip()
    activations = [
        index
        for index, cell in enumerate(cells)
        if "HYPOTHESIS_PROBE_STATUS" in source(cell)
        and "install_hypothesis_probe" in source(cell)
    ]
    if len(activations) != 1:
        raise RuntimeError(
            "hypothesis probe activation cell must occur exactly once"
        )
    cells.insert(
        activations[0] + 1,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(activation_source + "\n"),
        },
    )
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict:
    metadata = build_operator_stack_metadata()
    metadata["id"] = (
        "intoxicatinglips/arc3-franzen-memory-scheduler-stack-candidate"
    )
    metadata["title"] = "ARC3 Franzen Operator and Coverage Scheduler Stack"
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
        "base_candidate": "candidate_duck_memory",
        "base_public_score": 30.23,
        "mechanism": (
            "bounded level-1 scheduler priority floor for the first 75 "
            "actions, "
            "one once-per-game level-1 early goal fork after four actions, "
            "one contradiction retry after a no-op/HUD-only probe, "
            "mixed-modality exposure of two controls plus one secondary click, "
            "last-click persistence and changed-region click fallback, "
            "completion-first persistent-cycle and stagnation checkpoints, "
            "state-conditioned stable-control continuation, compiled "
            "action-effect operators, spatial-repeat click targeting, "
            "unique same-shape click successors, INTERACT-guarded "
            "mixed-modality targeting, deterministic grid evidence, "
            "probe-outcome feedback, compact carryover, and one-action probe"
        ),
        "control_switch": "ARC3_HYPOTHESIS_PROBE=0",
        "candidate_switch": "ARC3_HYPOTHESIS_PROBE=1",
        "matched_fork_control": "ARC3_HP_EARLY_FORK=0",
        "matched_fork_treatment": "ARC3_HP_EARLY_FORK=1",
        "matched_mixed_click_control": "ARC3_HP_MIXED_CLICK=0",
        "matched_mixed_click_treatment": "ARC3_HP_MIXED_CLICK=1",
        "matched_scheduler_control": "ARC3_LEVEL1_PRIORITY_FLOOR=0",
        "matched_scheduler_treatment": "ARC3_LEVEL1_PRIORITY_FLOOR=1",
        "trigger_policy": {
            "level1_priority_floor": True,
            "level1_priority_value": 250,
            "level1_priority_actions": 75,
            "context_drain": True,
            "early_fork": True,
            "early_fork_actions": 4,
            "early_fork_retry_after_failure": True,
            "early_fork_scope": "level_1_only",
            "mixed_control_click_exposure": True,
            "mixed_control_count": 2,
            "mixed_click_count": 1,
            "mixed_click_requires_safe_state": True,
            "mixed_click_requires_interact_unavailable": True,
            "click_priority": [
                "repeat click target",
                "unique same-shape successor",
                "persist last click coordinate",
                "nearest gameplay change",
                "largest per color",
            ],
            "second_click_deployed": False,
            "no_progress_actions": 50,
            "repeat_actions": 180,
            "persistent_cycle": True,
            "cycle_min_actions": 8,
            "cycle_confirmations": 4,
            "action_effect_compiler": True,
            "action_effect_window": 32,
            "max_action_effect_chars": 420,
            "inverse_control_inference": True,
            "control_first_modality": True,
            "max_control_probes": 2,
            "max_click_probes": 1,
            "click_operator": (
                "non-HUD components with spatial-repeat continuation"
            ),
            "max_click_repeat_distance": 16,
            "exclude_border_hud_components": True,
            "allow_compact_border_objects": True,
            "last_click_modality_priority": (
                "repeat or unique same-shape successor only when INTERACT is "
                "unavailable and state is safe"
            ),
            "unique_same_shape_successor": True,
            "probe_priority": [
                "continue stable control unless cycle/HUD/noop",
                "mixed",
                "changes",
                "inferred",
                "untried",
            ],
            "probe_feedback": True,
            "max_probes_per_level": 2,
            "new_level": False,
            "carry_checkpoint": True,
            "max_carry_chars": 250,
            "evidence": True,
            "max_evidence_chars": 1_600,
            "repeat_guard": True,
        },
        "status_artifact": (
            "/kaggle/working/hypothesis_probe_install_status.json"
        ),
        "scheduler_status_artifact": (
            "/kaggle/working/level1_priority_status.json"
        ),
        "per_game_metrics_dir": (
            "/kaggle/working/hypothesis_probe_metrics"
        ),
        "source_audit": (
            "research/ARC3_MIXED_ROUTE_MODALITY_AUDIT.md"
        ),
        "skyfall_operator_audit": (
            "research/SKYFALL_OPERATOR_COUNTERFACTUAL_V2.md"
        ),
        "evidence_audit": (
            "research/ARC3_STATE_EVIDENCE_AUDIT_20261024.md"
        ),
        "ranking_audit": (
            "research/ARC3_OPTIMAL_ROUTE_RANKING_AUDIT.md"
        ),
        "click_operator_audit": (
            "research/ARC3_CLICK_OPERATOR_AUDIT.md"
        ),
        "mixed_modality_audit": (
            "research/ARC3_CLICK_OPERATOR_MIXED_AUDIT.md"
        ),
        "click_ranker_audit": (
            "research/ARC3_CLICK_RANKER_AUDIT.md"
        ),
        "files": {
            "notebook": {
                "path": str(notebook_path),
                "sha256": sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path),
                "sha256": sha256(metadata_path),
            },
            "hypothesis_probe_module": {
                "path": str(PROBE_MODULE),
                "sha256": sha256(PROBE_MODULE),
            },
            "state_evidence_module": {
                "path": str(EVIDENCE_MODULE),
                "sha256": sha256(EVIDENCE_MODULE),
            },
            "early_fork_audit": {
                "path": str(
                    ROOT
                    / "research"
                    / "ARC3_EARLY_FORK_OPERATOR_AUDIT.json"
                ),
                "sha256": sha256(
                    ROOT
                    / "research"
                    / "ARC3_EARLY_FORK_OPERATOR_AUDIT.json"
                ),
            },
            "mixed_modality_audit": {
                "path": str(
                    ROOT
                    / "research"
                    / "ARC3_MIXED_ROUTE_MODALITY_AUDIT.json"
                ),
                "sha256": sha256(
                    ROOT
                    / "research"
                    / "ARC3_MIXED_ROUTE_MODALITY_AUDIT.json"
                ),
            },
            "skyfall_operator_audit": {
                "path": str(
                    ROOT
                    / "research"
                    / "SKYFALL_OPERATOR_COUNTERFACTUAL_V2.json"
                ),
                "sha256": sha256(
                    ROOT
                    / "research"
                    / "SKYFALL_OPERATOR_COUNTERFACTUAL_V2.json"
                ),
            },
            "scheduler_module": {
                "path": str(PRIORITY_MODULE),
                "sha256": sha256(PRIORITY_MODULE),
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
