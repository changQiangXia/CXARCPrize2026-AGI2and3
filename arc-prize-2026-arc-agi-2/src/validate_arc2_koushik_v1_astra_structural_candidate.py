"""Static validation for Koushik v1 + Astra + structural V23."""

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

from src.build_arc2_koushik_v1_astra_structural_candidate import (  # noqa: E402
    KERNEL_ID,
    KERNEL_TITLE,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    STRUCTURAL_SOURCE,
    build_metadata,
    build_notebook,
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _embedded(notebook: dict[str, Any]) -> dict[str, str]:
    output = {}
    for cell in notebook["cells"]:
        source = _source(cell)
        if not source.startswith("%%writefile "):
            continue
        header, _, body = source.partition("\n")
        output[header.split(maxsplit=1)[1].strip()] = body
    return output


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
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    sources = [_source(cell) for cell in notebook["cells"]]

    compile_errors = {}
    for name in (
        "new_experts.py",
        "astra_bridge.py",
        "candidate_solver.py",
        "arc2_d4_tools.py",
        "arc_solver.py",
    ):
        try:
            compile(embedded[name], f"<{name}>", "exec")
        except SyntaxError as exc:
            compile_errors[name] = f"{type(exc).__name__}: {exc}"
    finalizer_index = next(
        index
        for index, source in enumerate(sources)
        if "from astra_bridge import run_expert" in source
    )
    try:
        compile(
            sources[finalizer_index],
            "<structural-finalizer>",
            "exec",
        )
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
        "base_model_exact": metadata.get("model_sources")
        == [
            "sorokin/qwen3_4b_grids15_sft139/"
            "Transformers/bfloat16/1"
        ],
        "embedded_structural_source_exact": (
            embedded.get("new_experts.py")
            == STRUCTURAL_SOURCE.read_text(encoding="utf-8")
        ),
        "all_embedded_modules_compile": not compile_errors,
        "d4_called_before_structural": (
            "grid,info=_d4_expert_guess(train_pairs,test_input)" in joined
            and joined.index("grid,info=_d4_expert_guess")
            < joined.index("from new_experts import expert_guess")
        ),
        "attempt1_guard": (
            'after["attempt_1"] == before["attempt_1"]' in joined
        ),
        "attempt2_only": (
            "updated[task_id][ti]['attempt_2']=grid"
            in embedded["astra_bridge.py"]
        ),
        "expert_fail_open": (
            "Astra expert fail-open" in joined
            and "submission = baseline_submission" in joined
        ),
        "structural_exception_abstains": (
            "'new expert: '+str(exc)[:160]"
            in embedded["astra_bridge.py"]
        ),
        "new_expert_dev_cases_present": (
            all(task in sources[finalizer_index] for task in ("b9e38dc0", "db695cfb"))
        ),
        "no_task_id_dispatch": not any(
            task in embedded["new_experts.py"]
            for task in (
                "0934a4d8",
                "b9e38dc0",
                "db695cfb",
            )
        ),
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
        "manifest_structural_hash": (
            manifest["treatment"]["structural_source_sha256"]
            == _sha(STRUCTURAL_SOURCE)
        ),
    }
    report = {
        "ok": all(checks.values()),
        "checks": checks,
        "compile_errors": compile_errors,
        "kernel_id": metadata.get("id"),
        "notebook_sha256": _sha(notebook_path),
        "metadata_sha256": _sha(metadata_path),
        "manifest_sha256": _sha(manifest_path),
    }
    return report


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
