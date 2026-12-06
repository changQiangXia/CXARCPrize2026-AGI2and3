"""Static validation for Koushik v1 plus the Astra expert."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc2_koushik_v1_astra_candidate import _model_resolver


ROOT = Path(__file__).resolve().parents[1]
CONTROL = ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_exact"
CONTROL_NOTEBOOK = CONTROL / "candidate_arc2_koushik_v1_exact.ipynb"
CANDIDATE = (
    ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_astra_expert"
)
NOTEBOOK = CANDIDATE / "candidate_arc2_koushik_v1_astra_expert.ipynb"
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
ASTRA_VALIDATION = ROOT / "research" / "ARC2_ASTRA_VALIDATION.json"
ASTRA_LOCAL_AUDIT = ROOT / "research" / "ARC2_ASTRA_LOCAL_AUDIT.json"
ASTRA_SEED_AUDIT = ROOT / "research" / "ARC2_ASTRA_TWO_SEED_AUDIT.json"
OUTPUT = ROOT / "research" / "ARC2_KOUSHI_V1_ASTRA_VALIDATION.json"
EXPERT_MODULES = (
    "arc2_d4_tools.py",
    "candidate_solver.py",
    "astra_bridge.py",
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _embedded(notebook: dict[str, Any]) -> dict[str, str]:
    output = {}
    for cell in notebook["cells"]:
        text = _source(cell)
        if not text.startswith("%%writefile "):
            continue
        header, _, body = text.partition("\n")
        output[header.split(maxsplit=1)[1].strip()] = body
    return output


def main() -> None:
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    astra_validation = json.loads(ASTRA_VALIDATION.read_text(encoding="utf-8"))
    astra_local = json.loads(ASTRA_LOCAL_AUDIT.read_text(encoding="utf-8"))
    astra_seeds = json.loads(ASTRA_SEED_AUDIT.read_text(encoding="utf-8"))
    embedded = _embedded(notebook)
    all_text = "\n".join(_source(cell) for cell in notebook["cells"])
    try:
        for name in EXPERT_MODULES:
            compile(embedded[name], f"<{name}>", "exec")
        compile(_source(notebook["cells"][10]), "<finalizer>", "exec")
        compile_ok = True
        compile_error = None
    except SyntaxError as exc:
        compile_ok = False
        compile_error = f"{type(exc).__name__}: {exc}"
    control_prefix_exact_except_model_resolver = all(
        _source(notebook["cells"][index]) == _source(control["cells"][index])
        for index in range(7)
        if index != 4
    )
    model_resolver_only_change = _source(notebook["cells"][4]) == _model_resolver(
        _source(control["cells"][4])
    )
    control_empty_suffix_exact = (
        _source(notebook["cells"][-1]) == _source(control["cells"][-1])
    )
    checks = {
        "control_prefix_exact_except_model_resolver": (
            control_prefix_exact_except_model_resolver
        ),
        "model_resolver_only_change": model_resolver_only_change,
        "hardcoded_model_path_absent": (
            'model_name="/kaggle/input/qwen3_4b_grids15_sft139/'
            not in all_text
        ),
        "control_empty_suffix_exact": control_empty_suffix_exact,
        "cell_count_exact": len(notebook["cells"]) == len(control["cells"]) + 3,
        "three_expert_modules": all(
            name in embedded for name in EXPERT_MODULES
        ),
        "expert_modules_compile": compile_ok,
        "module_hashes_match_local_audit": {
            name: hashlib.sha256(embedded[name].encode("utf-8")).hexdigest()
            for name in EXPERT_MODULES
        }
        == astra_validation["module_sha256"],
        "attempt1_frozen_guard": (
            'after["attempt_1"] == before["attempt_1"]' in all_text
        ),
        "expert_fail_open": (
            "Astra expert fail-open" in all_text
            and "submission = baseline_submission" in all_text
        ),
        "expert_only_attempt2": (
            "updated[task_id][ti]['attempt_2']=grid"
            in embedded["astra_bridge.py"]
        ),
        "dev_benchmark_fail_open": (
            "Local benchmark skipped" in all_text
            and "decoder.benchmark_selection_algos()" in all_text
        ),
        "local_audit_positive": (
            astra_local["delta_points"] > 0
            and not astra_local["lost_outputs"]
        ),
        "two_seed_no_losses": all(
            row["delta_points"] > 0 and not row["lost"]
            for row in astra_seeds
        ),
        "correct_competition": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-2"],
        "private": metadata.get("is_private") is True,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "pinned_docker_image": metadata.get("docker_image")
        == (
            "gcr.io/kaggle-private-byod/python@sha256:"
            "320043e14c68293f1c946585b9257123385205a58af4b94b17d31868cae4e868"
        ),
        "authorization_closed": all(
            value is False
            for value in manifest.get("authorization", {}).values()
        ),
        "manifest_control_hash_exact": (
            manifest["control"]["notebook_sha256"] == _sha(CONTROL_NOTEBOOK)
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
        "control_notebook_sha256": _sha(CONTROL_NOTEBOOK),
        "claim_boundary": (
            "Static package checks and local expert audit only. The public "
            "33.89 score belongs to the exact control, not to a measured "
            "public score of this treatment."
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
