"""Build the memory-plus-hypothesis-probe ARC3 candidate."""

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


OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "candidate_duck_memory_hypothesis_probe"
)
NOTEBOOK_NAME = "candidate_duck_memory_hypothesis_probe.ipynb"
PROBE_MODULE = ROOT / "src" / "arc3_hypothesis_probe.py"
EVIDENCE_MODULE = ROOT / "src" / "arc3_state_evidence.py"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


def lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def build_notebook() -> dict:
    notebook = build_memory_notebook()
    cells = copy.deepcopy(notebook["cells"])
    titles = [
        cell
        for cell in cells
        if source(cell).startswith("# ARC3 Franzen Memory Candidate")
    ]
    if len(titles) != 1:
        raise RuntimeError("memory candidate title must occur exactly once")
    titles[0]["source"] = lines(
        "# ARC3 Franzen Memory + Hypothesis Probe Candidate\n\n"
        "This candidate preserves the exact `dfranzen` v1 base and the "
        "validated solved-level memory layer. It adds one behavior: after a "
        "context drain or a calibrated no-progress interval, the next turn must "
        "compare two hypotheses and spend exactly one environment action on a "
        "discriminating probe. The compact goal/alternative/expected-observation "
        "record is carried by the controller to the next checkpoint on the same "
        "level, independent of the base world-model sections.\n\n"
        "The layer never resets a game because uncertainty is high and never "
        "requires a machine-graded prediction grammar. Set "
        "`ARC3_HYPOTHESIS_PROBE=0` for the matched control.\n"
    )

    module_text = PROBE_MODULE.read_text(encoding="utf-8")
    evidence_text = EVIDENCE_MODULE.read_text(encoding="utf-8")
    evidence_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": lines(
            "%%writefile /kaggle/arc3_state_evidence.py\n"
            + evidence_text
        ),
    }
    module_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": lines(
            "%%writefile /kaggle/arc3_hypothesis_probe.py\n"
            + module_text
        ),
    }
    memory_modules = [
        index
        for index, cell in enumerate(cells)
        if source(cell).startswith(
            "%%writefile /kaggle/arc3_solved_level_memory.py\n"
        )
    ]
    if len(memory_modules) != 1:
        raise RuntimeError("memory module cell must occur exactly once")
    cells.insert(memory_modules[0] + 1, evidence_cell)
    cells.insert(memory_modules[0] + 2, module_cell)

    activation_source = """
# Install the trigger-only hypothesis probe after solved-level memory.
import sys as _hp_sys
from pathlib import Path as _HPPath

_hp_sys.path.insert(0, "/kaggle")
import inference.agent.tool_agent as _hp_tool_agent
from inference.agent.runtime_state import load_runtime_state as _hp_load_state
import arc3_hypothesis_probe as _hp

os.environ.setdefault("ARC3_HYPOTHESIS_PROBE", "1")
_HP_CONFIG = _hp.ProbeConfig.from_env()
_HP_STATUS_DIR = _HPPath("/kaggle/working/hypothesis_probe_metrics")
_HP_INSTALL_PATH = _HPPath(
    "/kaggle/working/hypothesis_probe_install_status.json"
)
try:
    _HP_STATUS = _hp.install_hypothesis_probe(
        _hp_tool_agent.ToolAgent,
        config=_HP_CONFIG,
        strict=True,
        status_dir=_HP_STATUS_DIR,
        frame_loader=_hp_load_state,
    )
except Exception as _hp_exc:
    _HP_STATUS = {
        "installed": False,
        "enabled": _HP_CONFIG.enabled,
        "reason": f"activation_error: {_hp_exc!r}",
    }
    _HP_INSTALL_PATH.write_text(
        json.dumps(_HP_STATUS, indent=2, sort_keys=True) + "\\n",
        encoding="utf-8",
    )
    raise
_HP_INSTALL_PATH.write_text(
    json.dumps(_HP_STATUS, indent=2, sort_keys=True) + "\\n",
    encoding="utf-8",
)
print("HYPOTHESIS_PROBE_STATUS", _HP_STATUS, flush=True)
if _HP_CONFIG.enabled and not _HP_STATUS.get("installed"):
    raise RuntimeError(
        f"hypothesis probe failed to install: {_HP_STATUS}"
    )
""".strip()
    memory_activations = [
        index
        for index, cell in enumerate(cells)
        if "SOLVED_LEVEL_MEMORY_STATUS" in source(cell)
        and "install_solved_level_memory" in source(cell)
    ]
    if len(memory_activations) != 1:
        raise RuntimeError("memory activation cell must occur exactly once")
    cells.insert(
        memory_activations[0] + 1,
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
    metadata = build_memory_metadata()
    metadata["id"] = (
        "intoxicatinglips/arc3-franzen-memory-hypothesis-probe-candidate"
    )
    metadata["title"] = "ARC3 Franzen Memory Hypothesis Probe Candidate"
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
            "completion-first persistent-cycle and stagnation checkpoints, "
            "state-conditioned stable-control continuation, compiled "
            "action-effect operators, spatial-repeat click targeting, "
            "unique same-shape click successors, INTERACT-guarded "
            "mixed-modality targeting, deterministic grid evidence, "
            "probe-outcome feedback, compact carryover, and one-action probe"
        ),
        "control_switch": "ARC3_HYPOTHESIS_PROBE=0",
        "candidate_switch": "ARC3_HYPOTHESIS_PROBE=1",
        "trigger_policy": {
            "context_drain": True,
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
            "research/ARC3_HYPOTHESIS_PROBE_TRIGGER_AUDIT.md"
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
