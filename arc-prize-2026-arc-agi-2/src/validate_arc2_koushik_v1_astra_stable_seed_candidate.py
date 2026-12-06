"""Static validation for the stable scoring-seed challenger."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from src.build_arc2_koushik_v1_astra_candidate import _source
from src.build_arc2_koushik_v1_astra_stable_seed_candidate import (
    CONTROL_NOTEBOOK,
    OUTPUT_DIR,
    NOTEBOOK_NAME,
    build_notebook,
)


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = OUTPUT_DIR
NOTEBOOK = CANDIDATE / NOTEBOOK_NAME
METADATA = CANDIDATE / "kernel-metadata.json"
OUTPUT = ROOT / "research" / "ARC2_KOUSHI_V1_STABLE_SEED_VALIDATION.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    control = json.loads(CONTROL_NOTEBOOK.read_text())
    notebook = json.loads(NOTEBOOK.read_text())
    metadata = json.loads(METADATA.read_text())
    solver = _source(notebook["cells"][4])
    finalizer = _source(notebook["cells"][10])
    all_text = "\n".join(_source(cell) for cell in notebook["cells"])
    changed = [
        index
        for index, (before, after) in enumerate(
            zip(control["cells"], notebook["cells"], strict=True)
        )
        if _source(before) != _source(after)
    ]
    compile_error = None
    try:
        compile(solver.split("\n", 1)[1], "<stable-seed-solver>", "exec")
        compile(finalizer, "<stable-seed-finalizer>", "exec")
        compiled = True
    except SyntaxError as exc:
        compiled = False
        compile_error = f"{type(exc).__name__}: {exc}"
    checks = {
        "control_hash_exact": _sha(CONTROL_NOTEBOOK)
        == "57561747776f4ab647b53a741a38fbaf7fbe18a9222012e05fdc925126272afd",
        "candidate_matches_builder": notebook == build_notebook(),
        "cell_count_preserved": len(notebook["cells"])
        == len(control["cells"]) == 12,
        "only_solver_changed": changed == [4],
        "stable_seed_defined_once": solver.count("def stable_seed(") == 1,
        "stable_seed_used_once": solver.count("stable_seed(bk)") == 1,
        "random_bk_hash_absent": "seed=hash(bk)" not in solver,
        "model_resolver_preserved": "def resolve_model_dir()" in solver
        and "model_name=resolve_model_dir()" in solver,
        "astra_finalizer_preserved": "from astra_bridge import run_expert"
        in finalizer
        and "attempt_1" in finalizer,
        "compiled": compiled,
        "private": metadata.get("is_private") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "competition_attached": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-2"],
        "no_submit_call": "kaggle competitions submit" not in all_text
        and "competition_submit(" not in all_text,
        "no_credentials": "KAGGLE_API_TOKEN=" not in all_text
        and "KAGGLE_KEY=" not in all_text,
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(CANDIDATE),
        "notebook_sha256": _sha(NOTEBOOK),
        "metadata_sha256": _sha(METADATA),
        "changed_cell_indices": changed,
        "checks": checks,
        "failed": sorted(name for name, ok in checks.items() if not ok),
        "ok": all(checks.values()),
        "compile_error": compile_error,
        "claim_boundary": (
            "Static determinism-only candidate validation. It does not establish "
            "an exact-score improvement or authorize remote execution."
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
