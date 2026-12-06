"""Validate the ARC2 uncovered-output tail candidate before dev."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_uncovered_tail"
)
CONTROL = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
)
NOTEBOOK = CANDIDATE / "candidate_arc2_koushik_v1_uncovered_tail.ipynb"
CONTROL_NOTEBOOK = (
    CONTROL / "candidate_arc2_koushik_v1_astra_expert.ipynb"
)
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
OUTPUT = (
    ROOT
    / "research"
    / "ARC2_KOUSHI_V1_UNCOVERED_TAIL_VALIDATION.json"
)


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    all_source = "\n".join(source(cell) for cell in notebook["cells"])
    runtime = source(notebook["cells"][7])
    decoder = source(notebook["cells"][3])
    solver = source(notebook["cells"][4])
    starter = source(notebook["cells"][5])
    finalizer = source(notebook["cells"][11])
    try:
        for text in (runtime, decoder, solver, starter, finalizer):
            body = (
                text.split("\n", 1)[1]
                if text.startswith("%%writefile ")
                else text
            )
            compile(body, "<candidate-cell>", "exec")
        cells_compile = True
    except SyntaxError:
        cells_compile = False
    checks = {
        "notebook_json": isinstance(notebook.get("cells"), list),
        "notebook_under_1mb": NOTEBOOK.stat().st_size < 1_000_000,
        "exact_cell_count": len(notebook["cells"]) == len(control["cells"]) + 1,
        "control_prefix_exact": all(
            source(notebook["cells"][index]) == source(control["cells"][index])
            for index in (0, 1, 2, 6)
        ),
        "astra_modules_exact": all(
            source(notebook["cells"][index + 1])
            == source(control["cells"][index])
            for index in range(7, 10)
        ),
        "control_tail_exact": (
            source(notebook["cells"][12]) == source(control["cells"][11])
        ),
        "runtime_cell_inserted": "ARC2_UNCOVERED_TAIL_STATUS" in runtime,
        "cells_compile": cells_compile,
        "uncovered_trigger_present": (
            "zero_primary_candidate_output" in all_source
            or "_missing = sorted(_expected - _tail_primary)" in runtime
        ),
        "missing_output_detection": (
            "_expected - _tail_primary" in runtime
            and "_tail_tasks" in runtime
        ),
        "tail_suffix_p3": 'ARC_OUTPUT_SUFFIX": ".p3"' in runtime,
        "tail_seeds_exact": all(
            token in runtime
            for token in (
                'ARC_TRAIN_SEED": "31"',
                'ARC_LORA_SEED": "211"',
                'ARC_EVAL_SEED": "47"',
                'ARC_SCORE_SEED": "31047"',
            )
        ),
        "tail_cap_12": "[:12]" in runtime,
        "minimum_remaining_1800": "_tail_remaining < 1800" in runtime,
        "fail_open_runtime": "except Exception as _tail_exc" in runtime,
        "uncovered_selector_present": (
            "run_uncovered_tail_selection_algo" in decoder
        ),
        "finalizer_uses_uncovered_selector": (
            "run_uncovered_tail_selection_algo" in finalizer
        ),
        "no_primary_overwrite_by_selector": (
            "if primary_samples:" in decoder
            and "primary.get(output_key) or tail.get(output_key)" in decoder
        ),
        "tail_queue_supported": "ARC_TAIL_TASKS" in starter,
        "remote_model_path_resolver": (
            "def resolve_model_dir():" in solver
            and "model_name=resolve_model_dir()," in solver
            and 'glob.glob("/kaggle/input/**/config.json"' in solver
        ),
        "visible_dev_exercises_uncovered_tail": (
            "{'291dc1e1'}" in runtime
        ),
        "visible_dev_tail_failure_is_loud": (
            "visible-dev tail failure" in runtime
            and "KAGGLE_IS_COMPETITION_RERUN" in runtime
        ),
        "metadata_private": metadata.get("is_private") is True,
        "metadata_gpu": metadata.get("enable_gpu") is True,
        "metadata_internet_disabled": metadata.get("enable_internet") is False,
        "metadata_competition": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-2"],
        "kernel_id_exact": metadata.get("id")
        == "intoxicatinglips/arc2-koushik-v1-uncovered-tail",
        "control_hash_matches": manifest.get("control", {}).get(
            "notebook_sha256"
        )
        == sha256(CONTROL_NOTEBOOK),
        "notebook_hash_matches_manifest": manifest.get("files", {})
        .get("notebook", {})
        .get("sha256")
        == sha256(NOTEBOOK),
        "no_submission_call": all(
            token not in all_source
            for token in (
                "kaggle competitions submit",
                "competition_submit(",
                "/api/v1/competitions/submissions",
            )
        ),
        "no_credentials_embedded": all(
            token not in all_source
            for token in (
                "KAGGLE_API_TOKEN=",
                "KAGGLE_KEY=",
                "BEGIN RSA PRIVATE KEY",
            )
        ),
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(CANDIDATE),
        "notebook_sha256": sha256(NOTEBOOK),
        "control_notebook_sha256": sha256(CONTROL_NOTEBOOK),
        "checks": checks,
        "ok": all(checks.values()),
        "claim_boundary": (
            "Static preflight only. Full dual-pass behavior and hidden score "
            "remain unverified before remote dev."
        ),
    }
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
