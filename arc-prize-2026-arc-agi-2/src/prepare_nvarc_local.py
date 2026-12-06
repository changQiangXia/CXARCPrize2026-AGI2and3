"""Prepare the public NVARC notebook for serial local execution."""

from __future__ import annotations

import json
import textwrap
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "candidate_nvarc_adaptive.ipynb"
)
WORK_DIR = NOTEBOOK.parent / "local_work"

SELECT_SCRIPT = r'''"""Select local NVARC candidates and write a format-checked submission."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

WORK_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK_DIR))

from arc_decoder import ArcDecoder
from arc_loader import ArcDataset


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--inference-dir", type=Path, required=True)
    parser.add_argument("--submission", type=Path, required=True)
    args = parser.parse_args()

    data = ArcDataset.from_file(args.input_dir / "arc-agi_evaluation_challenges.json")
    data = data.load_replies(args.input_dir / "arc-agi_evaluation_solutions.json")
    decoder = ArcDecoder(data.split_multi_replies(), n_guesses=2)
    decoder.load_decoded_results(str(args.inference_dir))
    results = decoder.run_rank_fusion_selection_algo()
    submission = data.get_submission(results)
    fallback_keys = data.complete_submission_with_fallback(
        results,
        submission,
    )
    data.assert_submission_complete(submission)

    args.submission.parent.mkdir(parents=True, exist_ok=True)
    args.submission.write_text(json.dumps(submission), encoding="utf-8")
    score = data.validate_submission(submission)
    manifest_path = args.submission.with_suffix(
        args.submission.suffix + ".manifest.json"
    )
    manifest_path.write_text(
        json.dumps(
            {
                "task_count": len(submission),
                "selected_output_count": len(results),
                "fallback_outputs": fallback_keys,
                "score_task_units": score,
                "score_percentage": 100.0 * score / len(data.keys),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("tasks in submission:", len(submission))
    print(
        "fallback outputs:",
        len(fallback_keys),
        fallback_keys[:10],
    )
    print("local evaluation task units:", score)
    print(
        "local evaluation percentage:",
        100.0 * score / len(data.keys),
    )
    print("selection manifest:", manifest_path)


if __name__ == "__main__":
    main()
'''

RUN_SCRIPT = r'''"""Run one NVARC task serially and select an evaluation submission."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

WORK_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = WORK_DIR.parents[2]


def completed_pass_a_tasks(telemetry):
    completed = set()
    if not telemetry.is_file():
        return completed
    for line in telemetry.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if (
            record.get("pass_name") == "A"
            and not record.get("timed_out", False)
        ):
            completed.add(record.get("task"))
    return completed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--task-id", default="0934a4d8")
    parser.add_argument("--all-eval", action="store_true")
    parser.add_argument("--skip-existing", action="store_true")
    parser.add_argument("--max-tasks", type=int, default=None)
    parser.add_argument("--minutes", type=int, default=60)
    parser.add_argument("--inference-dir", type=Path, default=None)
    parser.add_argument("--submission", type=Path, default=None)
    args = parser.parse_args()

    model_dir = args.model_dir.expanduser().resolve()
    if not (model_dir / "config.json").is_file():
        raise SystemExit(f"model config not found: {model_dir / 'config.json'}")

    input_dir = PROJECT_ROOT / "input"
    inference_dir = args.inference_dir or (WORK_DIR / "inference_outputs")
    inference_dir = inference_dir.expanduser().resolve()
    flags_dir = WORK_DIR / "flags"
    submission = args.submission or (WORK_DIR / "submission.json")
    submission = submission.expanduser().resolve()
    for path in (inference_dir, flags_dir):
        path.mkdir(parents=True, exist_ok=True)

    challenge_path = input_dir / "arc-agi_evaluation_challenges.json"
    if args.all_eval:
        tasks = sorted(json.loads(challenge_path.read_text(encoding="utf-8")))
    else:
        tasks = [task.strip() for task in args.task_id.split(",") if task.strip()]
    if args.skip_existing:
        completed = completed_pass_a_tasks(
            WORK_DIR / "telemetry.jsonl"
        )
        tasks = [
            task
            for task in tasks
            if task not in completed
        ]
    if args.max_tasks is not None:
        tasks = tasks[: args.max_tasks]
    if not tasks:
        print("no tasks selected")
        return

    env = dict(os.environ)
    env.update(
        {
            "ARC_N_WORKERS": "1",
            "ARC_COMMIT_TASKS": ",".join(tasks),
            "ARC_TEST_PATH": str(challenge_path),
            "ARC_MODEL_PATH": str(model_dir),
            "ARC_OUT_DIR": str(inference_dir),
            "ARC_TELEMETRY": str(WORK_DIR / "telemetry.jsonl"),
            "ARC_FLAG_DIR": str(flags_dir),
            "ARC_BENCH": "0",
            "PYTHONUNBUFFERED": "1",
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
            "OMP_NUM_THREADS": "12",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_DATASETS_OFFLINE": "1",
            "UNSLOTH_DISABLE_STATISTICS": "1",
        }
    )
    env.pop("KAGGLE_IS_COMPETITION_RERUN", None)

    end_time = time.time() + args.minutes * 60
    cmd = [sys.executable, str(WORK_DIR / "starter.py"), "--end-time", str(end_time)]
    print("tasks:", len(tasks), "first:", tasks[0], "last:", tasks[-1])
    print("running:", " ".join(cmd))
    subprocess.run(cmd, cwd=WORK_DIR, env=env, check=True)

    select_cmd = [
        sys.executable,
        str(WORK_DIR / "select_submission.py"),
        "--input-dir",
        str(input_dir),
        "--inference-dir",
        str(inference_dir),
        "--submission",
        str(submission),
    ]
    subprocess.run(select_cmd, cwd=WORK_DIR, env=env, check=True)
    print("submission:", submission)


if __name__ == "__main__":
    main()
'''


def extract_sources() -> list[Path]:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for cell in notebook["cells"]:
        if cell["cell_type"] != "code":
            continue
        source = (
            "".join(cell["source"])
            if isinstance(cell["source"], list)
            else cell["source"]
        )
        first_line, separator, body = source.partition("\n")
        if not first_line.startswith("%%writefile ") or not separator:
            continue
        filename = first_line.removeprefix("%%writefile ").strip()
        if Path(filename).name != filename or not filename.endswith(".py"):
            raise ValueError(f"Unsupported generated file path: {filename}")
        destination = WORK_DIR / filename
        destination.write_text(body, encoding="utf-8")
        written.append(destination)
    return written


def main() -> None:
    written = extract_sources()
    (WORK_DIR / "select_submission.py").write_text(
        textwrap.dedent(SELECT_SCRIPT), encoding="utf-8"
    )
    (WORK_DIR / "run_single.py").write_text(
        textwrap.dedent(RUN_SCRIPT), encoding="utf-8"
    )
    required = {"arc_loader.py", "arc_decoder.py", "arc_sched.py", "arc_solver.py", "starter.py"}
    missing = required - {path.name for path in written}
    if missing:
        raise RuntimeError(f"Notebook extraction incomplete: {sorted(missing)}")
    print("prepared", WORK_DIR)
    for path in sorted(WORK_DIR.glob("*.py")):
        print(path.name, path.stat().st_size)


if __name__ == "__main__":
    main()
