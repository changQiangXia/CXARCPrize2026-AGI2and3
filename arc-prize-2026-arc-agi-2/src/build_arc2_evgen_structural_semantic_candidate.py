"""Build the safe Evgen structural candidate with horizontal semantics."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc2_evgen_structural_sparse_candidate import (
    build_notebook as build_structural_notebook,
)
from src.build_arc2_evgen_structural_cross_experts_candidate import (
    HORIZONTAL_BLOCK,
    _replace_once,
    _writefile_cell,
)
from src.build_arc2_evgen_v21_sparse_experts_candidate import (
    build_metadata as build_base_metadata,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_evgen_structural_semantic"
)
KERNEL_ID = "intoxicatinglips/arc2-evgen-structural-semantic"
KERNEL_TITLE = "ARC2 Evgen Structural Semantic"
HORIZONTAL_PATH = (
    ROOT / "src" / "arc2_horizontal_motion_expert.py"
)
AUDIT_PATH = (
    ROOT / "research" / "ARC2_STRUCTURAL_SEMANTIC_20261102.json"
)
PANEL_REPLAY_PATH = (
    ROOT
    / "research"
    / "ARC2_EVGEN_STRUCTURAL_SEMANTIC_PANEL_REPLAYS_20261102.json"
)


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _patch_finalizer(source: str) -> str:
    marker = (
        "import copy\n"
        "baseline_sub=copy.deepcopy(submission)"
    )
    source = _replace_once(
        source,
        marker,
        "import copy\n"
        + HORIZONTAL_BLOCK
        + "\nbaseline_sub=copy.deepcopy(submission)",
        "horizontal insertion",
    )

    marker = (
        "    submission,expert_diag=run_expert("
        "data.queries,baseline_sub,promote=promote,"
        "time_budget_seconds=300)\n"
    )
    replacement = (
        marker
        + "    for key,value in horizontal_attempts.items():\n"
        + "        taskid,index_text=key.rsplit('_',1)\n"
        + "        index=int(index_text)\n"
        + "        entry=submission[taskid][index]\n"
        + "        if value not in "
        "(entry['attempt_1'],entry['attempt_2']):\n"
        + "            entry['attempt_2']=copy.deepcopy(value)\n"
    )
    source = _replace_once(
        source,
        marker,
        replacement,
        "horizontal precedence over Astra",
    )

    marker = (
        "with open('/kaggle/working/"
        "astra_expert_diagnostics.json','w') as f:\n"
        "    json.dump(expert_diag,f,indent=2)\n"
    )
    return _replace_once(
        source,
        marker,
        marker
        + "with open('/kaggle/working/"
        "horizontal_motion_diagnostics.json','w') as f:\n"
        + "    json.dump(horizontal_diag,f,indent=2)\n"
        + "print('[structural semantic]',horizontal_status,"
        "'astra promotions:',len([k for k,v in expert_diag.items() "
        "if isinstance(v,dict) and "
        "v.get('status')=='promoted_to_attempt_2']))\n",
        "horizontal diagnostics",
    )


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook, checks = build_structural_notebook()
    notebook = copy.deepcopy(notebook)
    finalizers = [
        index
        for index, cell in enumerate(notebook["cells"])
        if "finalizer_code = r'''" in _source(cell)
    ]
    if len(finalizers) != 1:
        raise RuntimeError(
            f"expected one finalizer cell, found {finalizers}"
        )
    finalizer_index = finalizers[0]
    notebook["cells"][finalizer_index]["source"] = _lines(
        _patch_finalizer(
            _source(notebook["cells"][finalizer_index])
        )
    )
    notebook["cells"].insert(
        finalizer_index,
        _writefile_cell(HORIZONTAL_PATH),
    )
    notebook["nbformat_minor"] = 5
    for index, cell in enumerate(notebook["cells"]):
        if not cell.get("id"):
            cell["id"] = hashlib.sha256(
                f"{index}:{_source(cell)}".encode("utf-8")
            ).hexdigest()[:8]
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    finalizer = next(
        _source(cell)
        for cell in notebook["cells"]
        if "finalizer_code = r'''" in _source(cell)
    ).split("finalizer_code = r'''", 1)[1].split("'''", 1)[0]
    compile(finalizer, "<embedded-finalizer>", "exec")
    new_checks = {
        **checks,
        "horizontal_expert_once": (
            joined.count(
                "%%writefile arc2_horizontal_motion_expert.py\n"
            )
            == 1
        ),
        "no_pixel_guard_module": (
            "%%writefile arc2_pixel_guard.py\n" not in joined
        ),
        "horizontal_before_astra": (
            finalizer.index(
                "from arc2_horizontal_motion_expert import"
            )
            < finalizer.index(
                "from astra_bridge import run_expert"
            )
        ),
        "semantic_attempt1_guard": (
            "assert after['attempt_1']==before['attempt_1']"
            in finalizer
        ),
        "horizontal_precedence_present": (
            "for key,value in horizontal_attempts.items():"
            in finalizer
        ),
        "all_stages_fail_open": all(
            token in finalizer
            for token in (
                "[horizontal semantic] safely reverted",
                "[V22 Astra] safely reverted",
            )
        ),
        "second_pass_unchanged": (
            "B_DIR='/kaggle/inference_outputs_b'"
            in finalizer
        ),
        "embedded_finalizer_compiles": True,
        "all_cells_have_ids": all(
            bool(cell.get("id")) for cell in notebook["cells"]
        ),
    }
    if not all(new_checks.values()):
        raise RuntimeError(
            "semantic candidate construction failed: "
            f"{new_checks}"
        )
    return notebook, new_checks


def build(
    output_dir: Path = OUTPUT_DIR,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    paths = {
        "notebook": output_dir / "source.ipynb",
        "metadata": output_dir / "kernel-metadata.json",
        "readme": output_dir / "README.md",
        "manifest": output_dir / "candidate_manifest.json",
    }
    if not force and any(path.exists() for path in paths.values()):
        raise RuntimeError(f"output already exists: {output_dir}")
    notebook, checks = build_notebook()
    metadata = build_base_metadata()
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": "source.ipynb",
            "is_private": True,
        }
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    paths["notebook"].write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    paths["metadata"].write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    paths["readme"].write_text(
        "# ARC2 Evgen Structural Semantic\n\n"
        "- Exact scored Evgen V21 dual-pass base\n"
        "- Structural and strict cross-pass attempt-2 selection\n"
        "- No synthetic pixel repair or secondary metric hedge\n"
        "- Demonstration-complete horizontal framed-object expert\n"
        "- Astra, exact-rule union, connector, and 2x2 code-pack experts\n"
        "- Attempt 1 is always pinned to pass-A KGMon top-1\n"
        "- No remote dev or scoring authorization\n",
        encoding="utf-8",
    )
    audit = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
    panel_replay = json.loads(
        PANEL_REPLAY_PATH.read_text(encoding="utf-8")
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "base_candidate": (
            "kaggle_kernels/candidate_arc2_evgen_structural_sparse"
        ),
        "treatment": {
            "base": "exact scored Evgen V21 dual-pass",
            "attempt_1": "pass-A KGMon top-1, frozen",
            "attempt_2": (
                "structural selector; no synthetic pixel guard"
            ),
            "semantic": (
                "task-ID-blind demonstration-complete horizontal "
                "framed-object expert"
            ),
            "astra": "attempt-2-only, fail-open",
            "exact_rule_prefilter": True,
            "exact_rule_overlay": True,
            "connector_attempt2_only": True,
            "code_pack_attempt2_only": True,
            "all_overlays_fail_open": True,
        },
        "evidence": {
            "public_120": audit["panels"]["public_120"],
            "independent_panel_scores": {
                name: values["scores"]
                for name, values in audit["panels"].items()
                if name != "public_120"
            },
            "audit_checks": audit["checks"],
            "audit": str(AUDIT_PATH),
            "matched_evgen_ab_smoke": (
                "research/ARC2_EVGEN_CROSS_EXPERTS_KEY3_REPLAY_20261102.json"
            ),
            "existing_panel_replays": {
                "path": str(PANEL_REPLAY_PATH),
                "checks": panel_replay["checks"],
            },
        },
        "construction_checks": checks,
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "files": {
            "notebook": {
                "path": str(paths["notebook"]),
                "sha256": _sha(paths["notebook"]),
                "bytes": paths["notebook"].stat().st_size,
            },
            "metadata": {
                "path": str(paths["metadata"]),
                "sha256": _sha(paths["metadata"]),
                "bytes": paths["metadata"].stat().st_size,
            },
            "readme": {
                "path": str(paths["readme"]),
                "sha256": _sha(paths["readme"]),
                "bytes": paths["readme"].stat().st_size,
            },
            "horizontal_expert": {
                "path": str(HORIZONTAL_PATH),
                "sha256": _sha(HORIZONTAL_PATH),
                "bytes": HORIZONTAL_PATH.stat().st_size,
            },
        },
    }
    paths["manifest"].write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    manifest["files"]["manifest"] = {
        "path": str(paths["manifest"]),
        "sha256": _sha(paths["manifest"]),
        "bytes": paths["manifest"].stat().st_size,
    }
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build(args.output_dir, force=args.force),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
