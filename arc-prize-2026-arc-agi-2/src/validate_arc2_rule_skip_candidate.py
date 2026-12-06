"""Static validation for the exact-rule task-skipping candidate."""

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

from src.build_arc2_rule_skip_candidate import (  # noqa: E402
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
    expected, construction = build_notebook()
    expected_metadata = build_metadata()
    sources = [_source(cell) for cell in notebook["cells"]]
    joined = "\n".join(sources)
    compile_errors = {}
    for index, source in enumerate(sources):
        if source.startswith(
            (
                "%%writefile starter.py\n",
                "%%writefile exact_rule_library.py\n",
                "%%writefile exact_rule_library_plus.py\n",
                "%%writefile exact_rule_attempt2_overlay.py\n",
                "%%writefile arc2_halfcost_frozen_overlay.py\n",
            )
        ):
            name = source.splitlines()[0].split(maxsplit=1)[1]
            try:
                compile(
                    source.partition("\n")[2],
                    f"<{name}>",
                    "exec",
                )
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
    checks = {
        **construction,
        "notebook_matches_builder": (
            len(expected["cells"]) == len(notebook["cells"])
            and all(
                _source(left) == _source(right)
                for left, right in zip(expected["cells"], notebook["cells"])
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
        "rule_base_before_pass_a": any(
            sources[index].startswith(
                "%%writefile exact_rule_library.py\n"
            )
            for index in range(pass_a_index)
        ),
        "rule_plus_before_pass_a": any(
            sources[index].startswith(
                "%%writefile exact_rule_library_plus.py\n"
            )
            for index in range(pass_a_index)
        ),
        "precompute_before_pass_a": any(
            "[rule-skip]" in sources[index]
            for index in range(pass_a_index)
        ),
        "starter_skip_filter_present": (
            'skip_path = os.getenv("ARC_SKIP_TASKS_FILE", "")'
            in joined
            and "keys = [k for k in keys if k not in skipped]"
            in joined
        ),
        "finalizer_plus_active": (
            "import exact_rule_library_plus as exact_rule_library"
            in sources[finalizer_index]
        ),
        "skip_count_exact": (
            manifest["rule_skip"]["test_shaped_fully_covered_tasks"]
            == 67
            and manifest["rule_skip"]["test_shaped_covered_outputs"]
            == 72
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
