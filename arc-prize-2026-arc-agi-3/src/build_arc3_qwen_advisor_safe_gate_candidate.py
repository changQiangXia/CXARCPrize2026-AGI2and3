"""Build a safer Qwen advisor with per-game routing and value gating."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
BASE_DIR = ROOT / "kaggle_kernels" / "arc3_qwen_action_advisor"
BASE_NOTEBOOK = BASE_DIR / "arc3_qwen_action_advisor.ipynb"
BASE_NOTEBOOK_SHA256 = (
    "1f58c9600535338c66b1444636bf719b890d15a8ac2556bdbcad7dbd70193ae4"
)
ADVISOR_SOURCE = ROOT / "src" / "arc3_qwen_action_advisor.py"
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_qwen_advisor_safe_gate"
NOTEBOOK_NAME = "arc3_qwen_advisor_safe_gate.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-qwen-advisor-safe-gate"
KERNEL_TITLE = "ARC3 Qwen Advisor Safe Gate"
OLD_TITLE = "ARC3 Qwen Action Advisor"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(value: str) -> list[str]:
    return value.splitlines(keepends=True)


def build_notebook() -> dict[str, Any]:
    if _sha256(BASE_NOTEBOOK) != BASE_NOTEBOOK_SHA256:
        raise RuntimeError("Qwen advisor base notebook hash changed")
    notebook = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    title = _source(cells[0])
    if title.count(OLD_TITLE) != 1:
        raise RuntimeError("expected exactly one advisor title")
    cells[0]["source"] = _lines(
        title.replace(OLD_TITLE, KERNEL_TITLE, 1)
    )

    module_cells = [
        index
        for index, cell in enumerate(cells)
        if _source(cell).startswith(
            "%%writefile /kaggle/arc3_qwen_action_advisor.py"
        )
    ]
    activation_cells = [
        index
        for index, cell in enumerate(cells)
        if "_qwen_advisor.install(" in _source(cell)
    ]
    if len(module_cells) != 1 or len(activation_cells) != 1:
        raise RuntimeError("advisor module/activation cell identity changed")
    cells[module_cells[0]]["source"] = _lines(
        "%%writefile /kaggle/arc3_qwen_action_advisor.py\n"
        + ADVISOR_SOURCE.read_text(encoding="utf-8")
    )
    activation = _source(cells[activation_cells[0]])
    activation = activation.replace(
        "max_calls_per_game=6,",
        "max_calls_per_game=3,",
        1,
    )
    activation = activation.replace(
        "min_margin=0.5,",
        "min_margin=0.3,",
        1,
    )
    activation = activation.replace(
        "min_margin=0.3,",
        "min_margin=0.3,\n        skip_single_control=True,",
        1,
    )
    if (
        "max_calls_per_game=3," not in activation
        or "min_margin=0.3," not in activation
        or "skip_single_control=True," not in activation
    ):
        raise RuntimeError("advisor activation settings changed")
    cells[activation_cells[0]]["source"] = _lines(activation)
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
        "# ARC3 Qwen Advisor Safe Gate\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `arc3_qwen_action_advisor` v8 source family\n"
        f"- Control notebook SHA-256: `{BASE_NOTEBOOK_SHA256}`\n"
        "- Fixes per-game runtime identity and metric routing\n"
        "- Evidence vetoes no-op/game-over actions\n"
        "- First-token margin gate: `0.3` for multi-control action spaces\n"
        "- Single-control spaces are skipped as non-actionable\n"
        "- At most 3 advisor calls per game and 2 per level\n"
        "- Status: rejected for unproven advisor attribution; dev NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "promotion_status": (
            "rejected_attribution_no_behavioral_divergence"
        ),
        "validation": "validation.json",
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "control": {
            "candidate": BASE_DIR.name,
            "notebook_sha256": BASE_NOTEBOOK_SHA256,
            "observed_active_dev": {
                "kernel_version": 7,
                "mean_rhae": 77.183,
                "control_mean_rhae": 65.144,
                "paired_mean_delta": 12.038,
                "wins_ties_losses": [5, 4, 1],
                "levels": "60 -> 61",
                "gate_failure": "no_game_loses_two_levels",
            },
        },
        "single_treatment": {
            "name": "per_game_qwen_advisor_safe_value_gate",
            "advisor_source_sha256": _sha256(ADVISOR_SOURCE),
            "runtime_identity_fix": (
                "Derive game IDs from runtime state filenames instead of "
                "sharing the parent artifacts directory, and include the "
                "game ID in the advisor cache key."
            ),
            "confidence": {
                "min_margin": 0.3,
                "single_control_bypass": True,
                "skip_single_control": True,
            },
            "evidence_vetoes": ["noop", "game_over"],
            "budgets": {
                "max_calls_per_game": 3,
                "max_calls_per_level": 2,
                "min_interval_seconds": 12.0,
            },
            "retrospective_gate_evidence": (
                "research/ARC3_H87_QWEN_ADVISOR_GATE_20261031.json"
            ),
            "gate_curve": {
                "margin_0_3_kept_matched_accepts": 2,
                "kept_sb26": 0,
                "single_control_skipped": 6,
                "kept_sc25": 1,
                "kept_tu93": 1,
                "followed_next_batch": 6,
                "margin_0_3_kept_followed_next_batch": 1,
                "tu93_evidence_blocked": 2,
            },
            "claim_boundary": (
                "The v7 active-advisor run has a positive mean but a tu93 "
                "level loss. Retrospective gating blocks two tu93 actions "
                "already observed to cause game_over; the counterfactual "
                "score remains unmeasured."
            ),
        },
        "claim_boundary": (
            "The v7 aggregate gain cannot be attributed to Qwen: in all five "
            "comparable exact-state decisions, v7's first action equals the "
            "H84 control action, and there are zero observed causal action "
            "divergences. No push or dev is authorized."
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
        "advisor_source_sha256": _sha256(ADVISOR_SOURCE),
    }


def main() -> None:
    print(json.dumps(build(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
