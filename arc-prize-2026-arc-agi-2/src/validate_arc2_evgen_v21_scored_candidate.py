"""Static validation for the scored exact-source ARC2 Evgen V21 finalist."""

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
    / "evgendvorkin-v21"
    / "v021__scriptVersionId-363301250"
    / "source.ipynb"
)
SOURCE_METADATA = SOURCE_NOTEBOOK.parent / "metadata.json"
CANDIDATE = ROOT / "kaggle_kernels" / "candidate_arc2_evgen_v21_scored"
NOTEBOOK = CANDIDATE / "candidate_arc2_evgen_v21_scored.ipynb"
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
OUTPUT = ROOT / "research" / "ARC2_EVGEN_V21_SCORED_VALIDATION.json"
ASTRA_VALIDATION = ROOT / "research" / "ARC2_ASTRA_VALIDATION.json"
ASTRA_LOCAL_AUDIT = ROOT / "research" / "ARC2_ASTRA_LOCAL_AUDIT.json"
ASTRA_SEED_AUDIT = ROOT / "research" / "ARC2_ASTRA_TWO_SEED_AUDIT.json"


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
    astra_validation = json.loads(ASTRA_VALIDATION.read_text(encoding="utf-8"))
    astra_local_audit = json.loads(ASTRA_LOCAL_AUDIT.read_text(encoding="utf-8"))
    astra_seed_audit = json.loads(ASTRA_SEED_AUDIT.read_text(encoding="utf-8"))
    all_text = "\n".join(_source(cell) for cell in notebook["cells"])
    source_text = "\n".join(_source(cell) for cell in source["cells"])
    embedded = _embedded_files(notebook)
    try:
        for name, body in embedded.items():
            compile(body, f"<{name}>", "exec")
        finalizer = re.search(
            r"finalizer_code = r'''(.*?)'''",
            all_text,
            flags=re.DOTALL,
        )
        if finalizer is None:
            raise SyntaxError("finalizer source not found")
        compile(finalizer.group(1), "<finalizer>", "exec")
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
        "all_cell_sources_exact": all_text == source_text,
        "source_cell_count_exact": len(notebook["cells"])
        == len(source["cells"]),
        "correct_competition": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-2"],
        "private": metadata.get("is_private") is True,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "l4_shape": metadata.get("machine_shape") == "NvidiaL4",
        "public_model_attached": bool(metadata.get("model_sources")),
        "public_dataset_attached": bool(metadata.get("dataset_sources")),
        "kaggle_source_attached": bool(metadata.get("kernel_sources")),
        "commit_four_task_contract": (
            "ARC_DEBUG_KEYS" in all_text
            and "0934a4d8,36a08778,981571dc,aa4ec2a5" in all_text
        ),
        "commit_budget_contract": "75 * 60" in all_text,
        "hidden_budget_contract": "12 * 3600 - 900" in all_text,
        "attempt1_preserved": (
            "after['attempt_1']==before['attempt_1']" in all_text
        ),
        "expert_fail_open": "safely reverted to unchanged Qwen" in all_text,
        "no_direct_submit": all(token not in all_text for token in forbidden),
        "authorization_closed": all(
            value is False
            for value in manifest.get("authorization", {}).values()
        ),
        "manifest_source_hash_exact": (
            manifest["source"]["notebook_sha256"]
            == _sha(SOURCE_NOTEBOOK)
        ),
        "scored_source_version": (
            manifest["source"]["version"] == 21
            and source_metadata["selected_version"]["version_number"] == 21
        ),
        "scored_source_public_lb": (
            manifest["source"]["public_score"] == 32.64
            and source_metadata["selected_version"]["public_lb_numeric"]
            == 32.64
        ),
        "manifest_code_hashes_exact": manifest["source"]["code_cells"]
        == [
            {
                "cell_index": index,
                "bytes": len(_source(cell).encode("utf-8")),
                "sha256": hashlib.sha256(
                    _source(cell).encode("utf-8")
                ).hexdigest(),
            }
            for index, cell in enumerate(source["cells"])
            if cell.get("cell_type") == "code"
        ],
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
        "embedded_modules_compile": compile_ok,
        "astra_modules_present": {
            "arc2_d4_tools.py",
            "astra_bridge.py",
            "candidate_solver.py",
        }.issubset(embedded),
        "astra_module_hashes_match_local_audit": {
            name: hashlib.sha256(body.encode("utf-8")).hexdigest()
            for name, body in embedded.items()
            if name in {"arc2_d4_tools.py", "astra_bridge.py", "candidate_solver.py"}
        }
        == astra_validation["module_sha256"],
        "astra_local_paired_positive": (
            astra_local_audit["delta_points"] > 0
            and not astra_local_audit["lost_outputs"]
        ),
        "astra_two_seed_no_losses": all(
            row["delta_points"] > 0 and not row["lost"]
            for row in astra_seed_audit
        ),
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(CANDIDATE),
        "checks": checks,
        "ok": all(checks.values()),
        "notebook_sha256": _sha(NOTEBOOK),
        "metadata_sha256": _sha(METADATA),
        "source_notebook_sha256": _sha(SOURCE_NOTEBOOK),
        "compile_error": compile_error,
        "claim_boundary": (
            "Static exact-source packaging checks only. Public observed scores "
            "and local replay are not hidden-run guarantees."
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
