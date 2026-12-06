"""Build Koushik/Astra/structural V23 with the rule + verified-search union."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc2_koushik_aggressive_plus_candidate import (  # noqa: E402
    build_metadata as build_parent_metadata,
    build_notebook as build_parent_notebook,
)


VERIFIED_NOTEBOOK = (
    ROOT
    / "research"
    / "public_refresh_20261101"
    / "verified_search"
    / "rc-arc2-cpu-verified-search.ipynb"
)
VERIFIED_NOTEBOOK_SHA256 = (
    "9fb0dab7875aa2744e5c51c4052614354e1dad1db8c158956b2038278c285239"
)
BRIDGE_SOURCE = ROOT / "src" / "arc2_verified_search_bridge.py"
EXTENDED_SOURCE = ROOT / "src" / "exact_rule_library_extended.py"
UNION_SOURCE = ROOT / "src" / "exact_rule_library_union_extended.py"
EXTENDED_AUDIT = ROOT / "research" / "ARC2_EXTENDED_RULES_AUDIT_20261102.json"
VERIFIED_AUDIT = ROOT / "research" / "ARC2_VERIFIED_SEARCH_UNION_20261102.json"
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_aggressive_object_union"
)
NOTEBOOK_NAME = "candidate_arc2_koushik_aggressive_object_union.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-koushik-astra-object-union"
KERNEL_TITLE = "ARC2 Koushik Astra Object Union"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _writefile_cell(filename: str, source: str) -> dict[str, Any]:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _lines(f"%%writefile {filename}\n" + source),
    }


def _public_module_source(notebook: dict, filename: str) -> str:
    prefix = f"%%writefile /kaggle/working/{filename}"
    matches = [
        _source(cell)
        for cell in notebook["cells"]
        if _source(cell).startswith(prefix)
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one public {filename}, found {len(matches)}"
        )
    return matches[0].partition("\n")[2]


SEARCH_PRECOMPUTE = r'''import os, json
from arc_loader import ArcDataset
import arc2_verified_search_bridge
import exact_rule_library_plus as exact_prefilter_rules

rerun_mode = os.getenv("KAGGLE_IS_COMPETITION_RERUN")
search_test_path = (
    "/kaggle/input/competitions/arc-prize-2026-arc-agi-2/"
    "arc-agi_test_challenges.json"
    if rerun_mode
    else "/kaggle/input/competitions/arc-prize-2026-arc-agi-2/"
    "arc-agi_evaluation_challenges.json"
)
if not os.path.exists(search_test_path):
    search_test_path = search_test_path.replace(
        "/kaggle/input/competitions/",
        "/kaggle/input/",
    )
search_data = ArcDataset.from_file(search_test_path)
search_queries = {}
for task_id, task in search_data.queries.items():
    covered = True
    for test_case in task["test"]:
        try:
            predictions = exact_prefilter_rules.exact_predictions(
                task,
                test_case["input"],
            )
            groups = {
                json.dumps(grid, separators=(",", ":"))
                for grid in predictions.values()
            }
        except Exception:
            covered = False
            break
        if len(groups) != 1:
            covered = False
            break
    if not covered:
        search_queries[task_id] = task

cache_path = "/kaggle/working/verified_search_predictions.json"
try:
    cache, receipt = arc2_verified_search_bridge.build_cache(
        search_queries,
        workers=4,
        max_depth=2,
        time_limit=3.0,
        max_states=20000,
        beam=80,
    )
    receipt["search_tasks"] = len(search_queries)
    receipt["exact_prefiltered_tasks"] = (
        len(search_data.queries) - len(search_queries)
    )
except Exception as exc:
    cache = {}
    receipt = {
        "error": f"{type(exc).__name__}: {exc}",
        "outputs_with_agreed": 0,
        "search_tasks": len(search_queries),
    }
with open(cache_path, "w") as f:
    json.dump(cache, f)
os.environ["ARC_VERIFIED_SEARCH_CACHE"] = cache_path
with open("/kaggle/working/verified_search_receipt.json", "w") as f:
    json.dump(receipt, f)
print(
    "[verified-search] "
    f"{receipt.get('outputs_with_agreed', 0)} outputs; "
    f"{receipt.get('search_tasks', 0)} searched tasks"
)
'''


def build_notebook() -> tuple[dict, dict[str, bool]]:
    public_sha256 = _sha(VERIFIED_NOTEBOOK)
    if public_sha256 != VERIFIED_NOTEBOOK_SHA256:
        raise RuntimeError(
            f"public verified notebook changed: {public_sha256}"
        )
    public_notebook = json.loads(
        VERIFIED_NOTEBOOK.read_text(encoding="utf-8")
    )
    primitives = _public_module_source(public_notebook, "primitives2.py")
    solver = _public_module_source(public_notebook, "solver.py")

    notebook, parent_checks = build_parent_notebook()
    notebook = copy.deepcopy(notebook)
    cells = notebook["cells"]
    finalizer_indices = [
        index
        for index, cell in enumerate(cells)
        if "overlay_unique_rules(" in _source(cell)
        and "expert_status" in _source(cell)
    ]
    if len(finalizer_indices) != 1:
        raise RuntimeError("parent finalizer not found")
    finalizer_index = finalizer_indices[0]
    finalizer = cells[finalizer_index]
    final_source = _source(finalizer).replace(
        "import exact_rule_library_plus as exact_rule_library\n",
        "import exact_rule_library_union_extended as exact_rule_library\n",
        1,
    )
    if final_source == _source(finalizer):
        raise RuntimeError("finalizer exact-rule-plus import not found")
    finalizer["source"] = _lines(final_source)
    cells[finalizer_index:finalizer_index] = [
        _writefile_cell("primitives2.py", primitives),
        _writefile_cell("verified_solver.py", solver),
        _writefile_cell(
            "arc2_verified_search_bridge.py",
            BRIDGE_SOURCE.read_text(encoding="utf-8"),
        ),
        _writefile_cell(
            "exact_rule_library_extended.py",
            EXTENDED_SOURCE.read_text(encoding="utf-8"),
        ),
        _writefile_cell(
            "exact_rule_library_union_extended.py",
            UNION_SOURCE.read_text(encoding="utf-8"),
        ),
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(SEARCH_PRECOMPUTE),
        },
    ]
    joined = "\n".join(_source(cell) for cell in cells)
    checks = {
        **parent_checks,
        "public_notebook_hash_exact": (
            public_sha256 == VERIFIED_NOTEBOOK_SHA256
        ),
        "verified_modules_present": all(
            joined.count(f"%%writefile {name}\n") == 1
            for name in (
                "primitives2.py",
                "verified_solver.py",
                "arc2_verified_search_bridge.py",
                "exact_rule_library_extended.py",
                "exact_rule_library_union_extended.py",
            )
        ),
        "search_before_finalizer": (
            joined.index("arc2_verified_search_bridge.build_cache(")
            < joined.index(
                "import exact_rule_library_union_extended as "
                "exact_rule_library"
            )
        ),
        "cache_path_bound": (
            'os.environ["ARC_VERIFIED_SEARCH_CACHE"] = cache_path'
            in joined
        ),
        "search_fail_open": (
            "except Exception as exc:" in joined
            and 'cache = {}' in joined
        ),
        "finalizer_uses_union": (
            "import exact_rule_library_union_extended as "
            "exact_rule_library" in final_source
        ),
        "attempt1_guard_retained": (
            'after["attempt_1"] == before["attempt_1"]' in joined
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"Koushik object-union build failed: {checks}")
    return notebook, checks


def build_metadata() -> dict:
    metadata = build_parent_metadata()
    metadata.update({
        "id": KERNEL_ID,
        "title": KERNEL_TITLE,
        "code_file": NOTEBOOK_NAME,
        "is_private": True,
    })
    return metadata


def build(
    output_dir: Path = OUTPUT_DIR,
    *,
    force: bool = False,
) -> dict:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    readme_path = output_dir / "README.md"
    manifest_path = output_dir / "candidate_manifest.json"
    paths = (notebook_path, metadata_path, readme_path, manifest_path)
    if not force and any(path.exists() for path in paths):
        raise RuntimeError(f"output already exists: {output_dir}")
    extended_audit = json.loads(EXTENDED_AUDIT.read_text())
    verified_audit = json.loads(VERIFIED_AUDIT.read_text())
    if not extended_audit.get("ok") or not verified_audit.get("ok"):
        raise RuntimeError("source audits must both pass")
    notebook, checks = build_notebook()
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    readme_path.write_text(
        "# ARC2 Koushik Astra Object Union\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Base: Koushik v1 + D4 Astra + structural V23\n"
        "- Adds exact-rule + object-remap + verified-search union\n"
        "- `attempt_1` remains frozen\n"
        "- Rules may replace only `attempt_2`\n"
        "- Multiple distinct rule outputs abstain\n"
        "- Dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    def audit_summary(result: dict) -> dict:
        return {
            key: result[key]
            for key in (
                "unique_exact_outputs",
                "tasks_with_exact_output",
                "task_normalized_floor",
                "wrong",
            )
        }
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "parent_candidate": (
            "kaggle_kernels/"
            "candidate_arc2_koushik_aggressive_plus"
        ),
        "verified_search": {
            "public_notebook_sha256": VERIFIED_NOTEBOOK_SHA256,
            "bridge_source_sha256": _sha(BRIDGE_SOURCE),
            "runtime_workers": 4,
            "time_limit_seconds": 3.0,
        },
        "extended_rules": {
            "source_sha256": _sha(EXTENDED_SOURCE),
            "union_source_sha256": _sha(UNION_SOURCE),
            "audit_sha256": _sha(EXTENDED_AUDIT),
            "test_shaped": audit_summary(extended_audit["test"]),
            "training": audit_summary(extended_audit["training"]),
        },
        "construction_checks": checks,
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
    }
    manifest["files"] = {
        "notebook": {
            "path": str(notebook_path),
            "sha256": _sha(notebook_path),
            "bytes": notebook_path.stat().st_size,
        },
        "metadata": {
            "path": str(metadata_path),
            "sha256": _sha(metadata_path),
            "bytes": metadata_path.stat().st_size,
        },
        "readme": {
            "path": str(readme_path),
            "sha256": _sha(readme_path),
            "bytes": readme_path.stat().st_size,
        },
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    manifest["files"]["manifest"] = {
        "path": str(manifest_path),
        "sha256": _sha(manifest_path),
        "bytes": manifest_path.stat().st_size,
    }
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(json.dumps(
        build(args.output_dir, force=args.force),
        indent=2,
        sort_keys=True,
    ))


if __name__ == "__main__":
    main()
