"""Validate the deterministic high-confidence safe-arbiter candidate."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from src.build_arc3_agi_boys_tree_effect_safe_arbiter_candidate import (
    ACTIVATION_CELL_INDEX,
    ARBITER_SOURCE,
    BASE_NOTEBOOK,
    BASE_NOTEBOOK_SHA256,
    KERNEL_ID,
    KERNEL_TITLE,
    MODULE_CELL_INDEX,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    build_metadata,
    build_module_source,
    build_notebook,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _compile_cell(source: str) -> None:
    if source.startswith("%%writefile"):
        source = source.split("\n", 1)[1]
    compile(source, "<candidate-cell>", "exec")


def validate(output_dir: Path = OUTPUT_DIR) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    base = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    project_root = output_dir.parents[1]
    evidence = json.loads(
        (
            project_root
            / "research"
            / "ARC3_TREE_EFFECT_SAFE_ARBITER_20261031.json"
        ).read_text(encoding="utf-8")
    )
    runtime = json.loads(
        (
            project_root
            / "research"
            / "ARC3_AGI_BOYS_TREE_EFFECT_SAFE_ARBITER_RUNTIME.json"
        ).read_text(encoding="utf-8")
    )
    expected_notebook = build_notebook()
    expected_metadata = build_metadata()
    module_source = _source(notebook["cells"][MODULE_CELL_INDEX])
    activation_source = _source(
        notebook["cells"][ACTIVATION_CELL_INDEX]
    )
    changed = [
        index
        for index, (candidate_cell, base_cell) in enumerate(
            zip(notebook["cells"], base["cells"])
        )
        if _source(candidate_cell) != _source(base_cell)
    ]
    primary = evidence["evaluations"]["generic_batch1"]["comparison"]
    batch4 = evidence["evaluations"]["generic_batch4"]["comparison"]
    advisor = evidence["evaluations"]["advisor_batch4"]["comparison"]

    checks = {
        "base_hash_exact": _sha256(BASE_NOTEBOOK)
        == BASE_NOTEBOOK_SHA256,
        "candidate_matches_builder": notebook == expected_notebook,
        "metadata_matches_builder": metadata == expected_metadata,
        "kernel_id_exact": metadata.get("id") == KERNEL_ID,
        "kernel_title_exact": metadata.get("title") == KERNEL_TITLE,
        "private_kernel": metadata.get("is_private") is True,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "competition_attached": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "tree_dataset_attached": (
            "intoxicatinglips/arc3-counterfactual-direction-trees-v1"
            in (metadata.get("dataset_sources") or [])
        ),
        "notebook_cell_count_preserved": (
            len(notebook["cells"]) == len(base["cells"])
        ),
        "only_three_cells_changed": changed
        == [0, MODULE_CELL_INDEX, ACTIVATION_CELL_INDEX],
        "module_contains_arbiter": (
            "def install_safe_arbiter(" in module_source
        ),
        "module_has_one_future_import": (
            module_source.count("from __future__ import annotations") == 1
        ),
        "activation_calls_arbiter": (
            "_tree_advisor.install_safe_arbiter(_sys_agent)"
            in activation_source
        ),
        "activation_fail_open": (
            "_safe_arbiter_exc" in activation_source
            and '"fail_open": True' in activation_source
        ),
        "module_compiles": True,
        "activation_compiles": True,
        "module_matches_builder": module_source
        == build_module_source(),
        "arbiter_source_exists": ARBITER_SOURCE.is_file(),
        "primary_delta_meets_mde": (
            primary["game_macro_delta"] >= 0.05
        ),
        "primary_wins_meet_gate": primary["game_wins"] >= 4,
        "primary_zero_losses": primary["game_losses"] == 0,
        "primary_bootstrap_positive": (
            primary["game_cluster_bootstrap_95"][0] > 0
        ),
        "batch4_zero_losses": batch4["game_losses"] == 0,
        "batch4_positive_delta": batch4["game_macro_delta"] > 0,
        "advisor_zero_losses": advisor["game_losses"] == 0,
        "advisor_positive_delta": advisor["game_macro_delta"] > 0,
        "threshold_025_zero_losses": (
            evidence["evaluations"]["generic_batch1"][
                "threshold_sensitivity"
            ]["0.25"]["game_losses"]
            == 0
        ),
        "threshold_030_zero_losses": (
            evidence["evaluations"]["generic_batch1"][
                "threshold_sensitivity"
            ]["0.30"]["game_losses"]
            == 0
        ),
        "threshold_035_zero_losses": (
            evidence["evaluations"]["generic_batch1"][
                "threshold_sensitivity"
            ]["0.35"]["game_losses"]
            == 0
        ),
        "public_high_confidence_exposure_single_action": all(
            run["single_action_requests"]
            == run["high_confidence_triggered_actions"]
            for run in evidence["public_event_exposure"].values()
        ),
        "public_high_confidence_exposure_actual_noops": all(
            run["actual_noops"] == run["high_confidence_triggered_actions"]
            for run in evidence["public_event_exposure"].values()
        ),
        "dense_ood_high_confidence_top1": (
            evidence["tree_top1_ood"]["dense_generated"]["top1_accuracy"]
            >= 0.95
        ),
        "holdout_ood_high_confidence_top1": (
            evidence["tree_top1_ood"][
                "independent_holdout"
            ]["top1_accuracy"]
            >= 0.90
        ),
        "host_runtime_audit": runtime.get("ok") is True,
        "notebook_under_1mb": notebook_path.stat().st_size < 1_000_000,
        "no_submission_call": (
            "competition_submit" not in notebook_path.read_text(
                encoding="utf-8"
            )
        ),
    }
    try:
        _compile_cell(module_source)
    except Exception:
        checks["module_compiles"] = False
    try:
        _compile_cell(activation_source)
    except Exception:
        checks["activation_compiles"] = False

    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "notebook_sha256": _sha256(notebook_path),
        "metadata_sha256": _sha256(metadata_path),
        "module_sha256": hashlib.sha256(
            module_source.encode("utf-8")
        ).hexdigest(),
        "changed_cells": changed,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
    }
    (output_dir / "validation.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    report = validate()
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
