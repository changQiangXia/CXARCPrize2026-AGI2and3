"""Static validation for the rule-skip verified-search union candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc2_rule_skip_union_candidate import (  # noqa: E402
    AUDIT,
    KERNEL_ID,
    KERNEL_TITLE,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    build_metadata,
    build_notebook,
)


TASK_ID_PATTERN = re.compile(r"\b[0-9a-f]{8}\b")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def validate(output_dir: Path = OUTPUT_DIR) -> dict:
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    manifest_path = output_dir / "candidate_manifest.json"
    for path in (notebook_path, metadata_path, manifest_path):
        if not path.is_file():
            raise FileNotFoundError(path)
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    expected, construction = build_notebook()
    expected_metadata = build_metadata()
    sources = [_source(cell) for cell in notebook["cells"]]
    joined = "\n".join(sources)

    compile_errors = {}
    embedded = {}
    module_names = (
        "starter.py",
        "exact_rule_library.py",
        "exact_rule_library_plus.py",
        "exact_rule_attempt2_overlay.py",
        "arc2_halfcost_frozen_overlay.py",
        "primitives2.py",
        "verified_solver.py",
        "arc2_verified_search_bridge.py",
        "exact_rule_library_union.py",
    )
    for name in module_names:
        prefix = f"%%writefile {name}\n"
        matches = [
            source
            for source in sources
            if source.startswith(prefix)
        ]
        if len(matches) != 1:
            compile_errors[name] = (
                f"expected one embedded module, found {len(matches)}"
            )
            continue
        body = matches[0].partition("\n")[2]
        embedded[name] = body
        try:
            compile(body, f"<{name}>", "exec")
        except SyntaxError as exc:
            compile_errors[name] = f"{type(exc).__name__}: {exc}"

    finalizer_index = next(
        index
        for index, source in enumerate(sources)
        if "overlay_frozen_primary(" in source
        and "overlay_unique_rules(" in source
    )
    try:
        compile(sources[finalizer_index], "<finalizer>", "exec")
    except SyntaxError as exc:
        compile_errors["finalizer"] = f"{type(exc).__name__}: {exc}"
    pass_a_index = next(
        index
        for index, source in enumerate(sources)
        if "# Pass A" in source
    )
    before_pass = "\n".join(sources[:pass_a_index])
    custom_search_sources = "\n".join(
        embedded.get(name, "")
        for name in (
            "arc2_verified_search_bridge.py",
            "exact_rule_library_union.py",
        )
    )
    test_union = audit.get("test_union", {})
    training_union = audit.get("training_union", {})
    checks = {
        **construction,
        "notebook_matches_builder": (
            len(expected["cells"]) == len(notebook["cells"])
            and all(
                _source(left) == _source(right)
                for left, right in zip(
                    expected["cells"],
                    notebook["cells"],
                )
            )
        ),
        "metadata_matches_builder": metadata == expected_metadata,
        "kernel_id_exact": metadata.get("id") == KERNEL_ID,
        "kernel_title_exact": metadata.get("title") == KERNEL_TITLE,
        "code_file_exact": metadata.get("code_file") == NOTEBOOK_NAME,
        "competition_exact": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-2"],
        "private": metadata.get("is_private") is True,
        "offline": metadata.get("enable_internet") is False,
        "gpu_l4": (
            metadata.get("enable_gpu") is True
            and metadata.get("machine_shape") == "NvidiaL4"
        ),
        "modules_compile": not compile_errors,
        "primitives_before_pass_a": (
            "%%writefile primitives2.py\n" in before_pass
        ),
        "solver_before_pass_a": (
            "%%writefile verified_solver.py\n" in before_pass
        ),
        "bridge_before_pass_a": (
            "%%writefile arc2_verified_search_bridge.py\n"
            in before_pass
        ),
        "union_before_pass_a": (
            "%%writefile exact_rule_library_union.py\n"
            in before_pass
        ),
        "search_precompute_before_pass_a": (
            "arc2_verified_search_bridge.build_cache(" in before_pass
            and "verified_search_predictions.json" in before_pass
        ),
        "search_fail_open": (
            "except Exception as exc:" in before_pass
            and "verified_search_receipt =" in before_pass
        ),
        "precompute_uses_union": (
            "import exact_rule_library_union as exact_rule_library_plus"
            in before_pass
        ),
        "finalizer_uses_union": (
            "import exact_rule_library_union as exact_rule_library"
            in sources[finalizer_index]
        ),
        "content_key_not_task_id": (
            "def content_key(" in embedded.get(
                "arc2_verified_search_bridge.py",
                "",
            )
            and "task_id" not in embedded.get(
                "arc2_verified_search_bridge.py",
                "",
            )
        ),
        "custom_search_no_task_id_literals": not bool(
            TASK_ID_PATTERN.search(custom_search_sources)
        ),
        "solution_reads_disabled_on_rerun": (
            "arc-agi_training_solutions" not in joined
            and all(
                "if not RERUN:" in source[
                    :source.index("arc-agi_evaluation_solutions")
                ]
                for source in sources
                if "arc-agi_evaluation_solutions" in source
            )
        ),
        "audit_ok": audit.get("ok") is True,
        "audit_allowlist_46": (
            audit.get("program_allowlist", {}).get("count") == 46
        ),
        "audit_test_exact_81": (
            test_union.get("unique_exact_outputs") == 81
        ),
        "audit_test_tasks_75": (
            test_union.get("tasks_with_exact_output") == 75
        ),
        "audit_test_wrong_zero": test_union.get("wrong") == 0,
        "audit_test_floor_31_25": (
            abs(
                float(test_union.get("task_normalized_floor", 0.0))
                - 31.25
            )
            < 1e-9
        ),
        "audit_training_wrong_zero": (
            training_union.get("wrong") == 0
        ),
        "manifest_test_union_exact": (
            manifest.get("verified_search", {})
            .get("test_shaped", {})
            .get("unique_exact_outputs")
            == 81
        ),
        "manifest_runtime_workers_4": (
            manifest.get("verified_search", {})
            .get("runtime_settings", {})
            .get("workers")
            == 4
        ),
        "manifest_skip_counts_exact": (
            manifest.get("rule_skip", {}).get(
                "test_shaped_fully_covered_tasks"
            )
            == 75
            and manifest.get("rule_skip", {}).get(
                "test_shaped_covered_outputs"
            )
            == 81
        ),
        "authorization_closed": all(
            value is False
            for value in manifest.get("authorization", {}).values()
        ),
        "manifest_notebook_hash": (
            manifest["files"]["notebook"]["sha256"]
            == _sha(notebook_path)
        ),
        "manifest_metadata_hash": (
            manifest["files"]["metadata"]["sha256"]
            == _sha(metadata_path)
        ),
        "manifest_audit_hash": (
            manifest["verified_search"]["audit_sha256"] == _sha(AUDIT)
        ),
        "notebook_under_one_megabyte": (
            notebook_path.stat().st_size < 1_000_000
        ),
    }
    return {
        "ok": all(checks.values()),
        "checks": checks,
        "compile_errors": compile_errors,
        "kernel_id": metadata.get("id"),
        "notebook_bytes": notebook_path.stat().st_size,
        "notebook_sha256": _sha(notebook_path),
        "metadata_sha256": _sha(metadata_path),
        "manifest_sha256": _sha(manifest_path),
        "audit_sha256": _sha(AUDIT),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    report = validate(args.output_dir.resolve())
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
