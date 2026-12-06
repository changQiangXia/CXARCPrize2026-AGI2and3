"""Build the opt-in merged ARC3 nonregressive candidate."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import (
    compress_writefile_cells,
    find_unique,
    lines,
    sha256,
    source,
)
from src.build_arc3_nonregressive_candidate import (
    build_metadata as build_treatment_metadata,
    build_notebook as build_treatment_notebook,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "candidate_duck_memory_composite_merged"
)
NOTEBOOK_NAME = "candidate_duck_memory_composite_merged.ipynb"
KERNEL_ID = (
    "intoxicatinglips/arc3-nonregressive-memory-composite-merged"
)
KERNEL_TITLE = "ARC3 Nonregressive Memory Composite Merged"
STAGE0_GATE = ROOT / "src" / "arc3_nonregressive_stage0_gate.py"
STAGE0_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "composite_merged_stage0.json"
)
FULL_GATE_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "composite_merged_nonregression_8p.json"
)
ATTRIBUTION_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "composite_merge_attribution_8p.json"
)
V3_CONTROL_READINESS = (
    ROOT / "research" / "ARC3_NONREGRESSIVE_V3_CONTROL_READINESS.json"
)


def _replace_once(
    text: str,
    before: str,
    after: str,
    label: str,
) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"{label} must occur exactly once")
    return text.replace(before, after, 1)


def build_notebook() -> dict[str, Any]:
    notebook = build_treatment_notebook()
    cells = copy.deepcopy(notebook["cells"])
    profile_index = find_unique(
        cells,
        lambda text: "ARC3_COMPOSITE_PROFILE_STATUS" in text
        and 'environ.get("ARC3_COMPOSITE_PROFILE", "safe")' in text,
    )
    profile = _replace_once(
        source(cells[profile_index]),
        '_profile_os.environ.get("ARC3_COMPOSITE_PROFILE", "safe")',
        '_profile_os.environ.get("ARC3_COMPOSITE_PROFILE", "merged")',
        "merged default profile",
    )
    cells[profile_index]["source"] = lines(profile)

    title_index = find_unique(
        cells,
        lambda text: text.startswith(
            "# ARC3 Nonregressive Memory Composite"
        ),
    )
    title = _replace_once(
        source(cells[title_index]),
        "# ARC3 Nonregressive Memory Composite\n",
        "# ARC3 Nonregressive Memory Composite Merged\n",
        "merged title",
    )
    title = _replace_once(
        title,
        "defaults to a risk-reduced `safe` profile:\n\n",
        "defaults to the opt-in `merged` profile:\n\n",
        "merged title description",
    )
    title = _replace_once(
        title,
        "Optional activation is fail-open. `merged` adds deterministic "
        "epistemic/goal tools, prediction checks, and early fork on top of "
        "the safe controls; `full` reproduces the aggressive composite; "
        "`v3` disables every optional layer while retaining solved-level "
        "memory for matched controls.\n",
        "This artifact enables all non-learned deterministic mechanisms on "
        "top of the safe UCB top3, staged retry, Beta phase guard, and "
        "tool-risk controls. Learned effect/click policies and recovery "
        "hints remain disabled.\n",
        "merged title profile note",
    )
    cells[title_index]["source"] = lines(title)
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = build_treatment_metadata()
    metadata["id"] = KERNEL_ID
    metadata["title"] = KERNEL_TITLE
    metadata["code_file"] = NOTEBOOK_NAME
    return metadata


def build(output_dir: Path = OUTPUT_DIR, *, force: bool = False) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    manifest_path = output_dir / "candidate_manifest.json"
    if not force and any(
        path.exists()
        for path in (notebook_path, metadata_path, manifest_path)
    ):
        raise RuntimeError(f"merged candidate output already exists: {output_dir}")

    treatment_notebook = build_treatment_notebook()
    merged_notebook = build_notebook()
    treatment_cells = [
        source(cell) for cell in treatment_notebook["cells"]
    ]
    merged_cells = [source(cell) for cell in merged_notebook["cells"]]
    differing_cells = [
        index
        for index, (treatment, merged) in enumerate(
            zip(treatment_cells, merged_cells)
        )
        if treatment != merged
    ]
    if len(treatment_cells) != len(merged_cells) or len(differing_cells) != 2:
        raise RuntimeError(
            "merged candidate must differ from safe in exactly title and "
            f"profile cells; found {differing_cells}"
        )

    notebook = compress_writefile_cells(merged_notebook)
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(
            notebook,
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "default_profile": "merged",
        "base_candidate": (
            "candidate_duck_memory_composite_nonregressive"
        ),
        "merge_sources": [
            "candidate_duck_memory_composite_nonregressive:safe",
            (
                "candidate_duck_memory_composite_top3_phase_goal_"
                "epistemic_lean"
            ),
        ],
        "difference_contract": {
            "source_cells_compared": len(merged_cells),
            "differing_cell_indices": differing_cells,
            "allowed_differences": [
                "default ARC3_COMPOSITE_PROFILE literal: safe -> merged",
                "title and identity text",
            ],
            "runtime_cells_identical": True,
        },
        "retained_safe_controls": [
            "success-UCB top3 with frequency-mass gate",
            "staged one-shot retry at 120 with 170 fallback",
            "Beta-Bernoulli phase failure guard",
            "optional-tool risk control",
            "episodic evidence",
            "reversible runtime postprocess",
        ],
        "merged_aggressive_layers": [
            "level-1 early fork",
            "prediction-checked queues",
            "deterministic epistemic tools",
            "advisory goal-predicate verifier",
        ],
        "disabled": [
            "learned effect model",
            "learned click model",
            "recovery hints",
        ],
        "fail_open": [
            "optional activation failure continues on memory-v3 path",
            "unexpected optional hook exception restores memory-v3 methods",
            "runtime status persistence failure is telemetry-only",
        ],
        "noninferiority_protocol": {
            "stage0_gate": "src/arc3_nonregressive_stage0_gate.py",
            "stage0_plan": (
                "research/experiments/plans/composite_merged_stage0.json"
            ),
            "full_gate_plan": (
                "research/experiments/plans/"
                "composite_merged_nonregression_8p.json"
            ),
            "merge_attribution_plan": (
                "research/experiments/plans/"
                "composite_merge_attribution_8p.json"
            ),
            "control_kernel": (
                "intoxicatinglips/arc3-nonregressive-v3-control"
            ),
            "noninferiority_evaluated": False,
            "noninferiority_passed": None,
            "status": "ready_waiting_for_authorization",
        },
        "files": {
            "notebook": {
                "path": str(notebook_path),
                "sha256": sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path),
                "sha256": sha256(metadata_path),
            },
            "safe_notebook_source_sha256": hashlib.sha256(
                json.dumps(
                    treatment_cells,
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest(),
            "merged_notebook_source_sha256": hashlib.sha256(
                json.dumps(
                    merged_cells,
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest(),
            "stage0_gate": {
                "path": str(STAGE0_GATE),
                "sha256": sha256(STAGE0_GATE),
            },
            "stage0_plan": {
                "path": str(STAGE0_PLAN),
                "sha256": sha256(STAGE0_PLAN),
            },
            "full_gate_plan": {
                "path": str(FULL_GATE_PLAN),
                "sha256": sha256(FULL_GATE_PLAN),
            },
            "merge_attribution_plan": {
                "path": str(ATTRIBUTION_PLAN),
                "sha256": sha256(ATTRIBUTION_PLAN),
            },
            "v3_control_readiness": {
                "path": str(V3_CONTROL_READINESS),
                "sha256": sha256(V3_CONTROL_READINESS),
            },
        },
        "upload": {
            "notebook_bytes": notebook_path.stat().st_size,
            "limit_bytes": 1_000_000,
            "below_limit": notebook_path.stat().st_size < 1_000_000,
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "claim_boundary": (
            "Local merged candidate only. It has no matched run or score. "
            "No Kaggle action is authorized by this manifest."
        ),
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build(args.output, force=args.force),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
