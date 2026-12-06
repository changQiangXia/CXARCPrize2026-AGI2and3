"""Build the effect-prior candidate with a repeat-only action fallback."""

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
REPEAT_FALLBACK_SOURCE = ROOT / "src" / "arc3_tree_repeat_fallback.py"
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "arc3_agi_boys_tree_effect_repeat_fallback"
)
NOTEBOOK_NAME = (
    "arc3_agi_boys_tree_effect_repeat_fallback.ipynb"
)
KERNEL_ID = (
    "intoxicatinglips/"
    "arc3-agi-boys-tree-effect-repeat-fallback"
)
KERNEL_TITLE = "ARC3 AGI Boys Tree Effect Repeat Fallback"
OLD_TITLE = "ARC3 AGI Boys Tree Effect Prior"
MODULE_CELL_INDEX = 40
ACTIVATION_CELL_INDEX = 41
ACTIVATION_MARKER = (
    '        _TREE_ADVISOR_STATUS["prompt_channel"] = "system"\n'
)
INSTALL_FALLBACK = r'''
        try:
            _TREE_ADVISOR_STATUS["repeat_fallback"] = (
                _tree_advisor.install_repeat_fallback(_sys_agent)
            )
        except Exception as _repeat_fallback_exc:
            _TREE_ADVISOR_STATUS["repeat_fallback"] = {
                "installed": False,
                "fail_open": True,
                "reason": repr(_repeat_fallback_exc),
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
    fallback = REPEAT_FALLBACK_SOURCE.read_text(encoding="utf-8").replace(
        "from __future__ import annotations\n\n",
        "",
        1,
    ).rstrip()
    return (
        base.rstrip()
        + "\n\n\n# Repeat-no-op action fallback\n"
        + fallback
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
        ACTIVATION_MARKER + INSTALL_FALLBACK,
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
        "# ARC3 AGI Boys Tree Effect Repeat Fallback\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Base: `arc3_agi_boys_tree_effect_prior`\n"
        "- Base notebook SHA-256: "
        f"`{BASE_NOTEBOOK_SHA256}`\n"
        "- Primary mechanism: tiered system-message effect prior\n"
        "- Safety backstop: replace one requested repeated no-op with the "
        "safe tree top-1 action\n"
        "- Fallback trigger: one-action request exactly repeats the prior "
        "single action, which reported no visible change\n"
        "- Fallback limit: once per analyzer turn\n"
        "- Fail-open on missing model, malformed state, or bridge failure\n"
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
            "name": "repeat_noop_action_fallback",
            "changed_cells": [0, MODULE_CELL_INDEX, ACTIVATION_CELL_INDEX],
            "fallback_source_sha256": hashlib.sha256(
                REPEAT_FALLBACK_SOURCE.read_bytes()
            ).hexdigest(),
            "module_sha256": hashlib.sha256(
                module_source.encode("utf-8")
            ).hexdigest(),
            "channel": "pre_execution_action_replacement",
            "trigger": (
                "single action repeats the immediately preceding "
                "confirmed no-op"
            ),
            "min_margin": 0.04,
            "max_replacements_per_turn": 1,
            "production_eligible_states": 180,
            "eligible_tiered_game_macro": 0.7993677546294923,
            "eligible_fallback_game_macro": 0.8121882674500053,
            "eligible_game_macro_delta": 0.012820512820512775,
            "eligible_game_wins": 1,
            "eligible_game_ties": 12,
            "eligible_game_losses": 0,
            "eligible_bootstrap_95": [
                0.0,
                0.038461538461538464,
            ],
            "repeat_requests_observed": 86,
            "repeat_tree_top1_board_changing": 86,
            "repeat_last_action_board_changing": 0,
            "evidence": (
                "research/ARC3_TREE_EFFECT_REPEAT_FALLBACK_20261031.json"
            ),
        },
        "claim_boundary": (
            "Qwen3-1.7B next-action proxy and host contract checks only. "
            "Production Flash-Next and complete-game RHAE remain unmeasured."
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
        "fallback_source_sha256": hashlib.sha256(
            REPEAT_FALLBACK_SOURCE.read_bytes()
        ).hexdigest(),
    }


def main() -> None:
    print(json.dumps(build(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
