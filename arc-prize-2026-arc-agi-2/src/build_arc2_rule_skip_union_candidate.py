"""Build the rule-skip candidate with the audited verified-search union."""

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

from src.build_arc2_rule_skip_candidate import (  # noqa: E402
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
UNION_SOURCE = ROOT / "src" / "exact_rule_library_union.py"
AUDIT = ROOT / "research" / "ARC2_VERIFIED_SEARCH_UNION_20261102.json"
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_rule_skip_frozen_union"
)
NOTEBOOK_NAME = "candidate_arc2_rule_skip_frozen_union.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-rule-skip-verified-search-union"
KERNEL_TITLE = "ARC2 Rule Skip Verified Search Union"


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


def _public_module_source(
    notebook: dict[str, Any],
    filename: str,
) -> str:
    prefix = f"%%writefile /kaggle/working/{filename}"
    matches = [
        _source(cell)
        for cell in notebook["cells"]
        if _source(cell).startswith(prefix)
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one public {filename} cell, found {len(matches)}"
        )
    return matches[0].partition("\n")[2]


def _patch_search_precompute(source: str) -> str:
    old_import = "import exact_rule_library_plus\n"
    if source.count(old_import) != 1:
        raise RuntimeError("precompute exact-rule import anchor not found")
    source = source.replace(
        old_import,
        "import arc2_verified_search_bridge\n",
        1,
    )
    anchor = "rule_data = ArcDataset.from_file(rule_test_path)\n"
    if source.count(anchor) != 1:
        raise RuntimeError("precompute rule-data anchor not found")
    search = r'''import exact_rule_library_plus as exact_prefilter_rules

search_queries = {}
for prefilter_task_id, prefilter_task in rule_data.queries.items():
    prefilter_covered = True
    for prefilter_test in prefilter_task["test"]:
        try:
            prefilter_predictions = exact_prefilter_rules.exact_predictions(
                prefilter_task,
                prefilter_test["input"],
            )
            prefilter_groups = {
                json.dumps(grid, separators=(",", ":"))
                for grid in prefilter_predictions.values()
            }
        except Exception:
            prefilter_covered = False
            break
        if len(prefilter_groups) != 1:
            prefilter_covered = False
            break
    if not prefilter_covered:
        search_queries[prefilter_task_id] = prefilter_task

verified_search_cache = {}
verified_search_receipt = {}
verified_search_cache_path = "/kaggle/working/verified_search_predictions.json"
try:
    verified_search_cache, verified_search_receipt = (
        arc2_verified_search_bridge.build_cache(
            search_queries,
            workers=4,
            max_depth=2,
            time_limit=3.0,
            max_states=20000,
            beam=80,
        )
    )
    verified_search_receipt["search_tasks"] = len(search_queries)
    verified_search_receipt["exact_prefiltered_tasks"] = (
        len(rule_data.queries) - len(search_queries)
    )
except Exception as exc:
    verified_search_receipt = {
        "error": f"{type(exc).__name__}: {exc}",
        "outputs_with_agreed": 0,
        "search_tasks": len(search_queries),
    }
with open(verified_search_cache_path, "w") as f:
    json.dump(verified_search_cache, f)
os.environ["ARC_VERIFIED_SEARCH_CACHE"] = verified_search_cache_path
with open("/kaggle/working/verified_search_receipt.json", "w") as f:
    json.dump(verified_search_receipt, f)
print(
    "[verified-search] "
    f"{verified_search_receipt.get('outputs_with_agreed', 0)} "
    "allowlisted unanimous outputs"
)
import exact_rule_library_union as exact_rule_library_plus
'''
    return source.replace(anchor, anchor + search, 1)


