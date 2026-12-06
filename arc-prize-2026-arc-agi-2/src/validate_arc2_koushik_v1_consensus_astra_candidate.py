"""Validate the consensus-on-Astra candidate against its exact control."""

from __future__ import annotations

import ast
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_consensus_astra_expert"
)
CONTROL = (
    ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_astra_expert"
)
NOTEBOOK = (
    CANDIDATE
    / "candidate_arc2_koushik_v1_consensus_astra_expert.ipynb"
)
CONTROL_NOTEBOOK = (
    CONTROL / "candidate_arc2_koushik_v1_astra_expert.ipynb"
)
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
AUDIT = ROOT / "research" / "ARC2_CONSENSUS_SELECTOR_AUDIT_20261030.json"
OUTPUT = (
    ROOT
    / "research"
    / "ARC2_KOUSHI_V1_CONSENSUS_ASTRA_VALIDATION.json"
)
DECODER_CELL = 3
FINALIZER_CELL = 10


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def main() -> None:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    decoder = _source(notebook["cells"][DECODER_CELL])
    finalizer = _source(notebook["cells"][FINALIZER_CELL])
    all_source = "\n".join(_source(cell) for cell in notebook["cells"])
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/test_score_consensus_probmul.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    checks = {
        "notebook_json": isinstance(notebook.get("cells"), list),
        "notebook_under_1mb": NOTEBOOK.stat().st_size < 1_000_000,
        "cell_count_exact": (
            len(notebook["cells"]) == len(control["cells"])
        ),
        "only_decoder_and_finalizer_changed": all(
            _source(notebook["cells"][index])
            == _source(control["cells"][index])
            for index in range(len(control["cells"]))
            if index not in {DECODER_CELL, FINALIZER_CELL}
        ),
        "selector_defined_once": (
            decoder.count("def score_consensus_probmul(") == 1
        ),
        "selector_uses_kgmon_agreement": (
            "np.array_equal(np.asarray(kgmon[0]), np.asarray(probmul[0]))"
            in decoder
        ),
        "selector_explicitly_called": (
            "decoder.run_selection_algo(score_consensus_probmul)"
            in finalizer
        ),
        "default_kgmon_preserved": (
            "def run_selection_algo(self, selection_algorithm=score_kgmon):"
            in decoder
        ),
        "astra_modules_preserved": all(
            _source(notebook["cells"][index])
            == _source(control["cells"][index])
            for index in (7, 8, 9)
        ),
        "astra_attempt1_guard_preserved": (
            'assert after["attempt_1"] == before["attempt_1"]'
            in finalizer
        ),
        "internet_disabled": metadata.get("enable_internet") is False,
        "private_kernel": metadata.get("is_private") is True,
        "competition_attached": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-2"],
        "local_authorization_closed": all(
            value is False
            for value in manifest.get("authorization", {}).values()
        ),
        "shadow_status_recorded": (
            manifest.get("promotion_status") == "shadow_only"
        ),
        "offline_audit_ok": audit.get("ok") is True,
        "offline_no_seed_losses": all(
            not row["consensus"]["lost"]
            and not row["astra_stack"]["lost"]
            for row in audit["seeds"].values()
        ),
        "offline_positive_mean": (
            audit["summary"]["mean_delta_without_astra"] > 0
            and audit["summary"]["mean_delta_with_astra"] > 0
        ),
        "unit_tests": completed.returncode == 0,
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
    ast.parse(decoder.split("\n", 1)[1])
    ast.parse(finalizer)
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(CANDIDATE),
        "notebook_sha256": _sha(NOTEBOOK),
        "control_notebook_sha256": _sha(CONTROL_NOTEBOOK),
        "checks": checks,
        "ok": all(checks.values()),
        "unit_test_output": completed.stdout.strip(),
        "claim_boundary": (
            "Two public seed archives and local AST/validator evidence only. "
            "The selector gate was chosen retrospectively and has no hidden-"
            "score evidence."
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
