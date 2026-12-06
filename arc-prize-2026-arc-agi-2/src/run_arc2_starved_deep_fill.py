"""Run and audit a fill-only low-threshold deep pass on starved ARC2 outputs."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import src.run_arc2_global_meta_sft_panel as panel  # noqa: E402


PANEL_ROOT = ROOT / "research" / "arc2_starved_deep_fill"
MANIFEST = PANEL_ROOT / "panel_manifest.json"
WORK = PANEL_ROOT / "work"
OUTPUTS = PANEL_ROOT / "deep_outputs"
REPORT = ROOT / "research" / "ARC2_STARVED_DEEP_FILL_20261101.json"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fill_only_attempt_2(attempt_1, attempt_2, ranked):
    """Return (attempt_2, changed); never changes a pair that is already distinct."""
    first = np.asarray(attempt_1)
    second = np.asarray(attempt_2)
    if not np.array_equal(first, second):
        return second, False
    for candidate in ranked:
        value = np.asarray(candidate)
        if value.shape == first.shape and not np.array_equal(value, first):
            return value, True
    return second, False


def _verify_sources(manifest: dict) -> None:
    source = manifest["source"]
    hashes = {
        "challenges": "challenge_sha256",
        "solutions": "solution_sha256",
        "control_submission": "control_submission_sha256",
    }
    for key, hash_key in hashes.items():
        path = ROOT / source[key]
        actual = _sha256(path)
        expected = source[hash_key]
        if actual != expected:
            raise RuntimeError(
                f"source hash mismatch for {key}: {actual} != {expected}"
            )


def prepare() -> dict[str, Any]:
    manifest = _load(MANIFEST)
    _verify_sources(manifest)
    if PANEL_ROOT.exists() and any(PANEL_ROOT.iterdir()):
        existing = {path.name for path in PANEL_ROOT.iterdir()}
        if existing != {"panel_manifest.json"}:
            raise SystemExit(f"non-empty panel root: {PANEL_ROOT}")
    WORK.mkdir(parents=True, exist_ok=True)
    for source in panel.CANDIDATE_WORK.glob("*.py"):
        shutil.copy2(source, WORK / source.name)
    return {
        "work": str(WORK),
        "tasks": manifest["tasks"],
        "solver_sha256": _sha256(WORK / "arc_solver.py"),
    }


def run(minutes: int) -> dict[str, Any]:
    manifest = _load(MANIFEST)
    if not (WORK / "starter.py").is_file():
        prepare()
    if OUTPUTS.exists():
        raise SystemExit(f"output directory already exists: {OUTPUTS}")
    OUTPUTS.mkdir()
    flags = PANEL_ROOT / "flags"
    flags.mkdir()
    telemetry = PANEL_ROOT / "telemetry.jsonl"
    config = manifest["deep_config"]
    env = dict(os.environ)
    env.update(
        {
            "ARC_N_WORKERS": "1",
            "ARC_COMMIT_TASKS": ",".join(manifest["tasks"]),
            "ARC_TEST_PATH": str(
                ROOT / "input" / "arc-agi_evaluation_challenges.json"
            ),
            "ARC_MODEL_PATH": str(ROOT / config["model"]),
            "ARC_GLOBAL_ADAPTER": "",
            "ARC_MIN_PROB": str(config["min_probability"]),
            "ARC_WINDOW_PER_VIEW": str(
                config["dfs_window_seconds_per_four_views"] / 4
            ),
            "ARC_A_TRAIN_SEED": str(config["train_seed"]),
            "ARC_A_LORA_SEED": str(config["lora_seed"]),
            "ARC_A_EVAL_SEED": str(config["eval_seed"]),
            "ARC_OUT_DIR": str(OUTPUTS),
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
            str(WORK / "starter.py"),
            "--end-time",
            str(started + minutes * 60),
        ],
        cwd=WORK,
        env=env,
        check=False,
    )
    return {
        "returncode": result.returncode,
        "elapsed_seconds": time.time() - started,
        "candidate_files": sum(path.is_file() for path in OUTPUTS.iterdir()),
        "telemetry": str(telemetry),
    }


def _decode_deep(tasks: list[str]):
    if str(WORK) not in sys.path:
        sys.path.insert(0, str(WORK))
    from arc_loader import ArcDataset

    panel.WORK = WORK
    panel.TASKS = tuple(tasks)
    data = ArcDataset.from_file(
        ROOT / "input" / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        ROOT / "input" / "arc-agi_evaluation_solutions.json"
    )
    data = data.change_keys(tasks, keep_flags=True)
    module = panel._decoder_module()
    decoder = module.ArcDecoder(data.split_multi_replies(), 2)
    # Only the first A-style deep pass participates; any automatic second tail
    # files have a .p2 suffix and are intentionally excluded.
    for path in sorted(OUTPUTS.iterdir()):
        if not path.is_file() or path.name.endswith(".p2"):
            continue
        import bz2
        import pickle

        with bz2.BZ2File(path) as handle:
            samples = pickle.load(handle)
        base = path.name.split(".")[0]
        decoder.decoded_results.setdefault(base, {})
        for index, sample in enumerate(samples):
            decoder.decoded_results[base][f"{path.name}.out{index}"] = sample
    selected = decoder.run_selection_algo()
    return data, decoder, selected


def audit() -> dict[str, Any]:
    manifest = _load(MANIFEST)
    _verify_sources(manifest)
    control = _load(ROOT / manifest["source"]["control_submission"])
    solutions = _load(ROOT / "input" / "arc-agi_evaluation_solutions.json")
    _, decoder, deep_selection = _decode_deep(manifest["tasks"])

    rows = {}
    merged = json.loads(json.dumps(control))
    for key in sorted(manifest["target_outputs"]):
        task, output_index = key.rsplit("_", 1)
        output_index = int(output_index)
        target = np.asarray(solutions[task][output_index])
        current = control[task][output_index]
        attempt_1 = np.asarray(current["attempt_1"])
        attempt_2 = np.asarray(current["attempt_2"])
        ranked = [
            np.asarray(grid)
            for grid in deep_selection.get(key, [])
            if np.asarray(grid).shape == attempt_1.shape
            and not np.array_equal(np.asarray(grid), attempt_1)
        ]
        replacement, changed = fill_only_attempt_2(
            attempt_1,
            attempt_2,
            ranked,
        )
        if changed:
            merged[task][output_index]["attempt_2"] = replacement.tolist()
        final_attempts = [
            np.asarray(merged[task][output_index]["attempt_1"]),
            np.asarray(merged[task][output_index]["attempt_2"]),
        ]
        baseline_exact = any(
            np.array_equal(grid, target) for grid in (attempt_1, attempt_2)
        )
        merged_exact = any(
            np.array_equal(grid, target) for grid in final_attempts
        )
        rows[key] = {
            "baseline_exact": baseline_exact,
            "merged_exact": merged_exact,
            "baseline_attempts_distinct": not np.array_equal(
                attempt_1, attempt_2
            ),
            "deep_candidate_count": len(deep_selection.get(key, [])),
            "shape_compatible_distinct_candidates": len(ranked),
            "attempt_2_changed": changed,
            "deep_pool_contains_truth": any(
                np.array_equal(np.asarray(grid), target)
                for grid in deep_selection.get(key, [])
            ),
        }

    task_outputs = {
        task: len(outputs)
        for task, outputs in solutions.items()
    }
    tasks = manifest["tasks"]

    def score(submission: dict) -> float:
        total = 0.0
        for task in tasks:
            count = 0
            for index in range(task_outputs[task]):
                target = np.asarray(solutions[task][index])
                count += any(
                    np.array_equal(
                        np.asarray(submission[task][index][slot]), target
                    )
                    for slot in ("attempt_1", "attempt_2")
                )
            total += count / task_outputs[task]
        return total

    gains = [
        key
        for key, row in rows.items()
        if row["merged_exact"] and not row["baseline_exact"]
    ]
    losses = [
        key
        for key, row in rows.items()
        if row["baseline_exact"] and not row["merged_exact"]
    ]
    telemetry_path = PANEL_ROOT / "telemetry.jsonl"
    telemetry = [
        json.loads(line)
        for line in telemetry_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ] if telemetry_path.is_file() else []
    completed_tasks = sorted({row["task"] for row in telemetry})
    timeouts = sorted(
        {row["task"] for row in telemetry if row.get("timed_out")}
    )
    checks = {
        "all_tasks_terminal": completed_tasks == sorted(tasks),
        "no_timeout": not timeouts,
        "attempt_1_unchanged": all(
            np.array_equal(
                np.asarray(control[task][index]["attempt_1"]),
                np.asarray(merged[task][index]["attempt_1"]),
            )
            for task in tasks
            for index in range(task_outputs[task])
        ),
        "net_new_exact": bool(gains),
        "no_known_loss": not losses,
    }
    decision = (
        "promote_fill_only_deep"
        if all(checks.values())
        else "kill_starved_deep"
    )
    control_score = score(control)
    merged_score = score(merged)
    report = {
        "schema_version": 1,
        "created_at_utc": time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
        ),
        "experiment_id": "ARC2_STARVED_DEEP_FILL",
        "decision": decision,
        "checks": checks,
        "control_score": control_score,
        "merged_score": merged_score,
        "delta_points": merged_score - control_score,
        "gains": gains,
        "losses": losses,
        "rows": rows,
        "telemetry": {
            "runs": len(telemetry),
            "tasks": completed_tasks,
            "timeouts": timeouts,
            "elapsed_seconds": sum(
                float(row.get("elapsed", 0.0)) for row in telemetry
            ),
        },
        "candidate_files": sum(
            path.is_file() for path in OUTPUTS.iterdir()
        ) if OUTPUTS.is_dir() else 0,
        "claim_boundary": (
            "One fixed public-evaluation starved panel. Labels are used only "
            "after the deep pass and fill-only policy are frozen. This does "
            "not authorize dev or scoring."
        ),
    }
    REPORT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--minutes", type=int, default=30)
    parser.add_argument(
        "--stage",
        choices=("prepare", "run", "audit", "all"),
        default="all",
    )
    args = parser.parse_args()
    if args.stage == "prepare":
        print(json.dumps(prepare(), indent=2, sort_keys=True))
        return
    if args.stage in ("run", "all"):
        print(json.dumps(run(args.minutes), indent=2, sort_keys=True))
    if args.stage in ("audit", "all"):
        print(json.dumps(audit(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
