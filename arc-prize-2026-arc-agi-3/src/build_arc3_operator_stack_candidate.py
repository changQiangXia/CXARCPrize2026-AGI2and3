"""Build the stacked ARC3 control/click operator candidate."""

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

from src.build_arc3_memory_candidate import (
    build_metadata as build_memory_metadata,
    build_notebook as build_memory_notebook,
)
from src.build_arc3_hypothesis_probe_candidate import (
    build_notebook as build_hypothesis_probe_notebook,
)


OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "candidate_duck_memory_operator_stack"
)
NOTEBOOK_NAME = "candidate_duck_memory_operator_stack.ipynb"
PROBE_MODULE = ROOT / "src" / "arc3_operator_stack_probe.py"
EVIDENCE_MODULE = ROOT / "src" / "arc3_state_evidence_v2.py"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


def lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def build_notebook() -> dict:
    notebook = build_hypothesis_probe_notebook()
    cells = copy.deepcopy(notebook["cells"])
    titles = [
        cell
        for cell in cells
        if source(cell).startswith(
            "# ARC3 Franzen Memory + Hypothesis Probe Candidate"
        )
    ]
    if len(titles) != 1:
        raise RuntimeError(
            "hypothesis-probe title must occur exactly once"
        )
    titles[0]["source"] = lines(
        "# ARC3 Franzen Memory + Operator Stack Candidate\n\n"
        "This candidate preserves the exact `dfranzen` v1 base, the "
        "solved-level-memory layer, and the earlier hypothesis-probe recovery "
        "operators. It stacks two score-oriented mechanisms: one level-1 goal "
        "fork after four actions, and one secondary MOUSE branch alongside the "
        "two control probes whenever the state is safe and `INTERACT` is "
        "unavailable.\n\n"
        "The click branch is ordered as repeat/unique successor, persisted "
        "last-click component, nearest gameplay change, then largest "
        "per-color fallback. Only one click is exposed; second-click "
        "counterfactual testing did not produce a stable deployment benefit.\n\n"
        "If the early fork changes no gameplay pixels or HUD pixels only, one "
        "contradiction retry is allowed.\n\n"
        "All checkpoints remain bounded by the same two-probe-per-level budget "
        "and one-environment-action contract. Set "
        "`ARC3_HYPOTHESIS_PROBE=0` for the matched control.\n"
    )

    module_text = PROBE_MODULE.read_text(encoding="utf-8")
    module_cells = [
        index
        for index, cell in enumerate(cells)
        if source(cell).startswith(
            "%%writefile /kaggle/arc3_hypothesis_probe.py\n"
        )
    ]
    if len(module_cells) != 1:
        raise RuntimeError(
            "hypothesis probe module cell must occur exactly once"
        )
    cells[module_cells[0]]["source"] = lines(
        "%%writefile /kaggle/arc3_hypothesis_probe.py\n"
        + module_text
    )
    evidence_text = EVIDENCE_MODULE.read_text(encoding="utf-8")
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
    cells[evidence_cells[0]]["source"] = lines(
        "%%writefile /kaggle/arc3_state_evidence.py\n"
        + evidence_text
    )
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict:
    metadata = build_memory_metadata()
    metadata["id"] = (
        "intoxicatinglips/arc3-franzen-memory-operator-stack-candidate"
    )
    metadata["title"] = "ARC3 Franzen Memory Control Click Operator Stack"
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
        "trigger_policy": {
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
