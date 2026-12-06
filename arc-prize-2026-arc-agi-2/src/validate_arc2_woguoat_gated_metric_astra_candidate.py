"""Validate the gated-extra metric/Astra ARC2 candidate."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parents[1]
CONTROL = (
    ROOT
    / "kaggle_kernels"
    / "arc2_woguoat_triple_pass_exact"
    / "source.ipynb"
)
METRIC_MODULE = ROOT / "src" / "arc2_metric_consensus_selector.py"
CANDIDATE = (
    ROOT
    / "kaggle_kernels"
    / "arc2_woguoat_triple_pass_gated_metric_astra"
)
NOTEBOOK = CANDIDATE / "source.ipynb"
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
REPORT = (
    ROOT
    / "research"
    / "ARC2_WOGUOAT_GATED_METRIC_ASTRA_VALIDATION.json"
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict) -> str:
    return "".join(cell.get("source", []))


def validate() -> dict:
    control = json.loads(CONTROL.read_text(encoding="utf-8"))
    candidate = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    scheduler = _source(candidate["cells"][5])
    decoder = _source(candidate["cells"][4])
    solver = _source(candidate["cells"][6])
    metric = _source(candidate["cells"][12])
    finalizer = _source(candidate["cells"][13])
    all_source = "\n".join(_source(cell) for cell in candidate["cells"])
    nbformat.validate(candidate)
    compiled = []
    for index in (3, 4, 5, 6, 7, 9, 10, 11, 12):
        source = _source(candidate["cells"][index])
        first, body = source.split("\n", 1)
        if not first.startswith("%%writefile "):
            raise RuntimeError(f"cell {index} is not %%writefile")
        compile(body, f"<cell-{index}>", "exec")
        compiled.append(index)
    compile(finalizer, "<finalizer>", "exec")
    metric_body = metric.split("\n", 1)[1].rstrip() + "\n"
    expected_metric = METRIC_MODULE.read_text(encoding="utf-8")
    checks = {
        "control_cells_11": len(control["cells"]) == 11,
        "candidate_cells_15": len(candidate["cells"]) == 15,
        "nbformat_valid": True,
        "control_prefix_exact_except_scheduler": all(
            _source(control["cells"][index])
            == _source(candidate["cells"][index])
            for index in range(9)
            if index != 5
        ),
        "scheduler_gate_exact": (
            "LEVEL1_RHO = 0.0" in scheduler
            and "LEVEL2_RHO = float(\"inf\")" in scheduler
        ),
        "metric_module_exact": metric_body == expected_metric,
        "no_forced_all_extra_views": "todo = list(bks)" not in solver,
        "low_confidence_gate_present": (
            "todo = [bk for bk in bks if not "
            "output_confident(sols_by_bk, bk, n_views_done[bk])]"
            in solver
        ),
        "metric_before_astra": (
            finalizer.index("selected, diagnostics = select_output(")
            < finalizer.index("from astra_bridge import run_expert")
        ),
        "empty_base_shape_gate_handled": (
            "base_has_selection = output_key in control_selection"
            in finalizer
            and "require_same_shape=base_has_selection" in finalizer
        ),
        "attempt1_preserved": (
            'output["attempt_1"] = control_output["attempt_1"]'
            in finalizer
            and "output[\"attempt_1\"] == control_submission["
            in finalizer
        ),
        "astra_fail_open": (
            "Astra expert fail-open" in finalizer
            and "before_expert" in finalizer
        ),
        "submission_written_after_astra": (
            finalizer.rfind('with open("submission.json", "w")')
            > finalizer.find("from astra_bridge import run_expert")
        ),
        "no_task_id_dispatch_in_metric": all(
            token not in metric
            for token in ("0934a4d8", "8e5c0c38", "4c7dc4dd")
        ),
        "manifest_hash_matches": (
            _sha256(NOTEBOOK) == manifest["treatment_sha256"]
        ),
        "metadata_private": metadata.get("is_private") is True,
        "metadata_gpu": metadata.get("enable_gpu") is True,
        "metadata_offline": metadata.get("enable_internet") is False,
        "metadata_l4": metadata.get("machine_shape") == "NvidiaL4",
        "competition_exact": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-2"],
        "model_exact": metadata.get("model_sources")
        == [
            "sorokin/qwen3_4b_grids15_sft139/"
            "Transformers/bfloat16/1"
        ],
        "no_embedded_credentials": "KAGGLE_API_TOKEN" not in all_source,
        "under_upload_limit": NOTEBOOK.stat().st_size < 1_000_000,
        "authorization_closed": all(
            value is False
            for value in manifest["authorization"].values()
        ),
    }
    report = {
        "schema_version": 1,
        "control": str(CONTROL),
        "candidate": str(CANDIDATE),
        "control_sha256": _sha256(CONTROL),
        "treatment_sha256": _sha256(NOTEBOOK),
        "notebook_bytes": NOTEBOOK.stat().st_size,
        "compiled_writefile_cells": compiled,
        "checks": checks,
        "failed": sorted(
            name for name, ok in checks.items() if not ok
        ),
        "ok": all(checks.values()),
        "claim_boundary": (
            "Static candidate validation only. It does not prove hidden score, "
            "runtime fit, dev success, or scoring authorization."
        ),
    }
    return report


def main() -> None:
    report = validate()
    REPORT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
