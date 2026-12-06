"""Static validation for the triple-pass frozen-primary candidate."""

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

from src.build_arc2_triple_pass_frozen_exact_candidate import (  # noqa: E402
    FROZEN_MODULE,
    KERNEL_ID,
    KERNEL_TITLE,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    OVERLAY_MODULE,
    RULE_SOURCE,
    SOURCE_SHA256,
    build_metadata,
    build_notebook,
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _embedded(notebook: dict[str, Any]) -> dict[str, str]:
    modules = {}
    for cell in notebook["cells"]:
        source = _source(cell)
        if not source.startswith("%%writefile "):
            continue
        header, _, body = source.partition("\n")
        modules[header.split(maxsplit=1)[1].strip()] = body
    return modules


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
    embedded = _embedded(notebook)
    sources = [_source(cell) for cell in notebook["cells"]]
    joined = "\n".join(sources)
    compile_errors = {}
    for name in (
        "arc2_halfcost_frozen_overlay.py",
        "exact_rule_library.py",
        "exact_rule_attempt2_overlay.py",
        "arc_solver.py",
    ):
        try:
            compile(embedded[name], f"<{name}>", "exec")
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
        "source_hash_pinned": (
            manifest["upstream"]["source_sha256"] == SOURCE_SHA256
        ),
        "embedded_frozen_source_exact": (
            embedded.get("arc2_halfcost_frozen_overlay.py")
            == FROZEN_MODULE.read_text(encoding="utf-8")
        ),
        "embedded_rule_source_exact": (
            embedded.get("exact_rule_library.py")
            == RULE_SOURCE.read_text(encoding="utf-8")
        ),
        "embedded_overlay_source_exact": (
            embedded.get("exact_rule_attempt2_overlay.py")
            == OVERLAY_MODULE.read_text(encoding="utf-8")
        ),
        "embedded_modules_compile": not compile_errors,
        "primary_attempt1_frozen": (
            "overlay_frozen_primary(" in sources[finalizer_index]
            and 'after["attempt_1"] == before["attempt_1"]'
            in sources[finalizer_index]
        ),
        "rule_overlay_fail_open": (
            "Exact-rule overlay fail-open"
            in sources[finalizer_index]
        ),
        "schema_guard": (
            "1 <= len(grid) <= 30" in sources[finalizer_index]
        ),
        "p4_removed": "n_p4" not in joined,
        "no_credentials": not any(
            marker in joined
            for marker in (
                "KAGGLE_API_TOKEN",
                "KAGGLE_KEY",
                "access_token",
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
