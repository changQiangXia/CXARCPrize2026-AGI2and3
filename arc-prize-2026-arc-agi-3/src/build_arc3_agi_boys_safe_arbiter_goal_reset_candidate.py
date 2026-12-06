"""Build safe-arbiter plus a long-stall goal-reset hypothesis probe."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
BASE_DIR = (
    ROOT
    / "kaggle_kernels"
    / "arc3_agi_boys_tree_effect_safe_arbiter"
)
BASE_NOTEBOOK = (
    BASE_DIR / "arc3_agi_boys_tree_effect_safe_arbiter.ipynb"
)
BASE_NOTEBOOK_SHA256 = (
    "6ede3ffd7af3b8fdedd8c3787d03e94861ff56154794f2f607feee9e9ae9a1cc"
)
STATE_EVIDENCE_SOURCE = ROOT / "src" / "arc3_state_evidence.py"
HYPOTHESIS_PROBE_SOURCE = ROOT / "src" / "arc3_hypothesis_probe.py"
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "arc3_agi_boys_safe_arbiter_goal_reset"
)
NOTEBOOK_NAME = "arc3_agi_boys_safe_arbiter_goal_reset.ipynb"
KERNEL_ID = (
    "intoxicatinglips/"
    "arc3-agi-boys-safe-arbiter-goal-reset"
)
KERNEL_TITLE = "ARC3 AGI Boys Safe Arbiter Goal Reset"
OLD_TITLE = "ARC3 AGI Boys Tree Effect Safe Arbiter"
SETUP_CELL_INDEX = 5
SETUP_ANCHOR = "    'ARC3_FRAME_DIFF_HINT': '1',\n"
SETUP_INSERT = (
    "    'ARC3_HYPOTHESIS_PROBE': '1',\n"
    "    'ARC3_HP_NO_PROGRESS_ACTIONS': '120',\n"
    "    'ARC3_HP_REPEAT_ACTIONS': '180',\n"
    "    'ARC3_HP_MAX_PER_LEVEL': '2',\n"
    "    'ARC3_HP_ADAPTIVE_SCHEDULE': '1',\n"
    "    'ARC3_HP_ADAPTIVE_EARLY_ACTIONS': '60',\n"
    "    'ARC3_HP_ADAPTIVE_WINDOW': '32',\n"
    "    'ARC3_HP_ADAPTIVE_MAX_ENTROPY': '0.45',\n"
    "    'ARC3_HP_ADAPTIVE_MIN_BIGRAM_REPEAT': '0.70',\n"
    "    'ARC3_HP_CONTEXT_DRAIN': '0',\n"
    "    'ARC3_HP_NEW_LEVEL': '0',\n"
    "    'ARC3_HP_EVIDENCE': '1',\n"
    "    'ARC3_HP_ACTION_EFFECTS': '1',\n"
    "    'ARC3_HP_PROBE_FEEDBACK': '1',\n"
)
OUTER_EXCEPT = "    except Exception as _system_exc:\n"
INSTALL_PROBE = r'''
        try:
            import arc3_hypothesis_probe as _hypothesis_probe

            _HYPOTHESIS_PROBE_STATUS = _hypothesis_probe.install_hypothesis_probe(
                _sys_agent.ToolAgent,
                config=_hypothesis_probe.ProbeConfig.from_env(),
                strict=False,
                status_dir=_TreePath(
                    "/kaggle/working/hypothesis_probe_metrics"
                ),
                frame_loader=_sys_agent.load_runtime_state,
            )
        except Exception as _hypothesis_probe_exc:
            _HYPOTHESIS_PROBE_STATUS = {
                "installed": False,
                "fail_open": True,
                "reason": repr(_hypothesis_probe_exc),
            }

        _TREE_ADVISOR_STATUS["hypothesis_probe"] = _HYPOTHESIS_PROBE_STATUS
'''


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(value: str) -> list[str]:
    return value.splitlines(keepends=True)


def _module_source(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _module_cell(template: dict[str, Any], path: Path) -> dict[str, Any]:
    cell = copy.deepcopy(template)
    cell["cell_type"] = "code"
    cell["source"] = _lines(
        f"%%writefile /kaggle/{path.name}\n"
        + _module_source(path)
    )
    cell["outputs"] = []
    cell["execution_count"] = None
    cell["metadata"] = {}
    return cell


def build_notebook() -> dict[str, Any]:
    if _sha256(BASE_NOTEBOOK) != BASE_NOTEBOOK_SHA256:
        raise RuntimeError("safe-arbiter base notebook hash changed")
    notebook = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])

    title = _source(cells[0])
    if title.count(OLD_TITLE) != 1:
        raise RuntimeError("expected exactly one safe-arbiter title")
    cells[0]["source"] = _lines(
        title.replace(OLD_TITLE, KERNEL_TITLE, 1)
    )

    setup = _source(cells[SETUP_CELL_INDEX])
    if setup.count(SETUP_ANCHOR) != 1:
        raise RuntimeError("cannot locate setup prompt-switch anchor")
    cells[SETUP_CELL_INDEX]["source"] = _lines(
        setup.replace(
            SETUP_ANCHOR,
            SETUP_ANCHOR + SETUP_INSERT,
            1,
        )
    )

    activation_index = next(
        (
            index
            for index, cell in enumerate(cells)
            if "ARC3_TREE_DIRECTION_ADVISOR_STATUS" in _source(cell)
        ),
        None,
    )
    if activation_index is None:
        raise RuntimeError("cannot locate activation cell")
    activation = _source(cells[activation_index])
    except_index = activation.find(OUTER_EXCEPT)
    if except_index < 0:
        raise RuntimeError("cannot locate outer activation fail-open")
    activation = (
        activation[:except_index]
        + INSTALL_PROBE
        + activation[except_index:]
    )
    cells[activation_index]["source"] = _lines(activation)

    template = cells[activation_index]
    cells[activation_index:activation_index] = [
        _module_cell(template, STATE_EVIDENCE_SOURCE),
        _module_cell(template, HYPOTHESIS_PROBE_SOURCE),
    ]
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(
        (BASE_DIR / "kernel-metadata.json").read_text(encoding="utf-8")
    )
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "is_private": True,
        }
    )
    return metadata


def build(
    output_dir: Path = OUTPUT_DIR,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    paths = {
        "notebook": output_dir / NOTEBOOK_NAME,
        "metadata": output_dir / "kernel-metadata.json",
        "readme": output_dir / "README.md",
        "manifest": output_dir / "candidate_manifest.json",
    }
    if not force and any(path.exists() for path in paths.values()):
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    notebook = build_notebook()
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    paths["notebook"].write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    paths["metadata"].write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    paths["readme"].write_text(
        "# ARC3 Safe Arbiter Goal Reset\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `arc3_agi_boys_tree_effect_safe_arbiter`\n"
        "- Control notebook SHA-256: "
        f"`{BASE_NOTEBOOK_SHA256}`\n"
        "- Adaptive goal reset: 60 actions only under low-entropy/high-repeat\n"
        "  stagnation, otherwise the 120-action fallback\n"
        "- At most 2 probes per level; no new-level/context-drain triggers\n"
        "- One-action hypothesis contract with deterministic state evidence\n"
        "- Probe outcome carryover and cycle/repeat safety guards\n"
        "- Safe arbiter remains active\n"
        "- Status: held after a negative prompt-only exact-state proxy; "
        "push/dev/scoring NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "promotion_status": "held_after_negative_local_prompt_proxy",
        "validation": "validation.json",
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "control": {
            "candidate": BASE_DIR.name,
            "notebook_sha256": BASE_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "adaptive_long_stall_goal_reset_probe",
            "changed_cells": [0, SETUP_CELL_INDEX],
            "module_cells_inserted": [
                "arc3_state_evidence.py",
                "arc3_hypothesis_probe.py",
            ],
            "state_evidence_source_sha256": _sha256(
                STATE_EVIDENCE_SOURCE
            ),
            "hypothesis_probe_source_sha256": _sha256(
                HYPOTHESIS_PROBE_SOURCE
            ),
            "trigger": {
                "no_progress_actions": 120,
                "repeat_actions": 180,
                "max_probes_per_level": 2,
                "adaptive_schedule": True,
                "adaptive_early_actions": 60,
                "adaptive_window": 32,
                "adaptive_max_entropy": 0.45,
                "adaptive_min_bigram_repeat": 0.70,
                "context_drain": False,
                "new_level": False,
            },
            "mechanism": (
                "At long stall checkpoints, force a compact goal/alternative "
                "hypothesis reset and a bounded one-action discriminating probe, "
                "then carry the observed outcome into the next checkpoint."
            ),
            "exposure_evidence": (
                "research/ARC3_ADAPTIVE_GOAL_RESET_SCHEDULE_AUDIT.json"
            ),
            "local_proxy_evidence": (
                "research/ARC3_ADAPTIVE_GOAL_RESET_PROXY_20261031.json"
            ),
            "control_switch": "ARC3_HYPOTHESIS_PROBE=0",
            "plan": (
                "research/experiments/plans/"
                "arc3_safe_arbiter_goal_reset_plan.json"
            ),
            "evidence_grade": (
                "500-run trigger observability, full local runtime tests, and "
                "a 7-pair exact-state Qwen3-1.7B proxy. The prompt-only "
                "treatment changed 0/7 first actions and gained 0 levels."
            ),
            "promotion_decision": (
                "held: prompt-only goal reset is not sufficient for dev"
            ),
        },
        "claim_boundary": (
            "The adaptive checkpoint exposure is validated, but the local "
            "prompt-only intervention did not change the first action or "
            "complete additional levels. It must not be pushed as a score "
            "candidate without a materially stronger intervention."
        ),
    }
    paths["manifest"].write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return {
        "output_dir": str(output_dir),
        "kernel_id": KERNEL_ID,
        "notebook_sha256": _sha256(paths["notebook"]),
        "metadata_sha256": _sha256(paths["metadata"]),
        "state_evidence_source_sha256": manifest[
            "single_treatment"
        ]["state_evidence_source_sha256"],
        "hypothesis_probe_source_sha256": manifest[
            "single_treatment"
        ]["hypothesis_probe_source_sha256"],
    }


def main() -> None:
    print(json.dumps(build(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
