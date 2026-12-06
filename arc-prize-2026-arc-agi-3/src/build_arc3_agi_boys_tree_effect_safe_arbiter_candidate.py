"""Build the effect-prior candidate with a high-confidence safe arbiter."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
BASE_DIR = ROOT / "kaggle_kernels" / "arc3_agi_boys_tree_effect_prior"
BASE_NOTEBOOK = BASE_DIR / "arc3_agi_boys_tree_effect_prior.ipynb"
BASE_NOTEBOOK_SHA256 = (
    "7bc557d26d5f880b05a80c2f34cd972fc5c96ffdc057ad55c7074196d4b59c41"
)
ARBITER_SOURCE = ROOT / "src" / "arc3_tree_effect_safe_arbiter.py"
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "arc3_agi_boys_tree_effect_safe_arbiter"
)
NOTEBOOK_NAME = "arc3_agi_boys_tree_effect_safe_arbiter.ipynb"
KERNEL_ID = (
    "intoxicatinglips/"
    "arc3-agi-boys-tree-effect-safe-arbiter"
)
KERNEL_TITLE = "ARC3 AGI Boys Tree Effect Safe Arbiter"
OLD_TITLE = "ARC3 AGI Boys Tree Effect Prior"
MODULE_CELL_INDEX = 40
ACTIVATION_CELL_INDEX = 41
ACTIVATION_MARKER = (
    '        _TREE_ADVISOR_STATUS["prompt_channel"] = "system"\n'
)
INSTALL_ARBITER = r'''
        try:
            _TREE_ADVISOR_STATUS["safe_arbiter"] = (
                _tree_advisor.install_safe_arbiter(_sys_agent)
            )
        except Exception as _safe_arbiter_exc:
            _TREE_ADVISOR_STATUS["safe_arbiter"] = {
                "installed": False,
                "fail_open": True,
                "reason": repr(_safe_arbiter_exc),
            }
'''


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(value: str) -> list[str]:
    return value.splitlines(keepends=True)


def build_module_source() -> str:
    base = _source(
        json.loads(
            BASE_NOTEBOOK.read_text(encoding="utf-8")
        )["cells"][MODULE_CELL_INDEX]
    )
    arbiter = ARBITER_SOURCE.read_text(encoding="utf-8").replace(
        "from __future__ import annotations\n\n",
        "",
        1,
    ).rstrip()
    return (
        base.rstrip()
        + "\n\n\n# High-confidence safe arbiter\n"
        + arbiter
        + "\n"
    )


def build_notebook() -> dict[str, Any]:
    if _sha256(BASE_NOTEBOOK) != BASE_NOTEBOOK_SHA256:
        raise RuntimeError("effect-prior base notebook hash changed")
    notebook = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])

    title = _source(cells[0])
    if title.count(OLD_TITLE) != 1:
        raise RuntimeError("expected exactly one effect-prior title")
    cells[0]["source"] = _lines(
        title.replace(OLD_TITLE, KERNEL_TITLE, 1)
    )

    module_source = _source(cells[MODULE_CELL_INDEX])
    if not module_source.startswith(
        "%%writefile /kaggle/arc3_tree_direction_advisor.py"
    ):
        raise RuntimeError("unexpected tree module cell")
    cells[MODULE_CELL_INDEX]["source"] = _lines(
        build_module_source()
    )

    activation = _source(cells[ACTIVATION_CELL_INDEX])
    if activation.count(ACTIVATION_MARKER) != 1:
        raise RuntimeError("cannot locate system-prior installation")
    activation = activation.replace(
        ACTIVATION_MARKER,
        ACTIVATION_MARKER + INSTALL_ARBITER,
        1,
    )
    cells[ACTIVATION_CELL_INDEX]["source"] = _lines(activation)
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
    module_source = build_module_source()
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
        "# ARC3 AGI Boys Tree Effect Safe Arbiter\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Base: `arc3_agi_boys_tree_effect_prior`\n"
        "- Base notebook SHA-256: "
        f"`{BASE_NOTEBOOK_SHA256}`\n"
        "- Primary mechanism: tiered system-message effect prior\n"
        "- High-confidence override: one primitive action is replaced with "
        "safe tree top-1 when margin is at least `0.25` and the model chose "
        "a different action\n"
        "- Safety net: also replace a single primitive action that repeats "
        "the preceding confirmed no-op\n"
        "- Batches and MOUSE actions pass through unchanged\n"
        "- Fail-open on malformed state or bridge failure\n"
        "- Push/dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "promotion_status": "local_candidate_validated_pending_dev",
        "validation": "validation.json",
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "base": {
            "candidate": BASE_DIR.name,
            "notebook_sha256": BASE_NOTEBOOK_SHA256,
            "public_lineage": (
                "romantamrazov/the-agi-boys-i-am-better v83"
            ),
            "historical_public_score": 35.35,
        },
        "single_treatment": {
            "name": (
                "margin025_top1_safe_arbiter_plus_repeat_noop_fallback"
            ),
            "changed_cells": [0, MODULE_CELL_INDEX, ACTIVATION_CELL_INDEX],
            "arbiter_source_sha256": hashlib.sha256(
                ARBITER_SOURCE.read_bytes()
            ).hexdigest(),
            "module_sha256": hashlib.sha256(
                module_source.encode("utf-8")
            ).hexdigest(),
            "channel": "pre_execution_action_replacement",
            "scope": "single primitive action only",
            "high_confidence_margin": 0.25,
            "max_replacements_per_turn": 1,
            "production_eligible_states": 180,
            "current_game_macro": 0.7993677546294923,
            "arbiter_game_macro": 0.9212454212454213,
            "game_macro_delta": 0.12187766661592891,
            "sample_delta": 0.06666666666666665,
            "game_wins": 6,
            "game_ties": 7,
            "game_losses": 0,
            "bootstrap_95": [
                0.0258139953228998,
                0.23958128652543106
            ],
            "batch4_delta": 0.1071987675333601,
            "batch4_game_wins": 6,
            "batch4_game_ties": 7,
            "batch4_game_losses": 0,
            "advisor_checkpoint_delta": 0.5823866126078754,
            "advisor_checkpoint_game_wins": 11,
            "advisor_checkpoint_game_ties": 2,
            "advisor_checkpoint_game_losses": 0,
            "tree_v5_consensus": {
                "primary_override_actions": 33,
                "primary_top1_agreements": 33,
                "batch4_override_actions": 33,
                "batch4_top1_agreements": 33,
                "advisor_override_actions": 160,
                "advisor_top1_agreements": 160,
            },
            "tree_top1_ood": {
                "dense_generated_states": 197,
                "dense_generated_top1": 0.9644670050761421,
                "independent_holdout_states": 21,
                "independent_holdout_top1": 0.9047619047619048,
            },
            "threshold_robustness": {
                "0.25": "6 wins / 7 ties / 0 losses",
                "0.30": "6 wins / 7 ties / 0 losses",
                "0.35": "6 wins / 7 ties / 0 losses",
            },
            "public_event_exposure": {
                "advisor_v7_high_confidence_actions": 1,
                "advisor_v8_high_confidence_actions": 1,
                "all_single_action_requests": True,
                "all_actual_actions_noop": True,
                "all_top1_differ_from_actual": True,
            },
            "tests": "719 passed, 6 subtests passed",
            "evidence": (
                "research/ARC3_TREE_EFFECT_SAFE_ARBITER_20261031.json"
            ),
        },
        "claim_boundary": (
            "Retrospective Qwen3-1.7B next-action proxy and host contract "
            "checks only. Production Flash-Next and complete-game RHAE "
            "remain unmeasured."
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
        "module_sha256": hashlib.sha256(
            module_source.encode("utf-8")
        ).hexdigest(),
        "arbiter_source_sha256": hashlib.sha256(
            ARBITER_SOURCE.read_bytes()
        ).hexdigest(),
    }


def main() -> None:
    print(json.dumps(build(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
