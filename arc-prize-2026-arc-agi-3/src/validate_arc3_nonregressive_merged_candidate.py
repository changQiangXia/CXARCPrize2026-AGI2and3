"""Validate the local merged nonregressive ARC3 candidate."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import (
    compress_writefile_cells,
    sha256,
    source,
)
from src.build_arc3_nonregressive_candidate import (
    build_notebook as build_safe_notebook,
)
from src.build_arc3_nonregressive_merged_candidate import (
    KERNEL_ID,
    KERNEL_TITLE,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    build_notebook,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT
    / "research"
    / "ARC3_NONREGRESSIVE_MERGED_CANDIDATE_READINESS.json"
)


def validate(
    candidate_dir: Path = OUTPUT_DIR,
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    notebook_path = candidate_dir / NOTEBOOK_NAME
    metadata_path = candidate_dir / "kernel-metadata.json"
    manifest_path = candidate_dir / "candidate_manifest.json"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    merged = build_notebook()
    safe = build_safe_notebook()
    merged_cells = [source(cell) for cell in merged["cells"]]
    safe_cells = [source(cell) for cell in safe["cells"]]
    differing = [
        index
        for index, (left, right) in enumerate(
            zip(merged_cells, safe_cells)
        )
        if left != right
    ]
    text = "\n".join(merged_cells)
    expected_notebook = compress_writefile_cells(merged)
    checks = {
        "kernel_id_matches": metadata.get("id") == KERNEL_ID,
        "kernel_title_matches": metadata.get("title") == KERNEL_TITLE,
        "metadata_private": bool(metadata.get("is_private")),
        "default_profile_is_merged": (
            '_profile_os.environ.get("ARC3_COMPOSITE_PROFILE", "merged")'
            in text
        ),
        "exactly_two_cells_differ_from_safe": (
            len(merged_cells) == len(safe_cells)
            and len(differing) == 2
        ),
        "merged_enables_required_layers": all(
            marker in text
            for marker in (
                'elif _PROFILE == "merged":',
                '"ARC3_HP_EARLY_FORK": "1"',
                '"ARC3_PREDICTION_GATE": "1"',
                '"ARC3_EPISTEMIC_CONTROLLER": "1"',
                '"ARC3_GOAL_PREDICATE_VERIFIER": "1"',
                '"ARC3_EPISTEMIC_EFFECT_MODEL": "0"',
                '"ARC3_EPISTEMIC_CLICK_MODEL": "0"',
            )
        ),
        "merged_retains_safe_controls": all(
            marker in text
            for marker in (
                '"ARC3_SLM_ACTION_PRIOR_RANKER": "bayesian_ucb"',
                '"ARC3_HP_LEVEL1_RETRY_ACTIONS": "170"',
                '"ARC3_HP_LEVEL1_RETRY_STAGED": "1"',
                '"ARC3_PHASE_FAILURE_MIN_SUPPORT": "2"',
                '"ARC3_PHASE_FAILURE_MAX_SUCCESS_PROBABILITY": "0.2"',
                '"ARC3_TOOL_RISK_CONTROL": "1"',
            )
        ),
        "notebook_matches_generator": notebook == expected_notebook,
        "difference_contract_matches": (
            manifest["difference_contract"]["differing_cell_indices"]
            == differing
        ),
        "notebook_hash_matches_manifest": (
            manifest["files"]["notebook"]["sha256"]
            == sha256(notebook_path)
        ),
        "metadata_hash_matches_manifest": (
            manifest["files"]["metadata"]["sha256"]
            == sha256(metadata_path)
        ),
        "below_upload_limit": (
            notebook_path.stat().st_size < 1_000_000
            and manifest["upload"]["below_limit"] is True
        ),
        "no_push_or_run_authorized": not any(
            manifest["authorization"].values()
        ),
        "noninferiority_protocol_is_embedded": (
            manifest["noninferiority_protocol"]["stage0_plan"]
            == "research/experiments/plans/composite_merged_stage0.json"
            and manifest["noninferiority_protocol"][
                "noninferiority_passed"
            ]
            is None
        ),
        "protocol_hashes_match": (
            manifest["files"]["stage0_gate"]["sha256"]
            == sha256(ROOT / "src" / "arc3_nonregressive_stage0_gate.py")
            and manifest["files"]["stage0_plan"]["sha256"]
            == sha256(
                ROOT
                / "research"
                / "experiments"
                / "plans"
                / "composite_merged_stage0.json"
            )
            and manifest["files"]["full_gate_plan"]["sha256"]
            == sha256(
                ROOT
                / "research"
                / "experiments"
                / "plans"
                / "composite_merged_nonregression_8p.json"
            )
            and manifest["files"]["merge_attribution_plan"]["sha256"]
            == sha256(
                ROOT
                / "research"
                / "experiments"
                / "plans"
                / "composite_merge_attribution_8p.json"
            )
        ),
    }
    failed = [name for name, ok in checks.items() if not ok]
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(candidate_dir),
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "default_profile": "merged",
        "notebook_sha256": sha256(notebook_path),
        "notebook_bytes": notebook_path.stat().st_size,
        "differing_cell_indices": differing,
        "authorization": manifest["authorization"],
        "noninferiority_passed": None,
        "claim_boundary": (
            "Static merged-candidate readiness only. No matched run, score, "
            "push, or submission exists."
        ),
    }
    destination = output or DEFAULT_OUTPUT
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(args.candidate, output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
