"""Static validation for the exact ARC2 Koushik v1 finalist."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SOURCE_NOTEBOOK = (
    ROOT
    / "research"
    / "kernels"
    / "koushik-failed-in-aimo-v1"
    / "v001__scriptVersionId-312063593"
    / "source.ipynb"
)
SOURCE_METADATA = SOURCE_NOTEBOOK.parent / "metadata.json"
CANDIDATE = ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_exact"
NOTEBOOK = CANDIDATE / "candidate_arc2_koushik_v1_exact.ipynb"
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
OUTPUT = ROOT / "research" / "ARC2_KOUSHI_V1_EXACT_VALIDATION.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _embedded_files(notebook: dict[str, Any]) -> dict[str, str]:
    output = {}
    for cell in notebook["cells"]:
        text = _source(cell)
        if not text.startswith("%%writefile "):
            continue
        header, _, body = text.partition("\n")
        output[header.split(maxsplit=1)[1].strip()] = body
    return output


def main() -> None:
    source = json.loads(SOURCE_NOTEBOOK.read_text(encoding="utf-8"))
    source_metadata = json.loads(SOURCE_METADATA.read_text(encoding="utf-8"))
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    all_text = "\n".join(_source(cell) for cell in notebook["cells"])
    source_text = "\n".join(_source(cell) for cell in source["cells"])
    embedded = _embedded_files(notebook)
    try:
        for name, body in embedded.items():
            compile(body, f"<{name}>", "exec")
        for index, cell in enumerate(notebook["cells"]):
            text = _source(cell)
            if (
                cell.get("cell_type") != "code"
                or not text.strip()
                or text.lstrip().startswith(("%%writefile", "!"))
            ):
                continue
            compile(text, f"<cell-{index}>", "exec")
        compile_ok = True
        compile_error = None
    except SyntaxError as exc:
        compile_ok = False
        compile_error = f"{type(exc).__name__}: {exc}"
    forbidden = (
        "kaggle competitions submit",
        "competitions.submit",
        "KAGGLE_API_TOKEN",
        "KAGGLE_KEY",
        "BEGIN PRIVATE KEY",
    )
    checks = {
        "notebook_json": isinstance(notebook.get("cells"), list),
        "source_cell_count_exact": len(notebook["cells"])
        == len(source["cells"]),
        "all_cell_sources_exact": all_text == source_text,
        "nine_exact_cells": len(notebook["cells"]) == 9,
        "embedded_files_present": {
            "arc_decoder.py",
            "arc_loader.py",
            "arc_solver.py",
            "starter.py",
        }.issubset(embedded),
        "embedded_modules_compile": compile_ok,
        "plain_python_cells_compile": compile_ok,
        "embedded_files_match_manifest": manifest["source"][
            "embedded_files"
        ]
        == {
            name: {
                "bytes": len(body.encode("utf-8")),
                "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
            }
            for name, body in embedded.items()
        },
        "correct_competition": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-2"],
        "private": metadata.get("is_private") is True,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "l4_shape": metadata.get("machine_shape") == "NvidiaL4",
        "pinned_docker_image": metadata.get("docker_image")
        == (
            "gcr.io/kaggle-private-byod/python@sha256:"
            "320043e14c68293f1c946585b9257123385205a58af4b94b17d31868cae4e868"
        ),
        "model_attached": metadata.get("model_sources")
        == ["sorokin/qwen3_4b_grids15_sft139/Transformers/bfloat16/1"],
        "unsloth_source_attached": metadata.get("kernel_sources")
        == ["sorokin/pip-install-unsloth-flash-patch"],
        "four_task_commit_branch": (
            'key not in ["0934a4d8", "36a08778", "981571dc", "aa4ec2a5"]'
            in all_text
        ),
        "four_worker_parallel_scoring": "nprocs=4" in all_text,
        "twelve_hour_scoring_budget": "12 * 3600 - 600" in all_text,
        "no_direct_submit": all(token not in all_text for token in forbidden),
        "public_score_33_89": (
            manifest["source"]["public_score"] == 33.89
            and source_metadata["selected_version"]["public_lb_numeric"]
            == 33.89
        ),
        "scored_version_1": (
            manifest["source"]["version"] == 1
            and source_metadata["selected_version"]["version_number"] == 1
        ),
        "manifest_source_hash_exact": (
            manifest["source"]["notebook_sha256"]
            == _sha(SOURCE_NOTEBOOK)
        ),
        "authorization_closed": all(
            value is False
            for value in manifest.get("authorization", {}).values()
        ),
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(CANDIDATE),
        "checks": checks,
        "ok": all(checks.values()),
        "compile_error": compile_error,
        "notebook_sha256": _sha(NOTEBOOK),
        "metadata_sha256": _sha(METADATA),
        "source_notebook_sha256": _sha(SOURCE_NOTEBOOK),
        "claim_boundary": (
            "Static exact-source packaging and module compile checks only. "
            "The historical public score is not a hidden-score guarantee."
        ),
    }
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
