"""Build safe-arbiter plus low-confidence Qwen-advisor routing."""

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
ADVISOR_SOURCE = ROOT / "src" / "arc3_qwen_action_advisor.py"
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_safe_arbiter_qwen_router"
NOTEBOOK_NAME = "arc3_safe_arbiter_qwen_router.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-safe-arbiter-qwen-router"
KERNEL_TITLE = "ARC3 Safe Arbiter Qwen Router"
OLD_TITLE = "ARC3 AGI Boys Tree Effect Safe Arbiter"
INSERT_ANCHOR = (
    'print(\n'
    '    "ARC3_TREE_DIRECTION_ADVISOR_STATUS",\n'
    '    _TREE_ADVISOR_STATUS,\n'
    '    flush=True,\n'
    ')\n'
)
QWEN_INSTALL = r'''
try:
    from pathlib import Path as _QwenPath
    import arc3_qwen_action_advisor as _qwen_advisor

    _QWEN_MODEL_ROOTS = [
        _QwenPath(
            "/kaggle/input/datasets/intoxicatinglips/"
            "arc3-qwen3-1-7b-action-advisor-v1"
        ),
        _QwenPath("/kaggle/input/arc3-qwen3-1-7b-action-advisor-v1"),
    ]
    _QWEN_MODEL_DIR = next(
        (
            path
            for path in _QWEN_MODEL_ROOTS
            if (path / "config.json").is_file()
            and (path / "model.safetensors.index.json").is_file()
        ),
        None,
    )
    _QWEN_DEPS_ROOTS = [
        _QwenPath(
            "/kaggle/input/datasets/intoxicatinglips/"
            "arc3-qwen-advisor-deps-v1"
        ),
        _QwenPath("/kaggle/input/arc3-qwen-advisor-deps-v1"),
    ]
    _QWEN_DEPS_BUNDLE = next(
        (
            candidate
            for path in _QWEN_DEPS_ROOTS
            for candidate in (
                path / "bitsandbytes_bundle",
                path / "bitsandbytes_bundle.zip",
            )
            if candidate.is_dir() or candidate.is_file()
        ),
        None,
    )
    if _QWEN_MODEL_DIR is None:
        raise FileNotFoundError(
            "ARC3 Qwen advisor checkpoint is not mounted"
        )
    _TREE_ADVISOR_STATUS["qwen_advisor"] = _qwen_advisor.install(
        str(_QWEN_MODEL_DIR),
        dependency_bundle=(
            str(_QWEN_DEPS_BUNDLE)
            if _QWEN_DEPS_BUNDLE is not None
            else None
        ),
        device="cpu",
        cpu_threads=4,
        max_calls_per_game=3,
        max_calls_per_level=2,
        min_interval_seconds=12.0,
        min_margin=0.3,
        tree_skip_margin=0.25,
        skip_single_control=True,
        max_new_tokens=8,
        cache_size=128,
    )
except Exception as _qwen_exc:
    _TREE_ADVISOR_STATUS["qwen_advisor"] = {
        "installed": False,
        "reason": repr(_qwen_exc),
        "fail_open": True,
    }

'''


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(value: str) -> list[str]:
    return value.splitlines(keepends=True)


def _module_cell(template: dict[str, Any], source: str) -> dict[str, Any]:
    cell = copy.deepcopy(template)
    cell["cell_type"] = "code"
    cell["source"] = _lines(
        "%%writefile /kaggle/arc3_qwen_action_advisor.py\n" + source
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
        + (
            "\nThis router keeps the high-confidence tree arbiter authoritative "
            "and invokes a bounded Qwen action critic only when tree confidence "
            "is below 0.25.\n"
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
    if activation.count(INSERT_ANCHOR) != 1:
        raise RuntimeError("cannot locate activation print anchor")
    activation = activation.replace(
        INSERT_ANCHOR,
        QWEN_INSTALL + INSERT_ANCHOR,
        1,
    )
    cells[activation_index]["source"] = _lines(activation)
    cells[activation_index:activation_index] = [
        _module_cell(
            cells[activation_index],
            ADVISOR_SOURCE.read_text(encoding="utf-8"),
        )
    ]
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(
        (BASE_DIR / "kernel-metadata.json").read_text(encoding="utf-8")
    )
    datasets = list(metadata.get("dataset_sources") or [])
    for dataset in (
        "intoxicatinglips/arc3-qwen3-1-7b-action-advisor-v1",
        "intoxicatinglips/arc3-qwen-advisor-deps-v1",
    ):
        if dataset not in datasets:
            datasets.append(dataset)
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "dataset_sources": datasets,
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
        "# ARC3 Safe Arbiter Qwen Router\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `arc3_agi_boys_tree_effect_safe_arbiter` v3\n"
        f"- Control notebook SHA-256: `{BASE_NOTEBOOK_SHA256}`\n"
        "- Tree safe-arbiter remains authoritative at margin >= 0.25\n"
        "- Qwen advisor is invoked only below that tree margin\n"
        "- Qwen evidence vetoes no-op/game-over actions\n"
        "- Qwen first-token margin gate: 0.3\n"
        "- Per-game identity and cache isolation fixed\n"
        "- Status: held after Qwen attribution rejection; dev NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "promotion_status": "held_after_qwen_attribution_rejection",
        "validation": "validation.json",
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "control": {
            "candidate": BASE_DIR.name,
            "notebook_sha256": BASE_NOTEBOOK_SHA256,
            "dev_mean_rhae": 71.082,
            "dev_wins": 5,
        },
        "components": {
            "tree_safe_arbiter": {
                "authority": "margin >= 0.25 pre-execution replacement",
                "evidence": "research/ARC3_TREE_EFFECT_SAFE_ARBITER_20261031.md",
            },
            "qwen_advisor": {
                "source_sha256": _sha256(ADVISOR_SOURCE),
                "activation": "tree_margin < 0.25",
                "min_margin": 0.3,
                "skip_single_control": True,
                "evidence_vetoes": ["noop", "game_over"],
                "budgets": {
                    "max_calls_per_game": 3,
                    "max_calls_per_level": 2,
                },
                "prior_active_dev": {
                    "mean_rhae": 77.183,
                    "control_mean_rhae": 65.144,
                    "paired_mean_delta": 12.038,
                    "wins_ties_losses": [5, 4, 1],
                    "tu93_gate_failure": -3,
                },
                "gate_evidence": (
                    "research/ARC3_H87_QWEN_ADVISOR_GATE_20261031.json"
                ),
                "behavioral_followthrough": {
                    "accepted_with_recommendation_in_next_batch": 6,
                    "followed_actions_kept_at_margin_0_3": 1,
                    "dangerous_followed_game_over_actions_blocked": 2,
                },
                "runtime_audit": (
                    "research/ARC3_SAFE_ARBITER_QWEN_ROUTER_RUNTIME.json"
                ),
                "routing_overlap": (
                    "research/ARC3_QWEN_TREE_ROUTING_OVERLAP_20261031.json"
                ),
            },
        },
        "routing_contract": (
            "High-confidence tree advice remains authoritative and bypasses "
            "Qwen inference. Qwen runs only below tree margin 0.25, applies "
            "evidence and first-token-margin gates, and remains advisory."
        ),
        "claim_boundary": (
            "The Qwen component has no observed causal action divergence from "
            "the H84 control at matching board/level states. The tree arbiter "
            "remains independently evidenced, but the Qwen router is held. No "
            "push or dev is authorized."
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
