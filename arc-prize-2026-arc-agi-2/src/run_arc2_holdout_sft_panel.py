"""Train-ready matched control/treatment runner for held-out test-shaped tasks."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import src.run_arc2_global_meta_sft_panel as panel  # noqa: E402


DEFAULT_PANEL = ROOT / "research" / "arc2_nabidnur_sft_confirmation24"
DEFAULT_RUN = ROOT / "research" / "arc2_nabidnur_sft_confirmation24_run"
DEFAULT_ADAPTER = (
    ROOT / "models" / "arc2_nabidnur_holdout760_sft6080_d4_steps3040_rank256"
)
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC2_NABIDNUR_HOLDOUT_SFT_PANEL_20261101.json"
)


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _configure(work: Path, tasks: list[str]) -> None:
    panel.WORK = work
    panel.TASKS = tuple(tasks)


def prepare(panel_root: Path, run_root: Path) -> dict[str, Any]:
    manifest = _load(panel_root / "panel_manifest.json")
    tasks = manifest["tasks"]
    work = run_root / "work"
    if run_root.exists() and any(run_root.iterdir()):
        raise SystemExit(f"non-empty run root: {run_root}")
    _configure(work, tasks)
    prepared = panel.prepare()
    return {
        **prepared,
        "panel_manifest": str(panel_root / "panel_manifest.json"),
        "challenge_sha256": manifest["challenge_sha256"],
    }


def _run_arm(
    *,
    arm: str,
    panel_root: Path,
    run_root: Path,
    minutes: int,
    adapter: Path | None,
) -> dict[str, Any]:
    manifest = _load(panel_root / "panel_manifest.json")
    tasks = manifest["tasks"]
    work = run_root / "work"
    _configure(work, tasks)
    output_dir = run_root / f"{arm}_outputs"
    output_dir.mkdir(parents=True, exist_ok=False)
    flags = run_root / f"{arm}_flags"
    flags.mkdir(parents=True, exist_ok=False)
    telemetry = run_root / f"{arm}_telemetry.jsonl"
    env = dict(os.environ)
    env.update(
        {
            "ARC_N_WORKERS": "1",
            "ARC_COMMIT_TASKS": ",".join(tasks),
            "ARC_TEST_PATH": str(panel_root / "challenges.json"),
            "ARC_MODEL_PATH": str(ROOT / "models" / "qwen3_4b_grids15_sft139"),
            "ARC_GLOBAL_ADAPTER": str(adapter) if adapter is not None else "",
            "ARC_OUT_DIR": str(output_dir),
            "ARC_TELEMETRY": str(telemetry),
            "ARC_FLAG_DIR": str(flags),
            "ARC_BENCH": "0",
            "OMP_NUM_THREADS": "12",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_DATASETS_OFFLINE": "1",
            "UNSLOTH_DISABLE_STATISTICS": "1",
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
        }
    )
    env.pop("KAGGLE_IS_COMPETITION_RERUN", None)
    started = time.time()
    result = subprocess.run(
        [
            sys.executable,
            str(work / "starter.py"),
            "--end-time",
            str(started + minutes * 60),
        ],
        cwd=work,
        env=env,
        check=False,
    )
    files = sum(path.is_file() for path in output_dir.rglob("*"))
    return {
        "arm": arm,
        "returncode": result.returncode,
        "elapsed_seconds": time.time() - started,
        "candidate_files": files,
        "adapter": str(adapter) if adapter is not None else None,
        "telemetry": str(telemetry),
    }


def _decode(
    panel_root: Path,
    run_root: Path,
    arm: str,
    tasks: list[str],
):
    sys.path.insert(0, str(ROOT / "src"))
    sys.path.insert(0, str(ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"))
    from arc_loader import ArcDataset

    data = ArcDataset.from_file(
        panel_root / "challenges.json"
    ).load_replies(panel_root / "solutions.json")
    data = data.change_keys(tasks, keep_flags=True)
    module = panel._decoder_module()
    decoder = module.ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(str(run_root / f"{arm}_outputs"))
    panel_keys = set(data.split_multi_replies().keys)
    decoder.decoded_results = {
        key: samples
        for key, samples in decoder.decoded_results.items()
        if key in panel_keys
    }
    selected = decoder.run_selection_algo()
    return data, decoder, selected, data.get_submission(selected)


def _score(
    submission: dict,
    truth: dict[str, np.ndarray],
    solutions: dict[str, list],
) -> tuple[float, set[str]]:
    from arc_loader import ArcDataset

    return panel._score(
        submission,
        truth,
        {
            f"{task}_{index}": 1.0 / len(outputs)
            for task, outputs in solutions.items()
            for index in range(len(outputs))
        },
        len(solutions),
    )


def _top1_view_support(decoder, key: str) -> tuple[int, int] | None:
    ranked = panel._decoder_module().score_kgmon(
        decoder.decoded_results.get(key, {})
    )
    if not ranked:
        return None
    support_views = {
        sample_id.rsplit(".out", 1)[0]
        for sample_id, sample in decoder.decoded_results[key].items()
        if np.array_equal(np.asarray(sample["solution"]), ranked[0])
    }
    all_views = {
        sample_id.rsplit(".out", 1)[0]
        for sample_id in decoder.decoded_results[key]
    }
    return len(support_views), len(all_views)


def _diversity_merge(
    control: dict,
    control_decoder,
    treatment_decoder,
) -> tuple[dict, dict[str, dict]]:
    module = panel._decoder_module()
    selected = json.loads(json.dumps(control))
    control_pool_hashes = {
        key: {
            module.hashable(np.asarray(sample["solution"]))
            for sample in samples.values()
        }
        for key, samples in control_decoder.decoded_results.items()
    }
    changes = {}
    for task, outputs in selected.items():
        for index, output in enumerate(outputs):
            key = f"{task}_{index}"
            support = _top1_view_support(control_decoder, key)
            if support is None:
                continue
            views_supported, view_count = support
            if view_count == 0 or views_supported / view_count < 0.75:
                continue
            attempt1 = np.asarray(control[task][index]["attempt_1"])
            attempt2 = np.asarray(control[task][index]["attempt_2"])
            ranked = module.score_kgmon(
                treatment_decoder.decoded_results.get(key, {})
            )
            replacement = next(
                (
                    np.asarray(grid)
                    for grid in ranked
                    if module.hashable(np.asarray(grid))
                    not in control_pool_hashes.get(key, set())
                    and np.asarray(grid).shape in {attempt1.shape, attempt2.shape}
                    and not np.array_equal(np.asarray(grid), attempt1)
                    and not np.array_equal(np.asarray(grid), attempt2)
                ),
                None,
            )
            if replacement is None:
                continue
            output["attempt_2"] = replacement.tolist()
            changes[key] = {
                "control_top1_support": views_supported,
                "control_views": view_count,
            }
    return selected, changes


def audit(panel_root: Path, run_root: Path, adapter: Path) -> dict[str, Any]:
    manifest = _load(panel_root / "panel_manifest.json")
    tasks = manifest["tasks"]
    solutions = _load(panel_root / "solutions.json")
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    _configure(run_root / "work", tasks)
    data, control_decoder, control_selection, control = _decode(
        panel_root,
        run_root,
        "control",
        tasks,
    )
    _, treatment_decoder, treatment_selection, treatment = _decode(
        panel_root,
        run_root,
        "treatment",
        tasks,
    )

    safe_merge = json.loads(json.dumps(control))
    for task in tasks:
        for index, output in enumerate(safe_merge[task]):
            key = f"{task}_{index}"
            control1 = np.asarray(control[task][index]["attempt_1"])
            control2 = np.asarray(control[task][index]["attempt_2"])
            choice = next(
                (
                    np.asarray(candidate)
                    for candidate in treatment_selection.get(key, [])
                    if not np.array_equal(np.asarray(candidate), control1)
                    and np.asarray(candidate).shape in {control1.shape, control2.shape}
                ),
                control2,
            )
            output["attempt_2"] = choice.tolist()
    diversity_merge, diversity_changes = _diversity_merge(
        control,
        control_decoder,
        treatment_decoder,
    )

    control_score, control_solved = _score(control, truth, solutions)
    treatment_score, treatment_solved = _score(treatment, truth, solutions)
    merge_score, merge_solved = _score(safe_merge, truth, solutions)
    diversity_score, diversity_solved = _score(
        diversity_merge,
        truth,
        solutions,
    )
    oracle = {}
    for key, target in truth.items():
        control_pool = control_decoder.decoded_results.get(key, {})
        treatment_pool = treatment_decoder.decoded_results.get(key, {})
        control_has = any(
            np.array_equal(np.asarray(sample["solution"]), target)
            for sample in control_pool.values()
        )
        treatment_has = any(
            np.array_equal(np.asarray(sample["solution"]), target)
            for sample in treatment_pool.values()
        )
        oracle[key] = {
            "control": control_has,
            "treatment": treatment_has,
            "newly_covered": treatment_has and not control_has,
            "lost": control_has and not treatment_has,
        }
    telemetry = {}
    for arm in ("control", "treatment"):
        path = run_root / f"{arm}_telemetry.jsonl"
        rows = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ] if path.is_file() else []
        telemetry[arm] = {
            "runs": len(rows),
            "tasks": sorted({row["task"] for row in rows}),
            "timeouts": sorted(
                {row["task"] for row in rows if row.get("timed_out")}
            ),
            "elapsed_seconds": sum(float(row.get("elapsed", 0)) for row in rows),
        }
    checks = {
        "control_all_tasks": len(telemetry["control"]["tasks"]) == len(tasks),
        "treatment_all_tasks": len(telemetry["treatment"]["tasks"]) == len(tasks),
        "no_control_timeouts": not telemetry["control"]["timeouts"],
        "no_treatment_timeouts": not telemetry["treatment"]["timeouts"],
        "attempt1_unchanged": all(
            np.array_equal(
                np.asarray(control[task][index]["attempt_1"]),
                np.asarray(safe_merge[task][index]["attempt_1"]),
            )
            for task in tasks
            for index in range(len(control[task]))
        ),
    }
    safe_ok = (
        not (control_solved - merge_solved)
        and bool(merge_solved - control_solved)
    )
    diversity_ok = (
        not (control_solved - diversity_solved)
        and bool(diversity_solved - control_solved)
    )
    checks["safe_or_diversity_promotion"] = safe_ok or diversity_ok
    checks["all_attempt1_unchanged"] = all(
        np.array_equal(
            np.asarray(control[task][index]["attempt_1"]),
            np.asarray(selected[task][index]["attempt_1"]),
        )
        for selected in (safe_merge, diversity_merge)
        for task in tasks
        for index in range(len(control[task]))
    )
    checks.pop("attempt1_unchanged")
    return {
        "schema_version": 1,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_NABIDNUR_HOLDOUT_SFT_PANEL",
        "adapter": str(adapter),
        "panel_manifest": str(panel_root / "panel_manifest.json"),
        "tasks": tasks,
        "control": {
            "score": control_score,
            "solved": sorted(control_solved),
        },
        "treatment": {
            "score": treatment_score,
            "delta_points": treatment_score - control_score,
            "gained": sorted(treatment_solved - control_solved),
            "lost": sorted(control_solved - treatment_solved),
        },
        "safe_merge": {
            "score": merge_score,
            "delta_points": merge_score - control_score,
            "gained": sorted(merge_solved - control_solved),
            "lost": sorted(control_solved - merge_solved),
        },
        "diversity_merge": {
            "score": diversity_score,
            "delta_points": diversity_score - control_score,
            "gained": sorted(diversity_solved - control_solved),
            "lost": sorted(control_solved - diversity_solved),
            "changes": diversity_changes,
            "rule": (
                "when control top-1 appears in at least 75% of views, "
                "fill attempt_2 with the best adapter grid absent from the "
                "entire control pool"
            ),
        },
        "oracle": oracle,
        "telemetry": telemetry,
        "checks": checks,
        "ok": all(checks.values()),
        "decision": (
            "advance_heldout_sft"
            if all(checks.values())
            else "reject_heldout_sft"
        ),
        "claim_boundary": (
            "Task-disjoint confirmation panel sampled from the 240 "
            "scored-test-shaped public tasks. Labels score frozen outputs."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel-root", type=Path, default=DEFAULT_PANEL)
    parser.add_argument("--run-root", type=Path, default=DEFAULT_RUN)
    parser.add_argument("--adapter", type=Path, default=DEFAULT_ADAPTER)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--minutes", type=int, default=150)
    parser.add_argument(
        "--stage",
        choices=("prepare", "control", "treatment", "audit", "all"),
        default="all",
    )
    args = parser.parse_args()
    panel_root = args.panel_root.resolve()
    run_root = args.run_root.resolve()
    adapter = args.adapter.resolve()
    if args.stage in ("treatment", "audit", "all"):
        if not (adapter / "adapter_model.safetensors").is_file():
            raise SystemExit(f"missing holdout adapter: {adapter}")
    if args.stage == "prepare":
        print(json.dumps(prepare(panel_root, run_root), indent=2, sort_keys=True))
        return
    if args.stage in ("run", "control", "treatment", "all"):
        if not (run_root / "work" / "starter.py").is_file():
            prepare(panel_root, run_root)
    if args.stage in ("control", "all"):
        print(
            json.dumps(
                _run_arm(
                    arm="control",
                    panel_root=panel_root,
                    run_root=run_root,
                    minutes=args.minutes,
                    adapter=None,
                ),
                indent=2,
                sort_keys=True,
            )
        )
    if args.stage in ("treatment", "all"):
        print(
            json.dumps(
                _run_arm(
                    arm="treatment",
                    panel_root=panel_root,
                    run_root=run_root,
                    minutes=args.minutes,
                    adapter=adapter,
                ),
                indent=2,
                sort_keys=True,
            )
        )
    if args.stage in ("audit", "all"):
        report = audit(panel_root, run_root, adapter)
        args.output.resolve().write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
