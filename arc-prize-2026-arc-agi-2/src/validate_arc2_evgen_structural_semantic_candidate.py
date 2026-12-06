"""Static validation for the safe Evgen structural-semantic candidate."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import nbformat


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_evgen_structural_semantic"
)
NOTEBOOK = CANDIDATE / "source.ipynb"
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
HORIZONTAL = ROOT / "src" / "arc2_horizontal_motion_expert.py"
AB_REPLAY = (
    ROOT
    / "research"
    / "ARC2_EVGEN_CROSS_EXPERTS_KEY3_REPLAY_20261102.json"
)
PANEL_REPLAY = (
    ROOT
    / "research"
    / "ARC2_EVGEN_STRUCTURAL_SEMANTIC_PANEL_REPLAYS_20261102.json"
)
REPORT = (
    ROOT
    / "research"
    / "ARC2_EVGEN_STRUCTURAL_SEMANTIC_VALIDATION.json"
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def validate() -> dict:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    replay = json.loads(AB_REPLAY.read_text(encoding="utf-8"))
    panel_replay = json.loads(
        PANEL_REPLAY.read_text(encoding="utf-8")
    )
    nbformat.validate(
        notebook,
        version=4,
        version_minor=5,
    )
    all_source = "\n".join(
        _source(cell) for cell in notebook["cells"]
    )
    writefile_cells = {}
    compiled = []
    for index, cell in enumerate(notebook["cells"]):
        source = _source(cell)
        if not source.startswith("%%writefile "):
            continue
        first, body = source.split("\n", 1)
        filename = first.removeprefix("%%writefile ").strip()
        writefile_cells[filename] = source
        compile(body, f"<cell-{index}:{filename}>", "exec")
        compiled.append(index)
    finalizer = next(
        _source(cell)
        for cell in notebook["cells"]
        if "finalizer_code = r'''" in _source(cell)
    ).split("finalizer_code = r'''", 1)[1].split("'''", 1)[0]
    compile(finalizer, "<semantic-finalizer>", "exec")
    horizontal_body = writefile_cells[
        "arc2_horizontal_motion_expert.py"
    ].split("\n", 1)[1].rstrip() + "\n"
    checks = {
        "nbformat_valid": True,
        "writefile_modules_compile": len(compiled) >= 11,
        "embedded_finalizer_compiles": True,
        "horizontal_module_exact": (
            horizontal_body
            == HORIZONTAL.read_text(encoding="utf-8")
        ),
        "horizontal_module_once": (
            all_source.count(
                "%%writefile arc2_horizontal_motion_expert.py\n"
            )
            == 1
        ),
        "no_pixel_guard_module": (
            "%%writefile arc2_pixel_guard.py\n" not in all_source
        ),
        "horizontal_before_astra": (
            finalizer.index(
                "from arc2_horizontal_motion_expert import"
            )
            < finalizer.index(
                "from astra_bridge import run_expert"
            )
        ),
        "horizontal_precedence_over_astra": (
            "for key,value in horizontal_attempts.items():"
            in finalizer
        ),
        "semantic_attempt1_guard": (
            "assert after['attempt_1']==before['attempt_1']"
            in finalizer
        ),
        "semantic_fail_open": (
            "[horizontal semantic] safely reverted"
            in finalizer
        ),
        "astra_fail_open": (
            "[V22 Astra] safely reverted" in finalizer
        ),
        "no_task_id_dispatch_horizontal": all(
            task_id not in horizontal_body
            for task_id in (
                "0934a4d8",
                "3dc255db",
                "4c7dc4dd",
                "b5ca7ac4",
            )
        ),
        "no_submit_call": "competitions.submit" not in all_source,
        "no_embedded_credentials": (
            "KAGGLE_API_TOKEN" not in all_source
        ),
        "private": metadata.get("is_private") is True,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "l4": metadata.get("machine_shape") == "NvidiaL4",
        "competition_exact": metadata.get(
            "competition_sources"
        )
        == ["arc-prize-2026-arc-agi-2"],
        "model_exact": metadata.get("model_sources")
        == [
            "konstantinboyko/qwen3-4b-bfloat16-v02-01-01/"
            "Transformers/default/1"
        ],
        "notebook_hash_matches": (
            _sha(NOTEBOOK)
            == manifest["files"]["notebook"]["sha256"]
        ),
        "metadata_hash_matches": (
            _sha(METADATA)
            == manifest["files"]["metadata"]["sha256"]
        ),
        "under_one_megabyte": NOTEBOOK.stat().st_size < 1_000_000,
        "authorization_closed": all(
            value is False
            for value in manifest["authorization"].values()
        ),
        "public_zero_loss": (
            not manifest["evidence"]["public_120"]["final"][
                "lost_vs_structural"
            ]
        ),
        "public_bootstrap_lower_positive": (
            manifest["evidence"]["public_120"]["final"][
                "bootstrap_vs_structural"
            ]["bootstrap_95_ci_points"][0]
            > 0
        ),
        "public_reference_at_least_38_units": (
            manifest["evidence"]["public_120"]["scores"]["final"]
            >= 38.3
        ),
        "matched_ab_semantic_gain": (
            "b5ca7ac4_0"
            in replay["result"]["semantic"]["gained"]
        ),
        "matched_ab_zero_loss": (
            not replay["result"]["final"]["lost_vs_structural"]
        ),
        "matched_ab_attempt1_unchanged": (
            replay["checks"]["attempt1_unchanged"]
        ),
        "existing_panel_replays_ok": panel_replay["ok"],
        "existing_ab2_solved": panel_replay["checks"][
            "ab2_both_tasks_solved"
        ],
        "existing_sparse_gain_present": panel_replay["checks"][
            "sparse_gain_present"
        ],
    }
    report = {
        "schema_version": 1,
        "candidate": str(CANDIDATE),
        "kernel_id": manifest["kernel_id"],
        "notebook_sha256": _sha(NOTEBOOK),
        "metadata_sha256": _sha(METADATA),
        "manifest_sha256": _sha(MANIFEST),
        "notebook_bytes": NOTEBOOK.stat().st_size,
        "compiled_writefile_cells": compiled,
        "checks": checks,
        "failed": sorted(
            name for name, ok in checks.items() if not ok
        ),
        "ok": all(checks.values()),
        "claim_boundary": (
            "Static and existing-local-replay validation only. It does not "
            "prove a hidden score or authorize remote actions."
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
