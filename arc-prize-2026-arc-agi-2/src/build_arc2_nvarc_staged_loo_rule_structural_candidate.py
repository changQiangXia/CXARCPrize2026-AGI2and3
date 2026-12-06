"""Add verified structural V23 experts to the source-bound candidate."""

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

from src.build_arc2_nvarc_staged_loo_rule_union_candidate import (
    OUTPUT_DIR as BASE_OUTPUT_DIR,
    build_notebook as build_base_notebook,
    build_metadata as build_base_metadata,
)
from src.build_arc2_koushik_task_loo_object_union_skip_candidate import (
    _lines,
    _sha,
    _source,
)


STRUCTURAL_SOURCE = ROOT / "src" / "arc2_structural_v23_experts.py"
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "candidate_arc2_nvarc_staged_loo_rule_structural"
)
NOTEBOOK_NAME = "candidate_arc2_nvarc_staged_loo_rule_structural.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-nvarc-staged-loo-rule-structural"
KERNEL_TITLE = "ARC2 NVARC Staged LOO Rule Structural"


def _packed_cell() -> dict[str, Any]:
    payload = base64.b64encode(
        zlib.compress(STRUCTURAL_SOURCE.read_bytes(), 9)
    ).decode("ascii")
    source = (
        "import base64, zlib\n"
        f"embedded_structural = {payload!r}\n"
        "with open('new_experts.py', 'wb') as embedded_file:\n"
        "    embedded_file.write(zlib.decompress(\n"
        "        base64.b64decode(embedded_structural)))\n"
        "print('[structural-v23] materialized new_experts.py')\n"
    )
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _lines(source),
    }


def _structural_overlay_source() -> str:
    return r'''

# Verified structural V23 experts, attempt-2-only and fail-open.
import copy
pre_structural_submission = copy.deepcopy(submission)
structural_status = "not_run"
try:
    import time
    from new_experts import expert_guess

    structural_diagnostics = {}
    structural_started = time.monotonic()
    for task_id, task in data.queries.items():
        for index, test_case in enumerate(task["test"]):
            if time.monotonic() - structural_started >= 30:
                break
            grid, meta = expert_guess(task["train"], test_case["input"])
            if grid is None:
                continue
            row = submission[task_id][index]
            if grid == row["attempt_1"]:
                meta["status"] = "already_attempt_1"
            else:
                row["attempt_2"] = copy.deepcopy(grid)
                meta["status"] = "promoted_to_attempt_2"
            structural_diagnostics[f"{task_id}:{index}"] = meta
    assert set(submission) == set(pre_structural_submission)
    for task_id in pre_structural_submission:
        assert len(submission[task_id]) == len(pre_structural_submission[task_id])
        for after, before in zip(
            submission[task_id], pre_structural_submission[task_id]
        ):
            assert after["attempt_1"] == before["attempt_1"]
    promoted = sum(
        info.get("status") == "promoted_to_attempt_2"
        for info in structural_diagnostics.values()
    )
    structural_status = f"ok:{promoted}"
    with open("structural_v23_diagnostics.json", "w") as f:
        json.dump(structural_diagnostics, f, indent=2)
    with open("submission.json", "w") as f:
        json.dump(submission, f)
except Exception as structural_exc:
    submission = pre_structural_submission
    structural_status = (
        f"fail_open:{type(structural_exc).__name__}:{structural_exc}"
    )
    print("*** structural V23 failed open:", structural_status)

with open("structural_v23_status.json", "w") as f:
    json.dump({"status": structural_status}, f)
'''


def _insert_before_rule_overlay(source: str) -> str:
    marker = "\n# Exact-rule attempt-2 overlay. attempt_1 remains byte-frozen.\n"
    if source.count(marker) != 1:
        raise RuntimeError("rule overlay marker not found")
    return source.replace(
        marker,
        _structural_overlay_source() + marker,
        1,
    )


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook, base_checks = build_base_notebook()
    notebook = copy.deepcopy(notebook)
    finalizer_indices = [
        index
        for index, cell in enumerate(notebook["cells"])
        if "decoder.run_rank_fusion_selection_algo()" in _source(cell)
    ]
    if len(finalizer_indices) != 1:
        raise RuntimeError("rule finalizer anchor not found")
    finalizer_index = finalizer_indices[0]
    notebook["cells"].insert(finalizer_index, _packed_cell())
    finalizer_cell = notebook["cells"][finalizer_index + 1]
    finalizer_cell["source"] = _lines(
        _insert_before_rule_overlay(_source(finalizer_cell))
    )
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    checks = {
        **base_checks,
        "structural_payload_present": (
            "embedded_structural" in joined
            and "new_experts.py" in joined
        ),
        "structural_before_rule_union": (
            joined.index("from new_experts import expert_guess")
            < joined.index("from exact_rule_attempt2_overlay import")
        ),
        "structural_attempt1_guard": (
            'after["attempt_1"] == before["attempt_1"]' in joined
        ),
        "structural_fails_open": "structural V23 failed open" in joined,
    }
    if not all(checks.values()):
        raise RuntimeError(f"structural candidate build failed: {checks}")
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
        "# ARC2 NVARC Staged LOO Rule Structural\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Source-bound NVARC staged LOO\n"
        "- Verified structural V23 on attempt_2\n"
        "- Exact-rule union runs after structural experts\n"
        "- attempt_1 frozen; both overlays fail open\n"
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
            "exact_rule_union": True,
            "structural_v23": True,
            "structural_before_rule_union": True,
            "attempt1_frozen": True,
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
            "Structural V23 has a +1.6667 public task-normalized audit on the "
            "NVARC control; this combination has not been remotely tested."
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
