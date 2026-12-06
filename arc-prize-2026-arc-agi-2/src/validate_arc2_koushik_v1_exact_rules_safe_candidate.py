"""Validate the exact-rule safe ARC2 candidate package."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.arc2_exact_rule_safe_overlay import (
    apply_safe_rules,
    submission_from_rules_only,
)


BUILD_DIR = ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_exact_rules_safe"
NOTEBOOK = BUILD_DIR / "candidate_arc2_koushik_v1_exact_rules_safe.ipynb"
METADATA = BUILD_DIR / "kernel-metadata.json"
MANIFEST = BUILD_DIR / "candidate_manifest.json"
BASE_NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
    / "candidate_arc2_koushik_v1_astra_expert.ipynb"
)
RULES_SOURCE = (
    ROOT
    / "research"
    / "public_refresh_20261101"
    / "trm_source_cd"
    / "merge_agreement.py"
)
OVERLAY_SOURCE = ROOT / "src" / "arc2_exact_rule_safe_overlay.py"
OUTPUT = ROOT / "research" / "ARC2_KOUSHI_V1_EXACT_RULES_SAFE_VALIDATION.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _embedded(notebook: dict[str, Any]) -> dict[str, str]:
    modules = {}
    for cell in notebook["cells"]:
        text = _source(cell)
        if not text.startswith("%%writefile "):
            continue
        header, _, body = text.partition("\n")
        modules[header.split(maxsplit=1)[1].strip()] = body
    return modules


def main() -> None:
    notebook = _load(NOTEBOOK)
    base = _load(BASE_NOTEBOOK)
    metadata = _load(METADATA)
    manifest = _load(MANIFEST)
    modules = _embedded(notebook)
    all_text = "\n".join(_source(cell) for cell in notebook["cells"])
    finalizer = next(
        _source(cell)
        for cell in notebook["cells"]
        if "decoder.load_decoded_results" in _source(cell)
    )
    compile_errors = {}
    for name in ("merge_agreement.py", "arc2_exact_rule_safe_overlay.py"):
        try:
            compile(modules[name], f"<{name}>", "exec")
        except SyntaxError as exc:
            compile_errors[name] = f"{type(exc).__name__}: {exc}"
    try:
        compile(finalizer, "<finalizer>", "exec")
    except SyntaxError as exc:
        compile_errors["finalizer"] = f"{type(exc).__name__}: {exc}"

    evaluation = _load(ROOT / "input" / "arc-agi_evaluation_challenges.json")
    eval_solutions = _load(ROOT / "input" / "arc-agi_evaluation_solutions.json")
    baseline = _load(ROOT / "research" / "submission_local_astra.json")
    eval_submission = {
        task_id: baseline[task_id] for task_id in evaluation
    }
    eval_after, eval_summary = apply_safe_rules(
        evaluation,
        eval_submission,
        task_ids=set(evaluation),
    )

    placeholder = _load(ROOT / "input" / "arc-agi_test_challenges.json")
    training_solutions = _load(ROOT / "input" / "arc-agi_training_solutions.json")
    rule_only, rule_summary = submission_from_rules_only(placeholder)
    correct = 0
    for task_id in rule_summary["activated"]:
        task, index = task_id.split(":")
        prediction = np.asarray(
            rule_only[task][int(index)]["attempt_2"],
            dtype=int,
        )
        truth = np.asarray(training_solutions[task][int(index)], dtype=int)
        correct += int(np.array_equal(prediction, truth))

    checks = {
        "base_hash_pinned": (
            _sha(BASE_NOTEBOOK) == manifest["base"]["notebook_sha256"]
        ),
        "cell_count_increased_by_two": (
            len(notebook["cells"]) == len(base["cells"]) + 2
        ),
        "rules_source_hash_exact": (
            hashlib.sha256(modules["merge_agreement.py"].encode()).hexdigest()
            == _sha(RULES_SOURCE)
            == manifest["single_treatment"]["rule_source_sha256"]
        ),
        "overlay_source_embedded": (
            "def apply_safe_rules("
            in modules["arc2_exact_rule_safe_overlay.py"]
        ),
        "embedded_sources_compile": not compile_errors,
        "near2_rule_excluded": (
            'reason.startswith("near2:")'
            in modules["arc2_exact_rule_safe_overlay.py"]
        ),
        "attempt_1_guard": (
            'after["attempt_1"] == before["attempt_1"]' in finalizer
        ),
        "fail_open_restores_pre_exact": (
            "submission = exact_rule_before" in finalizer
            and "Exact-rule overlay fail-open" in finalizer
        ),
        "evaluation_no_activation": (
            eval_summary["activated_count"] == 0
            and eval_after == eval_submission
        ),
        "evaluation_attempt_1_unchanged": eval_summary[
            "attempt_1_unchanged"
        ],
        "placeholder_activation_68": (
            rule_summary["activated_count"] == 68
        ),
        "placeholder_rule_precision_1": correct
        == rule_summary["activated_count"],
        "private": metadata.get("is_private") is True,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "correct_competition": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-2"],
        "authorization_closed": all(
            value is False
            for value in manifest["authorization"].values()
        ),
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(BUILD_DIR),
        "checks": checks,
        "ok": all(checks.values()),
        "compile_errors": compile_errors,
        "notebook_sha256": _sha(NOTEBOOK),
        "metadata_sha256": _sha(METADATA),
        "evaluation": eval_summary,
        "placeholder": {
            **rule_summary,
            "known_correct": correct,
            "known_precision": (
                correct / rule_summary["activated_count"]
                if rule_summary["activated_count"]
                else 0.0
            ),
        },
        "claim_boundary": (
            "Static validation and public-label replay only. The local test "
            "challenge is a public training-task placeholder, not the hidden "
            "scoring set."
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