def build_notebook() -> tuple[dict, dict[str, bool]]:
    public_sha256 = _sha(VERIFIED_NOTEBOOK)
    if public_sha256 != VERIFIED_NOTEBOOK_SHA256:
        raise RuntimeError(
            "public verified-search notebook changed: "
            f"{public_sha256} != {VERIFIED_NOTEBOOK_SHA256}"
        )
    public_notebook = json.loads(
        VERIFIED_NOTEBOOK.read_text(encoding="utf-8")
    )
    primitives_source = _public_module_source(
        public_notebook,
        "primitives2.py",
    )
    solver_source = _public_module_source(
        public_notebook,
        "solver.py",
    )

    notebook, parent_checks = build_parent_notebook()
    notebook = copy.deepcopy(notebook)
    cells = notebook["cells"]
    precompute_indices = [
        index
        for index, cell in enumerate(cells)
        if "# Compute tasks fully covered by a unique "
        "demonstration-exact rule." in _source(cell)
    ]
    if len(precompute_indices) != 1:
        raise RuntimeError("parent precompute cell not found")
    precompute_index = precompute_indices[0]
    cells[precompute_index]["source"] = _lines(
        _patch_search_precompute(
            _source(cells[precompute_index])
        )
    )
    cells[precompute_index:precompute_index] = [
        _writefile_cell("primitives2.py", primitives_source),
        _writefile_cell("verified_solver.py", solver_source),
        _writefile_cell(
            "arc2_verified_search_bridge.py",
            BRIDGE_SOURCE.read_text(encoding="utf-8"),
        ),
        _writefile_cell(
            "exact_rule_library_union.py",
            UNION_SOURCE.read_text(encoding="utf-8"),
        ),
    ]

    finalizer_indices = [
        index
        for index, cell in enumerate(cells)
        if "overlay_frozen_primary(" in _source(cell)
        and "overlay_unique_rules(" in _source(cell)
    ]
    if len(finalizer_indices) != 1:
        raise RuntimeError("parent finalizer not found")
    finalizer_index = finalizer_indices[0]
    finalizer = cells[finalizer_index]
    final_source = _source(finalizer).replace(
        "import exact_rule_library_plus as exact_rule_library\n",
        "import exact_rule_library_union as exact_rule_library\n",
        1,
    )
    if final_source == _source(finalizer):
        raise RuntimeError("parent exact-rule-plus finalizer import not found")
    finalizer["source"] = _lines(final_source)

    joined = "\n".join(_source(cell) for cell in cells)
    pass_a_index = next(
        index
        for index, cell in enumerate(cells)
        if "# Pass A" in _source(cell)
    )
    before_pass = "\n".join(
        _source(cell) for cell in cells[:pass_a_index]
    )
    checks = {
        **parent_checks,
        "public_notebook_hash_exact": (
            public_sha256 == VERIFIED_NOTEBOOK_SHA256
        ),
        "primitives_before_pass_a": (
            "%%writefile primitives2.py\n" in before_pass
        ),
        "solver_before_pass_a": (
            "%%writefile verified_solver.py\n" in before_pass
        ),
        "bridge_before_pass_a": (
            "%%writefile arc2_verified_search_bridge.py\n" in before_pass
        ),
        "union_before_pass_a": (
            "%%writefile exact_rule_library_union.py\n" in before_pass
        ),
        "search_precompute_before_pass_a": (
            "arc2_verified_search_bridge.build_cache(" in before_pass
            and "verified_search_predictions.json" in before_pass
        ),
        "rule_data_defined_before_search": (
            before_pass.index(
                "rule_data = ArcDataset.from_file(rule_test_path)"
            )
            < before_pass.index(
                "arc2_verified_search_bridge.build_cache("
            )
        ),
        "search_prefilter_present": (
            "exact_prefilter_rules.exact_predictions(" in before_pass
            and "search_queries[prefilter_task_id]" in before_pass
        ),
        "search_uses_prefiltered_queries": (
            "arc2_verified_search_bridge.build_cache(\n"
            "            search_queries," in before_pass
        ),
        "search_fail_open": (
            "except Exception as exc:" in before_pass
            and "verified_search_receipt =" in before_pass
        ),
        "search_cache_env_bound": (
            'os.environ["ARC_VERIFIED_SEARCH_CACHE"] = '
            "verified_search_cache_path" in before_pass
        ),
        "precompute_uses_union": (
            "import exact_rule_library_union as exact_rule_library_plus"
            in before_pass
        ),
        "finalizer_uses_union": (
            "import exact_rule_library_union as exact_rule_library"
            in final_source
        ),
        "verified_modules_not_duplicated": (
            joined.count("%%writefile primitives2.py\n") == 1
            and joined.count("%%writefile verified_solver.py\n") == 1
            and joined.count(
                "%%writefile arc2_verified_search_bridge.py\n"
            )
            == 1
            and joined.count(
                "%%writefile exact_rule_library_union.py\n"
            )
            == 1
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"rule-skip union build failed: {checks}")
    return notebook, checks


def build_metadata() -> dict:
    metadata = build_parent_metadata()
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
) -> dict:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    readme_path = output_dir / "README.md"
    manifest_path = output_dir / "candidate_manifest.json"
    paths = (notebook_path, metadata_path, readme_path, manifest_path)
    if not force and any(path.exists() for path in paths):
        raise RuntimeError(f"output already exists: {output_dir}")
    if not AUDIT.is_file():
        raise FileNotFoundError(
            f"required verified-search audit is missing: {AUDIT}"
        )
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    if not audit.get("ok"):
        raise RuntimeError("verified-search union audit has not passed")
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
        "# ARC2 Rule-Skip Verified-Search Union\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Parent: rule-skip frozen-primary exact-plus candidate\n"
        "- Adds the public MIT-0 CPU verified-search program generator\n"
        "- Program allowlist: 46 programs with zero wrong public "
        "training firings\n"
        "- Test-shaped union: 81 exact outputs across 75 tasks\n"
        "- Task-normalized rule floor: 31.25\n"
        "- Fully covered tasks skip A/B/C TTT\n"
        "- Model-processed tasks keep a frozen primary attempt 1\n"
        "- Dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    test_union = audit["test_union"]
    training_union = audit["training_union"]
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "parent_candidate": (
            "kaggle_kernels/candidate_arc2_rule_skip_frozen_plus"
        ),
        "verified_search": {
            "public_kernel": "ruicodex/rc-arc2-cpu-verified-search",
            "public_notebook_sha256": VERIFIED_NOTEBOOK_SHA256,
            "bridge_source": str(BRIDGE_SOURCE),
            "bridge_source_sha256": _sha(BRIDGE_SOURCE),
            "union_source": str(UNION_SOURCE),
            "union_source_sha256": _sha(UNION_SOURCE),
            "audit": str(AUDIT),
            "audit_sha256": _sha(AUDIT),
            "program_allowlist_count": audit["program_allowlist"]["count"],
            "program_allowlist_sha256": audit["program_allowlist"]["sha256"],
            "runtime_settings": {
                "workers": 4,
                "max_depth": 2,
                "time_limit_seconds": 3.0,
                "max_states": 20000,
                "beam": 80,
            },
            "audit_settings": audit["settings"],
            "test_shaped": {
                "unique_exact_outputs": test_union[
                    "unique_exact_outputs"
                ],
                "tasks_with_exact_output": test_union[
                    "tasks_with_exact_output"
                ],
                "task_normalized_floor": test_union[
                    "task_normalized_floor"
                ],
                "wrong": test_union["wrong"],
            },
            "training": {
                "unique_exact_outputs": training_union[
                    "unique_exact_outputs"
                ],
                "tasks_with_exact_output": training_union[
                    "tasks_with_exact_output"
                ],
                "task_normalized_floor": training_union[
                    "task_normalized_floor"
                ],
                "wrong": training_union["wrong"],
            },
        },
        "rule_skip": {
            "selection": (
                "skip only when every test output has one unique "
                "demonstration-exact rule or allowlisted verified-search grid"
            ),
            "test_shaped_fully_covered_tasks": test_union[
                "tasks_with_exact_output"
            ],
            "test_shaped_covered_outputs": test_union[
                "unique_exact_outputs"
            ],
            "expected_skipped_fraction": (
                test_union["tasks_with_exact_output"] / 240
            ),
            "fallback": "union attempt 2",
            "claim_boundary": (
                "Union coverage is measured on public test-shaped inputs "
                "with public training labels. Runtime inference recomputes "
                "the search and uses no task ID or stored answer lookup."
            ),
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
    print(
        json.dumps(
            build(args.output_dir, force=args.force),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
