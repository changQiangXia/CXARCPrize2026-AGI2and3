"""Static validation for Koushik object-union task skipping."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc2_koushik_aggressive_object_union_skip_candidate import (  # noqa: E402
    EXTENDED_AUDIT,
    KERNEL_ID,
    KERNEL_TITLE,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    build_metadata,
    build_notebook,
)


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
    audit = json.loads(EXTENDED_AUDIT.read_text(encoding="utf-8"))
    expected, construction = build_notebook()
    expected_metadata = build_metadata()
    sources = [_source(cell) for cell in notebook["cells"]]
    joined = "\n".join(sources)
    command_index = next(
        index for index, source in enumerate(sources)
        if "python starter.py" in source
    )
    before_command = "\n".join(sources[:command_index])
    compile_errors = {}
    module_names = (
        "arc_loader.py",
        "arc_decoder.py",
        "arc_solver.py",
        "starter.py",
        "arc2_d4_tools.py",
        "candidate_solver.py",
        "new_experts.py",
        "astra_bridge.py",
        "exact_rule_library.py",
        "exact_rule_attempt2_overlay.py",
        "exact_rule_library_plus.py",
        "primitives2.py",
        "verified_solver.py",
        "arc2_verified_search_bridge.py",
        "exact_rule_library_extended.py",
        "exact_rule_library_union_extended.py",
    )
    for name in module_names:
        prefix = f"%%writefile {name}\n"
        matches = [
            source for source in sources
            if source.startswith(prefix)
        ]
        if len(matches) != 1:
            compile_errors[name] = (
                f"expected one embedded module, found {len(matches)}"
            )
            continue
        try:
            compile(
                matches[0].partition("\n")[2],
                f"<{name}>",
                "exec",
            )
        except SyntaxError as exc:
            compile_errors[name] = f"{type(exc).__name__}: {exc}"
    finalizer_index = next(
        index for index, source in enumerate(sources)
        if "overlay_unique_rules(" in source
        and "expert_status" in source
    )
    try:
        compile(sources[finalizer_index], "<finalizer>", "exec")
    except SyntaxError as exc:
        compile_errors["finalizer"] = f"{type(exc).__name__}: {exc}"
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
        "precompute_before_starter": (
            "arc2_verified_search_bridge.build_cache(" in before_command
            and "[rule-skip]" in before_command
        ),
        "skip_env_before_starter": (
            'os.environ["ARC_SKIP_TASKS_FILE"] = rule_skip_path'
            in before_command
        ),
        "starter_filters_before_queue": (
            "skipped = set()" in joined
            and "if key in skipped:" in joined
            and joined.index("if key in skipped:")
            < joined.index("queue.put(key)")
        ),
        "rule_coverage_written": (
            'with open("/kaggle/working/rule_coverage.json", "w")'
            in joined
        ),
        "finalizer_uses_union": (
            "import exact_rule_library_union_extended as "
            "exact_rule_library" in sources[finalizer_index]
        ),
        "attempt1_guard": (
            'after["attempt_1"] == before["attempt_1"]' in joined
        ),
        "audit_ok": audit.get("ok") is True,
        "audit_test_82": (
            audit["test"]["unique_exact_outputs"] == 82
        ),
        "audit_training_wrong_zero": (
            audit["training"]["wrong"] == 0
        ),
        "manifest_audit_hash": (
            manifest["extended_rules"]["audit_sha256"]
            == _sha(EXTENDED_AUDIT)
        ),
        "manifest_skip_counts": (
            manifest["rule_skip"]["test_shaped_expected_tasks"] == 76
            and manifest["rule_skip"][
                "test_shaped_expected_outputs"
            ] == 82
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
        "audit_sha256": _sha(EXTENDED_AUDIT),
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
