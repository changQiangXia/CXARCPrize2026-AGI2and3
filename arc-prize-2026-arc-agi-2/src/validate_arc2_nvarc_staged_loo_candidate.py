"""Validate the source-bound NVARC staged-LOO candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from src.build_arc2_nvarc_staged_loo_candidate import (
    NOTEBOOK_NAME,
    build_metadata,
    build_notebook,
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def validate(output_dir: Path) -> dict:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    manifest_path = output_dir / "candidate_manifest.json"
    for path in (notebook_path, metadata_path, manifest_path):
        if not path.is_file():
            raise FileNotFoundError(path)
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_notebook, build_checks = build_notebook()
    expected_metadata = build_metadata()
    sources = [_source(cell) for cell in notebook["cells"]]
    joined = "\n".join(sources)
    solver_sources = [
        source
        for source in sources
        if source.startswith("%%writefile arc_solver.py\n")
    ]
    solver = (
        solver_sources[0].partition("\n")[2]
        if len(solver_sources) == 1
        else ""
    )
    scheduler_sources = [
        source
        for source in sources
        if source.startswith("%%writefile arc_sched.py\n")
    ]
    scheduler = (
        scheduler_sources[0].partition("\n")[2]
        if len(scheduler_sources) == 1
        else ""
    )
    checks = {
        **build_checks,
        "notebook_matches_builder": (
            json.dumps(notebook, sort_keys=True)
            == json.dumps(expected_notebook, sort_keys=True)
        ),
        "metadata_matches_builder": metadata == expected_metadata,
        "kernel_id_exact": metadata.get("id")
        == "intoxicatinglips/arc2-nvarc-staged-loo",
        "competition_exact": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-2"],
        "private": metadata.get("is_private") is True,
        "offline": metadata.get("enable_internet") is False,
        "gpu_l4": metadata.get("machine_shape") == "NvidiaL4",
        "solver_compiles": False,
        "scheduler_compiles": False,
        "base_train_before_loo": (
            solver.index("stats = trainer.train()")
            < solver.index("loo_stats = loo_trainer.train()")
        ),
        "stable_seed_used": solver.count("stable_seed(bk)") == 1,
        "tail_default_enabled": (
            'ARC_TASK_LOO_NO_TAIL", "0"' in scheduler
        ),
        "starter_enables_staged_defaults": (
            'ARC_TASK_LOO_STAGED", "1"' in joined
        ),
        "solver_enables_staged_defaults": (
            'ARC_TASK_LOO_STAGED", "1"' in solver
        ),
        "staged_condition_unconditional": (
            "        if True:\n"
            "            loo_ds = build_task_loo_dataset("
            in solver
        ),
        "attempt1_guard": (
            "attempt_1" in joined
            and "run_rank_fusion_selection_algo" in joined
        ),
        "manifest_notebook_hash": (
            manifest["files"]["notebook"]["sha256"]
            == _sha(notebook_path)
        ),
        "manifest_metadata_hash": (
            manifest["files"]["metadata"]["sha256"]
            == _sha(metadata_path)
        ),
        "authorization_closed": all(
            value is False
            for value in manifest.get("authorization", {}).values()
        ),
    }
    for name, source, key in (
        ("arc_solver.py", solver, "solver_compiles"),
        ("arc_sched.py", scheduler, "scheduler_compiles"),
    ):
        try:
            compile(source, name, "exec")
        except SyntaxError:
            checks[key] = False
        else:
            checks[key] = bool(source)
    return {
        "ok": all(checks.values()),
        "checks": checks,
        "kernel_id": metadata.get("id"),
        "notebook_sha256": _sha(notebook_path),
        "metadata_sha256": _sha(metadata_path),
        "manifest_sha256": _sha(manifest_path),
        "notebook_bytes": notebook_path.stat().st_size,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = validate(args.output_dir)
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
