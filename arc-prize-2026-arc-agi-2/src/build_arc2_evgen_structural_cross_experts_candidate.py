"""Build the Evgen structural candidate with pixel and semantic experts."""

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
from src.build_arc2_evgen_v21_sparse_experts_candidate import (
    build_metadata as build_base_metadata,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_evgen_structural_cross_experts"
)
KERNEL_ID = "intoxicatinglips/arc2-evgen-structural-cross-experts"
KERNEL_TITLE = "ARC2 Evgen Structural Cross Experts"
SELECTOR_PATH = (
    ROOT / "src" / "arc2_structural_diversity_selector.py"
)
PIXEL_GUARD_PATH = ROOT / "src" / "arc2_pixel_guard.py"
HORIZONTAL_PATH = (
    ROOT / "src" / "arc2_horizontal_motion_expert.py"
)
AUDIT_PATH = (
    ROOT / "research" / "ARC2_STRUCTURAL_CROSS_EXPERTS_20261102.json"
)


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _replace_once(
    text: str,
    old: str,
    new: str,
    label: str,
) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(
            f"{label}: expected one match, found {count}"
        )
    return text.replace(old, new, 1)


def _writefile_cell(path: Path) -> dict[str, Any]:
    body = path.read_text(encoding="utf-8")
    compile(body, path.name, "exec")
    return {
        "id": hashlib.sha256(
            path.name.encode("utf-8")
        ).hexdigest()[:8],
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _lines(f"%%writefile {path.name}\n" + body),
    }


PIXEL_BLOCK = r'''
pixel_guard_status='not_run'
pixel_guard_diag={}
pre_guard_attempt1={
    key: np.asarray(attempts[0]).copy()
    for key, attempts in selected.items()
    if attempts
}
try:
    from arc2_pixel_guard import apply_guard
    selected,pixel_guard_diag=apply_guard(pooled.decoded_results,selected)
    for key,attempt1 in pre_guard_attempt1.items():
        assert np.array_equal(selected[key][0],attempt1), (
            'pixel guard changed attempt 1: '+key
        )
    pixel_changes=[
        key for key,info in pixel_guard_diag.items()
        if info.get('changed')
    ]
    pixel_guard_status=f'ok:{len(pixel_changes)}'
    print(
        f'[pixel guard] status={pixel_guard_status} '
        f'keys={pixel_changes[:20]}'
    )
except Exception as pixel_exc:
    selected = {
        key: [
            pre_guard_attempt1.get(
                key,
                np.asarray(attempts[0]),
            ),
            np.asarray(attempts[1])
            if len(attempts) > 1
            else np.asarray(attempts[0]),
        ]
        for key, attempts in selected.items()
        if attempts
    }
    pixel_guard_status=(
        f'fail_open:{type(pixel_exc).__name__}:{pixel_exc}'
    )
    pixel_guard_diag={'fatal_error':str(pixel_exc)}
    print('[pixel guard] safely reverted:',pixel_guard_status)

'''


HORIZONTAL_BLOCK = r'''
horizontal_status='not_run'
horizontal_diag={}
horizontal_attempts={}
try:
    from arc2_horizontal_motion_expert import (
        Abstain as HorizontalAbstain,
        predict_candidates as horizontal_predict_candidates,
    )
    staged_submission=copy.deepcopy(submission)
    for taskid,task in data.queries.items():
        try:
            predictions=horizontal_predict_candidates(task)
        except HorizontalAbstain as exc:
            horizontal_diag[taskid]={
                'status':'abstain',
                'reason':str(exc),
            }
            continue
        except Exception as exc:
            horizontal_diag[taskid]={
                'status':'error',
                'reason':type(exc).__name__+': '+str(exc),
            }
            continue
        if len(predictions)!=len(staged_submission[taskid]):
            horizontal_diag[taskid]={
                'status':'abstain',
                'reason':'prediction count mismatch',
            }
            continue
        promoted=[]
        for index,prediction in enumerate(predictions):
            value=np.asarray(prediction,dtype=int).tolist()
            entry=staged_submission[taskid][index]
            if value in (entry['attempt_1'],entry['attempt_2']):
                continue
            entry['attempt_2']=copy.deepcopy(value)
            horizontal_attempts[f'{taskid}_{index}']=value
            promoted.append(index)
        horizontal_diag[taskid]={
            'status':'promoted' if promoted else 'already_present',
            'changed_outputs':promoted,
        }
    submission=staged_submission
    horizontal_status=f'ok:{len(horizontal_attempts)}'
    print(
        f'[horizontal semantic] status={horizontal_status} '
        f'keys={sorted(horizontal_attempts)[:20]}'
    )
except Exception as horizontal_exc:
    horizontal_status=(
        f'fail_open:{type(horizontal_exc).__name__}:'
        f'{horizontal_exc}'
    )
    horizontal_diag={'fatal_error':str(horizontal_exc)}
    horizontal_attempts={}
    print(
        '[horizontal semantic] safely reverted:',
        horizontal_status,
    )
'''


