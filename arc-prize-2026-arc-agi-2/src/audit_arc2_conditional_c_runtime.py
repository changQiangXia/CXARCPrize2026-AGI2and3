"""Execute the conditional-C runtime cell with the training subprocess stubbed."""

from __future__ import annotations

import json
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_conditional_c"
    / "candidate_arc2_koushik_v1_conditional_c.ipynb"
)
PRIMARY_OUTPUTS = (
    ROOT / "research" / "local_ttt_consensus_panel" / "inference_outputs"
)
CHALLENGES = ROOT / "input" / "arc-agi_evaluation_challenges.json"
OUTPUT = ROOT / "research" / "ARC2_CONDITIONAL_C_RUNTIME_DRY_RUN.json"
PANEL_TASKS = ("6e453dd6", "53fb4810", "b5ca7ac4")


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def run() -> dict[str, Any]:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    decoder_source = _source(notebook["cells"][3]).split("\n", 1)[1]
    runtime_source = _source(notebook["cells"][7])
    challenges = json.loads(CHALLENGES.read_text(encoding="utf-8"))
    panel_challenges = {
        task: challenges[task]
        for task in PANEL_TASKS
    }
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        inference = root / "inference_outputs"
        working = root / "working"
        input_dir = root / "input"
        inference.mkdir()
        working.mkdir()
        input_dir.mkdir()
        challenge_path = input_dir / "arc-agi_evaluation_challenges.json"
        challenge_path.write_text(
            json.dumps(panel_challenges),
            encoding="utf-8",
        )
        (root / "arc_decoder.py").write_text(
            decoder_source,
            encoding="utf-8",
        )
        for task in PANEL_TASKS:
            for path in PRIMARY_OUTPUTS.glob(f"{task}_*"):
                shutil.copy2(path, inference / path.name)
        for rank in range(4):
            (root / f"worker{rank}").write_text("stale")

        patched = runtime_source
        replacements = {
            "/kaggle/inference_outputs": str(inference),
            (
                "/kaggle/input/competitions/arc-prize-2026-arc-agi-2/"
                "arc-agi_evaluation_challenges.json"
            ): str(challenge_path),
            "/kaggle/working/arc2_tail_tasks.json": str(
                working / "arc2_tail_tasks.json"
            ),
            "/kaggle/working/arc2_tail_status.json": str(
                working / "arc2_tail_status.json"
            ),
            "/kaggle/worker": str(root / "worker"),
        }
        for old, new in replacements.items():
            patched = patched.replace(old, new)

        calls: list[dict[str, Any]] = []
        original_run = subprocess.run

        def fake_run(command, *, env=None, check=False):
            captured_env = {
                key: (env or {}).get(key)
                for key in (
                    "ARC_TAIL_TASKS",
                    "ARC_OUTPUT_SUFFIX",
                    "ARC_TRAIN_SEED",
                    "ARC_LORA_SEED",
                    "ARC_EVAL_SEED",
                    "ARC_SCORE_SEED",
                )
            }
            calls.append(
                {
                    "command": list(command),
                    "env": captured_env,
                    "check": check,
                }
            )
            return SimpleNamespace(returncode=0)

        subprocess.run = fake_run
        previous_path = list(sys.path)
        try:
            sys.path.insert(0, str(root))
            namespace = {
                "__name__": "conditional_c_runtime_dry_run",
                "global_end_time": time.time() + 7200,
            }
            environment = dict(os.environ)
            environment.pop("KAGGLE_IS_COMPETITION_RERUN", None)
            old_environment = dict(os.environ)
            os.environ.clear()
            os.environ.update(environment)
            try:
                with redirect_stdout(io.StringIO()):
                    exec(
                        compile(patched, "<conditional-c-runtime>", "exec"),
                        namespace,
                    )
            finally:
                os.environ.clear()
                os.environ.update(old_environment)
        finally:
            subprocess.run = original_run
            sys.path[:] = previous_path

        status = json.loads(
            (working / "arc2_tail_status.json").read_text(encoding="utf-8")
        )
        tasks_file = working / "arc2_tail_tasks.json"
        tasks = json.loads(tasks_file.read_text(encoding="utf-8"))
        sentinels_removed = all(
            not (root / f"worker{rank}").exists() for rank in range(4)
        )
        call_env = calls[0]["env"] if calls else {}
        checks = {
            "status_written": status.get("enabled") is True,
            "only_b5ca_selected": tasks == ["b5ca7ac4"],
            "subprocess_called_once": len(calls) == 1,
            "starter_command": bool(calls)
            and calls[0]["command"][-3:] == [
                "starter.py",
                "--end-time",
                calls[0]["command"][-1],
            ],
            "tail_tasks_env": call_env.get("ARC_TAIL_TASKS")
            == str(tasks_file),
            "output_suffix_env": call_env.get("ARC_OUTPUT_SUFFIX")
            == ".p3",
            "seed_env": (
                call_env.get("ARC_TRAIN_SEED"),
                call_env.get("ARC_LORA_SEED"),
                call_env.get("ARC_EVAL_SEED"),
                call_env.get("ARC_SCORE_SEED"),
            )
            == ("31", "211", "47", "31047"),
            "worker_sentinels_removed": sentinels_removed,
            "status_tasks_match": status.get("tasks") == tasks,
        }
        return {
            "schema_version": 1,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "candidate": str(NOTEBOOK.parent),
            "mode": "runtime_cell_with_training_subprocess_stubbed",
            "tasks": tasks,
            "tail_status": status,
            "subprocess_calls": calls,
            "checks": checks,
            "ok": all(checks.values()),
            "claim_boundary": (
                "This executes the real gate/selection cell but stubs the "
                "second training subprocess. It verifies orchestration, not "
                "model output or score."
            ),
        }


def main() -> None:
    report = run()
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
