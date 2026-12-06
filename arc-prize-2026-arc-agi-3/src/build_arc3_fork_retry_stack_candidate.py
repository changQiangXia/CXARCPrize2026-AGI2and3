"""Build the early-fork plus level-1-retry ARC3 candidate."""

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
    ROOT / "kaggle_kernels" / "candidate_duck_memory_fork_retry_stack"
)
NOTEBOOK_NAME = "candidate_duck_memory_fork_retry_stack.ipynb"
PROBE_MODULE = ROOT / "src" / "arc3_level1_retry_probe.py"
EVIDENCE_MODULE = ROOT / "src" / "arc3_state_evidence.py"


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
        "# ARC3 Franzen Memory + Early Fork + Level-1 Retry Stack\n\n"
        "This candidate preserves the exact `dfranzen` v1 base, the "
        "solved-level-memory layer, and the earlier hypothesis-probe recovery "
        "operators. It stacks two score-oriented behaviors: a level-1 goal "
        "fork after eight actions, and one forced RESET after 140 level-1 "
        "actions without completion.\n\n"
        "Both behaviors have independent switches. The retry remains one-shot "
        "per game. Set `ARC3_HP_EARLY_FORK=0`, `ARC3_HP_LEVEL1_RETRY=0`, or "
        "`ARC3_HYPOTHESIS_PROBE=0` for the exact memory control.\n"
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
    activation_cells = [
        index
        for index, cell in enumerate(cells)
        if "install_hypothesis_probe(" in source(cell)
        and "ARC3_HYPOTHESIS_PROBE" in source(cell)
        and "HYPOTHESIS_PROBE_STATUS" in source(cell)
    ]
    if len(activation_cells) != 1:
        raise RuntimeError(
            "hypothesis probe activation cell must occur exactly once"
        )
    activation_text = source(cells[activation_cells[0]])
    activation_text = activation_text.replace(
        'os.environ.setdefault("ARC3_HYPOTHESIS_PROBE", "1")',
        'os.environ.setdefault("ARC3_HYPOTHESIS_PROBE", "1")\n'
        'os.environ.setdefault("EXPOSE_RESET", "1")\n'
        'os.environ.setdefault("ARC3_HP_EARLY_FORK", "1")\n'
        'os.environ.setdefault("ARC3_HP_EARLY_FORK_ACTIONS", "8")\n'
        'os.environ.setdefault("ARC3_HP_EARLY_FORK_RETRY", "1")\n'
        'os.environ.setdefault("ARC3_HP_LEVEL1_RETRY", "1")\n'
        'os.environ.setdefault("ARC3_HP_LEVEL1_RETRY_ACTIONS", "140")\n'
        'os.environ.setdefault("ARC3_HP_MAX_PER_LEVEL", "2")',
        1,
    )
    cells[activation_cells[0]]["source"] = lines(activation_text)
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict:
    metadata = build_memory_metadata()
    metadata["id"] = (
        "intoxicatinglips/arc3-franzen-memory-fork-retry-stack-candidate"
    )
    metadata["title"] = "ARC3 Franzen Early Fork Level-1 Retry Stack"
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
            "one early level-1 goal fork after eight actions and one "
            "once-per-game level-1 RESET after 140 actions without completion, "
            "completion-first persistent-cycle and stagnation checkpoints, "
            "state-conditioned stable-control continuation, compiled "
            "action-effect operators, spatial-repeat click targeting, "
            "unique same-shape click successors, INTERACT-guarded "
            "mixed-modality targeting, deterministic grid evidence, "
            "probe-outcome feedback, compact carryover, and one-action probe"
        ),
        "control_switch": "ARC3_HYPOTHESIS_PROBE=0",
        "candidate_switch": "ARC3_HYPOTHESIS_PROBE=1",
        "reset_exposure_switch": "EXPOSE_RESET=1",
        "matched_retry_control": "ARC3_HP_LEVEL1_RETRY=0",
        "matched_retry_treatment": "ARC3_HP_LEVEL1_RETRY=1",
        "matched_fork_control": "ARC3_HP_EARLY_FORK=0",
        "matched_fork_treatment": "ARC3_HP_EARLY_FORK=1",
        "trigger_policy": {
            "context_drain": True,
            "early_fork": True,
            "early_fork_actions": 8,
            "early_fork_retry_after_failure": True,
            "early_fork_scope": "level_1_only",
            "level1_retry": True,
            "level1_retry_actions": 140,
            "level1_retry_scope": "level_1_only",
            "level1_retry_max_per_game": 1,
            "level1_retry_forced_action": "RESET",
            "level1_retry_followup": True,
            "level1_retry_visible_verification": True,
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
            "research/ARC3_LEVEL1_RETRY_AUDIT.md"
        ),
        "early_fork_audit": (
            "research/ARC3_EARLY_FORK_OPERATOR_AUDIT.md"
        ),
        "reset_semantics_audit": (
            "research/ARC3_RESET_SEMANTICS_AUDIT.md"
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
            "retry_audit": {
                "path": str(
                    ROOT
                    / "research"
                    / "ARC3_LEVEL1_RETRY_AUDIT.json"
                ),
                "sha256": sha256(
                    ROOT
                    / "research"
                    / "ARC3_LEVEL1_RETRY_AUDIT.json"
                ),
            },
            "reset_semantics_audit": {
                "path": str(
                    ROOT
                    / "research"
                    / "ARC3_RESET_SEMANTICS_AUDIT.json"
                ),
                "sha256": sha256(
                    ROOT
                    / "research"
                    / "ARC3_RESET_SEMANTICS_AUDIT.json"
                ),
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
