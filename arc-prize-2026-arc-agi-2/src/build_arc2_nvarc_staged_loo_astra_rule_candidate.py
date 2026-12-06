"""Compact source-bound staged candidate with Astra and exact-rule overlays."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import sys
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc2_nvarc_staged_loo_candidate import (
    OUTPUT_DIR as BASE_OUTPUT_DIR,
    build_notebook as build_base_notebook,
    build_metadata as build_base_metadata,
)
from src.build_arc2_koushik_task_loo_object_union_skip_candidate import (
    _lines,
    _sha,
    _source,
)


RULE_NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_aggressive_object_union_skip"
    / "candidate_arc2_koushik_aggressive_object_union_skip.ipynb"
)
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "candidate_arc2_nvarc_staged_loo_astra_rule"
)
NOTEBOOK_NAME = "candidate_arc2_nvarc_staged_loo_astra_rule.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-nvarc-staged-loo-astra-rule"
KERNEL_TITLE = "ARC2 NVARC Staged LOO Astra Rule"
OVERLAY_MODULES = (
    "exact_rule_library.py",
    "exact_rule_library_plus.py",
    "exact_rule_library_extended.py",
    "exact_rule_attempt2_overlay.py",
    "exact_rule_library_union_extended.py",
    "candidate_solver.py",
    "arc2_d4_tools.py",
    "new_experts.py",
    "astra_bridge.py",
)


def _module_source(notebook: dict[str, Any], name: str) -> str:
    matches = [
        _source(cell)
        for cell in notebook["cells"]
        if _source(cell).startswith(f"%%writefile {name}\n")
    ]
    if len(matches) != 1:
        raise RuntimeError(f"expected one {name} source, found {len(matches)}")
    return matches[0].split("\n", 1)[1]


def _packed_cell() -> dict[str, Any]:
    notebook = json.loads(RULE_NOTEBOOK.read_text(encoding="utf-8"))
    payloads = {}
    for name in OVERLAY_MODULES:
        source = _module_source(notebook, name)
        payloads[name] = base64.b64encode(
            zlib.compress(source.encode("utf-8"), 9)
        ).decode("ascii")
    source = (
        "import base64, zlib\n"
        f"embedded_overlays = {payloads!r}\n"
        "for embedded_name, embedded_payload in embedded_overlays.items():\n"
        "    with open(embedded_name, 'wb') as embedded_file:\n"
        "        embedded_file.write(zlib.decompress(\n"
        "            base64.b64decode(embedded_payload)))\n"
        "print('[overlays] materialized', sorted(embedded_overlays))\n"
    )
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _lines(source),
    }


def _overlay_source() -> str:
    return r'''

# Koushik-style Astra/V23 and exact-rule union, both attempt-2-only.
import copy
pre_overlay_submission = copy.deepcopy(submission)
overlay_status = "not_run"
try:
    from astra_bridge import run_expert
    submission, astra_diagnostics = run_expert(
        data.queries,
        submission,
        promote=True,
        time_budget_seconds=300,
    )
    assert set(submission) == set(pre_overlay_submission)
    for task_id in pre_overlay_submission:
        assert len(submission[task_id]) == len(pre_overlay_submission[task_id])
        for after, before in zip(
            submission[task_id], pre_overlay_submission[task_id]
        ):
            assert after["attempt_1"] == before["attempt_1"]
    astra_status = "ok:" + str(sum(
        info.get("status") == "promoted_to_attempt_2"
        for info in astra_diagnostics.values()
    ))
    with open("astra_expert_diagnostics.json", "w") as f:
        json.dump(astra_diagnostics, f, indent=2)
    pre_rule_submission = copy.deepcopy(submission)
    try:
        import exact_rule_library_union_extended as exact_rule_library
        from exact_rule_attempt2_overlay import overlay_unique_rules
        submission, rule_diagnostics = overlay_unique_rules(
            data.queries,
            pre_rule_submission,
            exact_rule_library,
            time_budget_seconds=180,
        )
        assert set(submission) == set(pre_rule_submission)
        for task_id in pre_rule_submission:
            assert len(submission[task_id]) == len(pre_rule_submission[task_id])
            for after, before in zip(
                submission[task_id], pre_rule_submission[task_id]
            ):
                assert after["attempt_1"] == before["attempt_1"]
                for name in ("attempt_1", "attempt_2"):
                    if not exact_rule_library.valid_grid(after[name]):
                        raise ValueError(
                            f"invalid grid after rule union: {task_id}/{name}"
                        )
        rule_status = "ok:" + str(sum(
            info.get("status") == "attempt2_replaced"
            for info in rule_diagnostics.values()
        ))
        with open("exact_rule_diagnostics.json", "w") as f:
            json.dump(rule_diagnostics, f, indent=2)
    except Exception as rule_exc:
        submission = pre_rule_submission
        rule_status = f"fail_open:{type(rule_exc).__name__}:{rule_exc}"
        print("*** exact-rule union failed open:", rule_status)
    with open("submission.json", "w") as f:
        json.dump(submission, f)
    overlay_status = astra_status + ";rule:" + rule_status
except Exception as overlay_exc:
    submission = pre_overlay_submission
    overlay_status = f"fail_open:{type(overlay_exc).__name__}:{overlay_exc}"
    print("*** Astra/rule overlay failed open:", overlay_status)
    with open("submission.json", "w") as f:
        json.dump(submission, f)

with open("overlay_status.json", "w") as f:
    json.dump({"status": overlay_status}, f)
'''


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook, base_checks = build_base_notebook()
    notebook = copy.deepcopy(notebook)
    finalizer_indices = [
        index
        for index, cell in enumerate(notebook["cells"])
        if "decoder.run_rank_fusion_selection_algo()" in _source(cell)
    ]
    if len(finalizer_indices) != 1:
        raise RuntimeError("Astra/rule finalizer anchor not found")
    finalizer_index = finalizer_indices[0]
    notebook["cells"].insert(finalizer_index, _packed_cell())
    finalizer = notebook["cells"][finalizer_index + 1]
    finalizer["source"] = _lines(
        _source(finalizer) + _overlay_source()
    )
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    checks = {
        **base_checks,
            "overlay_payload_present": (
                "embedded_overlays" in joined
                and all(name in joined for name in OVERLAY_MODULES)
            ),
        "astra_before_rule_union": (
            joined.index("from astra_bridge import run_expert")
            < joined.index("from exact_rule_attempt2_overlay import")
        ),
        "astra_attempt1_guard": (
            'after["attempt_1"] == before["attempt_1"]' in joined
        ),
        "rule_attempt1_guard": (
            'after["attempt_1"] == before["attempt_1"]' in joined
        ),
        "overlays_fail_open": (
            "Astra/rule overlay failed open" in joined
            and "exact-rule union failed open" in joined
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"Astra/rule build failed: {checks}")
    return notebook, checks


def build_metadata() -> dict[str, Any]:
    metadata = build_base_metadata()
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "is_private": True,
        }
    )
    return metadata


def build(
    output_dir: Path = OUTPUT_DIR,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    paths = {
        "notebook": output_dir / NOTEBOOK_NAME,
        "metadata": output_dir / "kernel-metadata.json",
        "readme": output_dir / "README.md",
        "manifest": output_dir / "candidate_manifest.json",
    }
    if not force and any(path.exists() for path in paths.values()):
        raise RuntimeError(f"output already exists: {output_dir}")
    notebook, checks = build_notebook()
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    paths["notebook"].write_text(
        json.dumps(notebook, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    paths["metadata"].write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    paths["readme"].write_text(
        "# ARC2 NVARC Staged LOO Astra Rule\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Source-bound NVARC staged LOO\n"
        "- Compressed Astra/D4 + structural V23 + exact-rule overlays\n"
        "- Both overlays are attempt-2-only and fail-open\n"
        "- No remote authorization\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "base_candidate": str(BASE_OUTPUT_DIR),
        "mechanism": {
            "source_bound_staged_loo": True,
            "stable_scoring_seed": True,
            "astra_d4": True,
            "structural_v23": True,
            "exact_rule_union": True,
            "overlay_order": "astra_v23_then_exact_rules",
            "attempt1_frozen": True,
            "overlays_fail_open": True,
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
        },
        "claim_boundary": (
            "Overlay gains are supported by independent CPU audits; the "
            "combined source-bound candidate is not remotely tested."
        ),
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
    print(json.dumps(build(args.output_dir, force=args.force), indent=2))


if __name__ == "__main__":
    main()
