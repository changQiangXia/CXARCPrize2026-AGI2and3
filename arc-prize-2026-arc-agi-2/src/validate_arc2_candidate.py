"""Static readiness and provenance audit for the ARC-AGI-2 candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CANDIDATE = ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive"
DEFAULT_AUDIT = ROOT / "research" / "SELECTION_AUDIT.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def cell_source(cell: dict) -> str:
    source = cell.get("source", "")
    return "".join(source) if isinstance(source, list) else source


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, default=DEFAULT_CANDIDATE)
    parser.add_argument("--audit", type=Path, default=DEFAULT_AUDIT)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    metadata_path = args.candidate / "kernel-metadata.json"
    notebook_path = args.candidate / "candidate_nvarc_adaptive.ipynb"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    sources = [cell_source(cell) for cell in notebook.get("cells", [])]
    source = "\n".join(sources)
    audit = json.loads(args.audit.read_text(encoding="utf-8"))
    hidden_smoke_path = ROOT / "research" / "HIDDEN_SCHEMA_SMOKE.json"
    hidden_smoke = (
        json.loads(hidden_smoke_path.read_text(encoding="utf-8"))
        if hidden_smoke_path.is_file()
        else {}
    )
    test_challenges = json.loads(
        (ROOT / "input" / "arc-agi_test_challenges.json").read_text(
            encoding="utf-8"
        )
    )

    checks = {
        "private_kernel": metadata.get("is_private") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "correct_competition": "arc-prize-2026-arc-agi-2"
        in metadata.get("competition_sources", []),
        "notebook_matches_metadata": notebook_path.name
        == metadata.get("code_file"),
        "ttt_rank_fusion_selector_present": (
            "run_rank_fusion_selection_algo" in source
        ),
        "rank_fusion_selection_called": (
            "decoder.run_rank_fusion_selection_algo()" in source
        ),
        "pass_split_present": "split_passes" in source,
        "competition_rerun_branch": "KAGGLE_IS_COMPETITION_RERUN" in source,
        "no_kaggle_submit_call": "kaggle competitions submit"
        not in source,
        "selection_fails_instead_of_placeholder": (
            "submission = data.get_submission()" not in source
        ),
        "submission_requires_complete_coverage": (
            "def get_submission(self, results=None, require_complete=False)"
            in source
            and "complete_submission_with_fallback(" in source
            and "assert_submission_complete(" in source
            and "fallback outputs:" in source
        ),
        "no_placeholder_fallback_text": (
            "writing placeholder submission" not in source
        ),
        "no_placeholder_as_candidate": "submission_gated_best_pass.json"
        not in source,
        "selection_manifest_present": "selection_manifest.json" in source,
        "hidden_schema_smoke_pass": (
            hidden_smoke.get("schema_complete") is True
            and hidden_smoke.get("task_count") == len(test_challenges)
            and hidden_smoke.get("output_count")
            == sum(
                len(task["test"])
                for task in test_challenges.values()
            )
            and hidden_smoke.get("attempt_keys_valid") is True
            and hidden_smoke.get("task_ids_match_sample") is True
            and hidden_smoke.get("output_counts_match_sample") is True
        ),
    }
    strategy_names = {
        row["name"] for row in audit.get("strategies", [])
    }
    checks["audit_has_gated_rank_vote_q0.4"] = (
        "gated_rank_vote_q0.4" in strategy_names
    )
    selected_strategy = next(
        row
        for row in audit.get("strategies", [])
        if row.get("name") == "gated_rank_vote_q0.4"
    )
    checks["rank_fusion_has_no_audit_losses"] = not selected_strategy.get(
        "lost"
    )
    checks["rank_fusion_public_score_at_least_30_5"] = float(
        selected_strategy.get("score", 0.0)
    ) >= 30.5
    checks["audit_covers_120_tasks"] = audit.get("task_count") == 120
    checks["fixed_folds_present"] = bool(audit.get("task_folds"))
    checks["no_failed_checks"] = all(checks.values())

    secret_patterns = [
        re.compile(r"KAGGLE_KEY", re.I),
        re.compile(r"KAGGLE_API_TOKEN", re.I),
        re.compile(r"KGAT_[A-Za-z0-9]"),
        re.compile(r"BEGIN (RSA|OPENSSH|PRIVATE) KEY"),
    ]
    secret_hits = sorted(
        str(path.relative_to(ROOT))
        for path in args.candidate.rglob("*")
        if path.is_file()
        and not path.name.endswith(".safetensors")
        and any(
            pattern.search(path.read_text(errors="ignore"))
            for pattern in secret_patterns
        )
    )
    checks["no_credentials"] = not secret_hits
    checks["no_failed_checks"] = all(checks.values())

    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(args.candidate.resolve()),
        "baseline": {
            "name": "mikelou1-lb3389",
            "public_claim": 33.89,
            "source": "research/kernels/mikelou1-lb3389",
        },
        "files": {
            "notebook": {
                "path": str(notebook_path.relative_to(ROOT)),
                "sha256": sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path.relative_to(ROOT)),
                "sha256": sha256(metadata_path),
            },
        },
        "evaluation": {
            "task_count": audit.get("task_count"),
            "output_count": audit.get("output_count"),
            "seed0": audit.get("runs", {}).get("run0"),
            "seed1": audit.get("runs", {}).get("run1"),
            "selected_strategy": selected_strategy,
        },
        "checks": checks,
        "secret_hits": secret_hits,
        "ready_for_dev_request": checks["no_failed_checks"],
    }
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, indent=2) + "\n",
            encoding="utf-8",
        )
        print("wrote", args.output)
    print(json.dumps(checks, indent=2))
    if not report["ready_for_dev_request"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