def _patch_finalizer(source: str) -> str:
    marker = (
        "print(f'[V16 selector] pass-A outputs={len(selected_a)} "
        "pooled={len(selected_p)}, changed={changed}, pass-A top1 "
        "restored={forced}; B count={numB}')\n\n"
        "submission=data.get_submission(selected)"
    )
    replacement = (
        "print(f'[V16 selector] pass-A outputs={len(selected_a)} "
        "pooled={len(selected_p)}, changed={changed}, pass-A top1 "
        "restored={forced}; B count={numB}')\n"
        + PIXEL_BLOCK
        + "\nsubmission=data.get_submission(selected)"
    )
    source = _replace_once(
        source,
        marker,
        replacement,
        "pixel guard insertion",
    )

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
    replacement = (
        marker
        + "with open('/kaggle/working/"
        "horizontal_motion_diagnostics.json','w') as f:\n"
        + "    json.dump(horizontal_diag,f,indent=2)\n"
        + "with open('/kaggle/working/"
        "pixel_guard_diagnostics.json','w') as f:\n"
        + "    json.dump(pixel_guard_diag,f,indent=2)\n"
        + "astra_promotions=[k for k,info in expert_diag.items() "
        "if isinstance(info,dict) and "
        "info.get('status')=='promoted_to_attempt_2']\n"
        + "print('[cross experts]',pixel_guard_status,"
        "horizontal_status,'astra:',len(astra_promotions))\n"
    )
    return _replace_once(
        source,
        marker,
        replacement,
        "cross expert diagnostics",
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
    finalizer = _source(notebook["cells"][finalizer_index])
    notebook["cells"][finalizer_index]["source"] = _lines(
        _patch_finalizer(finalizer)
    )
    notebook["cells"].insert(
        finalizer_index,
        _writefile_cell(PIXEL_GUARD_PATH),
    )
    notebook["cells"].insert(
        finalizer_index + 1,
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
    finalizer_source = next(
        _source(cell)
        for cell in notebook["cells"]
        if "finalizer_code = r'''" in _source(cell)
    )
    finalizer_code = finalizer_source.split(
        "finalizer_code = r'''",
        1,
    )[1].split("'''", 1)[0]
    compile(finalizer_code, "<embedded-finalizer>", "exec")
    new_checks = {
        **checks,
        "pixel_guard_once": (
            joined.count("%%writefile arc2_pixel_guard.py\n") == 1
        ),
        "horizontal_expert_once": (
            joined.count(
                "%%writefile arc2_horizontal_motion_expert.py\n"
            )
            == 1
        ),
        "pixel_before_finalizer": (
            notebook["cells"].index(
                next(
                    cell
                    for cell in notebook["cells"]
                    if _source(cell).startswith(
                        "%%writefile arc2_pixel_guard.py\n"
                    )
                )
            )
            < notebook["cells"].index(
                next(
                    cell
                    for cell in notebook["cells"]
                    if "finalizer_code = r'''" in _source(cell)
                )
            )
        ),
        "horizontal_before_finalizer": (
            notebook["cells"].index(
                next(
                    cell
                    for cell in notebook["cells"]
                    if _source(cell).startswith(
                        "%%writefile arc2_horizontal_motion_expert.py\n"
                    )
                )
            )
            < notebook["cells"].index(
                next(
                    cell
                    for cell in notebook["cells"]
                    if "finalizer_code = r'''" in _source(cell)
                )
            )
        ),
        "pixel_attempt1_guard": (
            "pixel guard changed attempt 1" in finalizer_code
        ),
        "semantic_attempt1_guard": (
            "assert after['attempt_1']==before['attempt_1']"
            in finalizer_code
        ),
        "semantic_after_pixel": (
            finalizer_code.index("from arc2_pixel_guard import apply_guard")
            < finalizer_code.index(
                "from arc2_horizontal_motion_expert import"
            )
            < finalizer_code.index("from astra_bridge import run_expert")
        ),
        "horizontal_precedence_present": (
            "for key,value in horizontal_attempts.items():"
            in finalizer_code
        ),
        "all_cross_stages_fail_open": all(
            token in finalizer_code
            for token in (
                "[pixel guard] safely reverted",
                "[horizontal semantic] safely reverted",
                "[V22 Astra] safely reverted",
            )
        ),
        "second_pass_unchanged": (
            "B_DIR='/kaggle/inference_outputs_b'"
            in finalizer_code
        ),
        "embedded_finalizer_compiles": True,
        "all_cells_have_ids": all(
            bool(cell.get("id")) for cell in notebook["cells"]
        ),
    }
    if not all(new_checks.values()):
        raise RuntimeError(
            "cross-expert candidate construction failed: "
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
        "# ARC2 Evgen Structural Cross Experts\n\n"
        "- Exact scored Evgen V21 dual-pass base\n"
        "- Structural and strict cross-pass attempt-2 selection\n"
        "- Conservative A/B guard: 10-vote pixel repair, generated pass-A\n"
        "  fallback, and strict secondary dual-metric runner-up hedge\n"
        "- Guard is attempt-2-only and fail-open\n"
        "- Demonstration-complete horizontal framed-object expert\n"
        "- Astra, exact-rule union, connector, and 2x2 code-pack experts\n"
        "- Attempt 1 is always pinned to pass-A KGMon top-1\n"
        "- No remote dev or scoring authorization\n",
        encoding="utf-8",
    )
    audit = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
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
                "structural selector, then conservative 10-vote pixel and "
                "generated dual-metric runner-up guard"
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
            "selector": {
                "path": str(SELECTOR_PATH),
                "sha256": _sha(SELECTOR_PATH),
                "bytes": SELECTOR_PATH.stat().st_size,
            },
            "pixel_guard": {
                "path": str(PIXEL_GUARD_PATH),
                "sha256": _sha(PIXEL_GUARD_PATH),
                "bytes": PIXEL_GUARD_PATH.stat().st_size,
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
