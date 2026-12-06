"""Static validation for the Koushik/Astra object-union candidate."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc2_koushik_aggressive_object_union_candidate import (  # noqa: E402
    EXTENDED_AUDIT,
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


def _has_task_id_string(source: str) -> bool:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return True
    return any(
        isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and bool(TASK_ID_PATTERN.search(node.value))
        for node in ast.walk(tree)
    )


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
    compile_errors = {}
    embedded = {}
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
        body = matches[0].partition("\n")[2]
        embedded[name] = body
        try:
            compile(body, f"<{name}>", "exec")
        except SyntaxError as exc:
            compile_errors[name] = f"{type(exc).__name__}: {exc}"
    finalizer_index = next(
        index
        for index, source in enumerate(sources)
        if "overlay_unique_rules(" in source
        and "expert_status" in source
    )
    try:
        compile(sources[finalizer_index], "<finalizer>", "exec")
    except SyntaxError as exc:
        compile_errors["finalizer"] = f"{type(exc).__name__}: {exc}"
    custom_sources = "\n".join(
        embedded.get(name, "")
        for name in (
            "arc2_verified_search_bridge.py",
            "exact_rule_library_extended.py",
            "exact_rule_library_union_extended.py",
        )
    )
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
        "search_before_finalizer": (
            joined.index("arc2_verified_search_bridge.build_cache(")
            < joined.index(
                "import exact_rule_library_union_extended as "
                "exact_rule_library"
            )
        ),
        "cache_env_bound": (
            'os.environ["ARC_VERIFIED_SEARCH_CACHE"] = cache_path'
            in joined
        ),
        "custom_search_no_task_id_literals": not _has_task_id_string(
            custom_sources
        ),
        "solution_reads_disabled_on_rerun": (
            "arc-agi_training_solutions" not in joined
            and all(
                (
                    "if rerun_mode:" in source[
                        :source.index("arc-agi_evaluation_solutions")
                    ]
                    or "if not rerun_mode:" in source[
                        :source.index("arc-agi_evaluation_solutions")
                    ]
                )
                for source in sources
                if "arc-agi_evaluation_solutions" in source
            )
        ),
        "audit_ok": audit.get("ok") is True,
        "audit_test_82": (
            audit["test"]["unique_exact_outputs"] == 82
        ),
        "audit_training_wrong_zero": (
            audit["training"]["wrong"] == 0
        ),
        "manifest_audit_hash": (
            manifest["extended_rules"]["audit_sha256"] == _sha(
                EXTENDED_AUDIT
            )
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
