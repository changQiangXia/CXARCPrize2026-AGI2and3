"""Validate the bounded conditional C-pass candidate."""

from __future__ import annotations

import ast
import bz2
import hashlib
import importlib.util
import json
import pickle
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = (
    ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_conditional_c"
)
CONTROL = (
    ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_astra_expert"
)
NOTEBOOK = CANDIDATE / "candidate_arc2_koushik_v1_conditional_c.ipynb"
CONTROL_NOTEBOOK = (
    CONTROL / "candidate_arc2_koushik_v1_astra_expert.ipynb"
)
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
EXACT_A = ROOT / "research" / "local_ttt_consensus_panel" / "inference_outputs"
ARCHIVED_C = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
    / "experiments"
    / "b5ca_seedC"
    / "inference_outputs"
)
OUTPUT = ROOT / "research" / "ARC2_CONDITIONAL_C_VALIDATION.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _decoder_module(tmp_path: Path):
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    source = _source(notebook["cells"][3]).split("\n", 1)[1]
    path = tmp_path / "candidate_decoder.py"
    path.write_text(source, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(
        "conditional_c_candidate_decoder",
        path,
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _load_bz2_samples(
    path: Path,
    *,
    prefix: str = "",
    output_key: str | None = None,
) -> dict[str, dict]:
    samples = {}
    for file_path in sorted(path.iterdir()):
        if not file_path.is_file():
            continue
        if output_key is not None and not file_path.name.startswith(
            output_key + "."
        ):
            continue
        with bz2.BZ2File(file_path) as handle:
            outputs = pickle.load(handle)
        for index, sample in enumerate(outputs):
            sample_id = f"{file_path.name}{prefix}.out{index}"
            samples[sample_id] = sample
    return samples


def _tail_only_samples(path: Path) -> dict[str, dict]:
    samples = {}
    for file_path in sorted(path.iterdir()):
        if ".p2" not in file_path.name.split(".out", 1)[0]:
            continue
        with bz2.BZ2File(file_path) as handle:
            outputs = pickle.load(handle)
        for index, sample in enumerate(outputs):
            sample_id = (
                file_path.name.replace(".p2", ".p3")
                + f".out{index}"
            )
            samples[sample_id] = sample
    return samples


def main() -> None:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    decoder_source = _source(notebook["cells"][3])
    solver_source = _source(notebook["cells"][4])
    starter_source = _source(notebook["cells"][5])
    runtime_source = _source(notebook["cells"][7])
    finalizer_source = _source(notebook["cells"][11])
    all_source = "\n".join(_source(cell) for cell in notebook["cells"])
    with tempfile.TemporaryDirectory() as temporary:
        module = _decoder_module(Path(temporary))
        exact_panel = {
            output_key: _load_bz2_samples(
                EXACT_A,
                output_key=output_key,
            )
            for output_key in (
                "6e453dd6_0",
                "53fb4810_0",
                "b5ca7ac4_0",
            )
        }
        exact_a = exact_panel["b5ca7ac4_0"]
        archived_c = _tail_only_samples(ARCHIVED_C)
        solver = module.ArcDecoder(None, 2)
        solver.decoded_results = {
            "b5ca7ac4_0": {**exact_a, **archived_c}
        }
        selected = solver.run_gated_pass_selection_algo(quantile=0.4)
        solutions = json.loads(
            (ROOT / "input" / "arc-agi_evaluation_solutions.json")
            .read_text(encoding="utf-8")
        )
        queries = json.loads(
            (ROOT / "input" / "arc-agi_evaluation_challenges.json")
            .read_text(encoding="utf-8")
        )
        truth = np.asarray(solutions["b5ca7ac4"][0])
        integrated_truth = bool(
            any(
                np.array_equal(grid, truth)
                for grid in selected["b5ca7ac4_0"][:2]
            )
        )
        exact_a_rank = module.ranked_kgmon(exact_a)
        archived_c_rank = module.ranked_kgmon(archived_c)
        tail_selection = module.select_low_support_tail_tasks(
            exact_panel,
            ["6e453dd6", "53fb4810", "b5ca7ac4"],
            quantile=0.4,
            max_support=3,
            max_tasks=32,
        )
        exact_a_truth = bool(
            any(
                np.array_equal(grid, truth)
                for _, grid in exact_a_rank[:2]
            )
        )
        archived_c_truth = bool(
            any(
                np.array_equal(grid, truth)
                for _, grid in archived_c_rank[:2]
            )
        )
        tail_stronger = bool(
            archived_c_rank[0][0] > exact_a_rank[0][0]
        )
        astra_local_work = (
            ROOT
            / "kaggle_kernels"
            / "candidate_arc2_koushik_v1_astra_expert"
            / "local_work"
        )
        if str(astra_local_work) not in sys.path:
            sys.path.insert(0, str(astra_local_work))
        from astra_bridge import run_expert

        grids = selected["b5ca7ac4_0"]
        selected_submission = {
            "b5ca7ac4": [
                {
                    "attempt_1": np.asarray(grids[0]).tolist(),
                    "attempt_2": np.asarray(grids[1]).tolist(),
                }
            ]
        }
        stacked_submission, stacked_diagnostics = run_expert(
            {"b5ca7ac4": queries["b5ca7ac4"]},
            selected_submission,
            promote=True,
            time_budget_seconds=300,
        )
        stacked_truth = bool(
            any(
                np.array_equal(
                    np.asarray(stacked_submission["b5ca7ac4"][0][name]),
                    truth,
                )
                for name in ("attempt_1", "attempt_2")
            )
        )
        stacked_attempt1_unchanged = bool(
            stacked_submission["b5ca7ac4"][0]["attempt_1"]
            == selected_submission["b5ca7ac4"][0]["attempt_1"]
        )

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "tests/test_arc2_conditional_c_selector.py",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    runtime_completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "src.audit_arc2_conditional_c_runtime",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    runtime_audit = (
        json.loads(runtime_completed.stdout)
        if runtime_completed.returncode == 0
        else {"ok": False, "stderr": runtime_completed.stderr[-1000:]}
    )
    checks = {
        "notebook_json": isinstance(notebook.get("cells"), list),
        "notebook_under_1mb": NOTEBOOK.stat().st_size < 1_000_000,
        "cell_count_exact": (
            len(notebook["cells"]) == len(control["cells"]) + 1
        ),
        "decoder_has_gate": (
            "def run_gated_pass_selection_algo" in decoder_source
            and "def ranked_kgmon" in decoder_source
            and "def select_low_support_tail_tasks" in decoder_source
        ),
        "decoder_skips_partial_files": (
            "skipping unreadable result file" in decoder_source
        ),
        "solver_seed_contract": all(
            token in solver_source
            for token in (
                "ARC_TRAIN_SEED",
                "ARC_LORA_SEED",
                "ARC_EVAL_SEED",
                "ARC_SCORE_SEED",
            )
        ),
        "solver_output_suffix": (
            "ARC_OUTPUT_SUFFIX" in solver_source
            and "subkey + pass_output_suffix" in solver_source
        ),
        "starter_tail_queue": (
            "ARC_TAIL_TASKS" in starter_source
            and "task_keys = json.load(tail_file)" in starter_source
        ),
        "runtime_tail_cap": (
            "max_tail_tasks" not in runtime_source
            and "max_tasks=32" in runtime_source
        ),
        "runtime_quantile": "0.4" in runtime_source,
        "runtime_support_gate": (
            "max_support=3" in runtime_source
            and "_tail_select(" in runtime_source
        ),
        "runtime_clears_worker_sentinels": (
            'unlink(missing_ok=True)' in runtime_source
        ),
        "runtime_seed_c": all(
            token in runtime_source
            for token in ('"ARC_TRAIN_SEED": "31"', '"ARC_LORA_SEED": "211"', '"ARC_EVAL_SEED": "47"')
        ),
        "runtime_fail_open": "except Exception" in runtime_source,
        "runtime_preserves_dev_scope": (
            "_tail_local_allowed" in runtime_source
        ),
        "finalizer_gate": (
            "run_gated_pass_selection_algo(quantile=0.4)"
            in finalizer_source
        ),
        "astra_modules_preserved": all(
            _source(notebook["cells"][candidate_index])
            == _source(control["cells"][control_index])
            for candidate_index, control_index in (
                (8, 7),
                (9, 8),
                (10, 9),
            )
        ),
        "astra_attempt1_guard_preserved": (
            'assert after["attempt_1"] == before["attempt_1"]'
            in finalizer_source
        ),
        "exact_a_misses_truth": not exact_a_truth,
        "archived_c_has_truth_top2": archived_c_truth,
        "tail_pass_stronger": tail_stronger,
        "integrated_c_recovers_truth": integrated_truth,
        "astra_preserves_recovered_truth": stacked_truth,
        "astra_attempt1_unchanged_after_c": stacked_attempt1_unchanged,
        "exact_panel_selects_only_b5ca": (
            tail_selection["tasks"] == ["b5ca7ac4"]
        ),
        "internet_disabled": metadata.get("enable_internet") is False,
        "private_kernel": metadata.get("is_private") is True,
        "competition_attached": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-2"],
        "shadow_status": manifest.get("promotion_status") == "shadow_only",
        "local_authorization_closed": all(
            value is False
            for value in manifest.get("authorization", {}).values()
        ),
        "unit_tests": completed.returncode == 0,
        "runtime_dry_run": runtime_audit.get("ok") is True,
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
                "BEGIN OPENSSH PRIVATE KEY",
            )
        ),
    }
    for index in (3, 4, 5, 7, 11):
        source = _source(notebook["cells"][index])
        if source.startswith("%%writefile"):
            source = source.split("\n", 1)[1]
        ast.parse(source)
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(CANDIDATE),
        "notebook_sha256": _sha(NOTEBOOK),
        "control_notebook_sha256": _sha(CONTROL_NOTEBOOK),
        "integrated_evidence": {
            "output": "b5ca7ac4_0",
            "exact_a_truth_in_top2": exact_a_truth,
            "archived_c_truth_in_top2": archived_c_truth,
            "archived_c_tail_stronger": tail_stronger,
            "gated_selection_recovers_truth": integrated_truth,
            "astra_preserves_recovered_truth": stacked_truth,
            "astra_attempt1_unchanged_after_c": stacked_attempt1_unchanged,
            "astra_diagnostics": stacked_diagnostics,
            "exact_panel_tail_tasks": tail_selection["tasks"],
        },
        "checks": checks,
        "ok": all(checks.values()),
        "unit_test_output": completed.stdout.strip(),
        "runtime_dry_run": runtime_audit,
        "claim_boundary": (
            "Static, unit and archived-candidate integration evidence only. "
            "The full tail-pass runtime and hidden score remain unverified."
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
