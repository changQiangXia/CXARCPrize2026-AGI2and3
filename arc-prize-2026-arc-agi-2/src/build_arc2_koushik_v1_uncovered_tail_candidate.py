"""Build a second-pass candidate that fills only zero-candidate outputs."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc2_koushik_v1_conditional_c_candidate import (
    CONTROL_DIR,
    CONTROL_NOTEBOOK,
    CONTROL_SHA256,
    DECODER_CELL,
    FINALIZER_CELL,
    RUN_CELL,
    SOLVER_CELL,
    STARTER_CELL,
    _decoder_source,
    _lines,
    _replace_once,
    _sha,
    _solver_source,
    _source,
    _starter_source,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_uncovered_tail"
)
NOTEBOOK_NAME = "candidate_arc2_koushik_v1_uncovered_tail.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-koushik-v1-uncovered-tail"
KERNEL_TITLE = "ARC2 Koushik V1 Uncovered Tail"
MAX_TAIL_TASKS = 12
DEV_TAIL_UNIVERSE = {"291dc1e1"}
TAIL_SEEDS = {
    "train": 31,
    "lora": 211,
    "eval": 47,
    "score": 31047,
}


def _decoder_with_uncovered_selector(original: str) -> str:
    source = _decoder_source(original)
    anchor = (
        "    def run_selection_algo(self, selection_algorithm=score_kgmon):\n"
        "        return {bk: selection_algorithm({k: g for k, g in v.items()}) for bk, v in self.decoded_results.items()}\n"
    )
    extension = anchor + r'''

    def run_uncovered_tail_selection_algo(self):
        """Use tail top-2 only where the primary pass has no candidate."""
        primary = {}
        tail = {}
        for output_key, samples in self.decoded_results.items():
            primary_samples = {}
            tail_samples = {}
            for sample_id, sample in samples.items():
                stem = sample_id.split(".out", 1)[0]
                if ".p3" in stem:
                    tail_samples[sample_id] = sample
                else:
                    primary_samples[sample_id] = sample
            if primary_samples:
                primary[output_key] = primary_samples
            if tail_samples:
                tail[output_key] = tail_samples
        selected = {}
        for output_key in sorted(set(primary) | set(tail)):
            source = primary.get(output_key) or tail.get(output_key) or {}
            selected[output_key] = score_kgmon(source)[:self.n_guesses]
        return selected
'''
    return _replace_once(
        source,
        anchor,
        extension,
        "uncovered selection method anchor",
    )


def _solver_source_with_model_resolver(original: str) -> str:
    if "def resolve_model_dir():" in original:
        if "model_name=resolve_model_dir()," not in original:
            raise RuntimeError("existing model resolver is not wired")
        return original
    original = _replace_once(
        original,
        "import os\nimport zlib\n",
        "import glob\nimport os\nimport zlib\n",
        "model resolver imports",
    )
    worker_anchor = "def worker(rank, queue, end_time):\n"
    resolver = r'''def resolve_model_dir():
    """Locate the attached ARC2 checkpoint across Kaggle mount layouts."""
    requested = os.environ.get("ARC_MODEL_DIR", "").strip()
    candidates = [
        requested,
        "/kaggle/input/models/sorokin/qwen3_4b_grids15_sft139/transformers/bfloat16/1",
        "/kaggle/input/qwen3_4b_grids15_sft139/transformers/bfloat16/1",
        "/kaggle/input/models/sorokin/qwen3_4b_grids15_sft139/Transformers/bfloat16/1",
        "/kaggle/input/qwen3_4b_grids15_sft139/Transformers/bfloat16/1",
    ]
    for candidate in candidates:
        if candidate and os.path.isfile(os.path.join(candidate, "config.json")):
            return candidate
    for config_path in glob.glob("/kaggle/input/**/config.json", recursive=True):
        candidate = os.path.dirname(config_path)
        normalized = candidate.lower()
        if (
            "qwen3_4b_grids15_sft139" in normalized
            and os.path.isfile(os.path.join(candidate, "tokenizer.json"))
        ):
            return candidate
    raise FileNotFoundError(
        "qwen3_4b_grids15_sft139 checkpoint not found under /kaggle/input"
    )


'''
    original = _replace_once(
        original,
        worker_anchor,
        resolver + worker_anchor,
        "model resolver insertion",
    )
    return _replace_once(
        original,
        (
            '        model_name="/kaggle/input/qwen3_4b_grids15_sft139/'
            'transformers/bfloat16/1",\n'
        ),
        "        model_name=resolve_model_dir(),\n",
        "model source resolution",
    )


def _finalizer_source(original: str) -> str:
    return _replace_once(
        original,
        "submission = data.get_submission(decoder.run_selection_algo())\n",
        "submission = data.get_submission(\n"
        "    decoder.run_uncovered_tail_selection_algo()\n"
        ")\n",
        "uncovered finalizer selection",
    )


def _tail_runtime_source() -> str:
    return f'''import json as _tail_json
import os as _tail_os
import subprocess as _tail_subprocess
import sys as _tail_sys
import time as _tail_time
from pathlib import Path as _TailPath

from arc_decoder import ArcDecoder as _TailDecoder

_TAIL_DISABLE = _tail_os.environ.get("ARC_TAIL_DISABLE", "").strip().lower() in {{"1", "true", "on", "yes"}}
_tail_remaining = float(global_end_time) - _tail_time.time()
_tail_status = {{"enabled": not _TAIL_DISABLE, "remaining_seconds": round(_tail_remaining, 1)}}
_tail_dev_failure = False
if _TAIL_DISABLE or _tail_remaining < 1800:
    _tail_status.update(reason="disabled_or_insufficient_time", tasks=[])
else:
    try:
        _tail_mode = _tail_os.environ.get("KAGGLE_IS_COMPETITION_RERUN")
        _tail_data_path = (
            "/kaggle/input/competitions/arc-prize-2026-arc-agi-2/arc-agi_test_challenges.json"
            if _tail_mode
            else "/kaggle/input/competitions/arc-prize-2026-arc-agi-2/arc-agi_evaluation_challenges.json"
        )
        with open(_tail_data_path) as _tail_handle:
            _tail_challenges = _tail_json.load(_tail_handle)
        _universe_text = _tail_os.environ.get("ARC_TASK_UNIVERSE", "").strip()
        if _universe_text:
            _tail_universe = {{
                _task.strip()
                for _task in _universe_text.split(",")
                if _task.strip() in _tail_challenges
            }}
        elif not _tail_mode:
            _tail_universe = {DEV_TAIL_UNIVERSE!r}
        else:
            _tail_universe = set(_tail_challenges)
        _tail_decoder = _TailDecoder(None, 2)
        _tail_decoder.load_decoded_results("/kaggle/inference_outputs")
        _tail_primary = set()
        for _output_key, _samples in _tail_decoder.decoded_results.items():
            if any(
                ".p3" not in _sample_id.split(".out", 1)[0]
                for _sample_id in _samples
            ):
                _tail_primary.add(_output_key)
        _expected = {{
            f"{{_task}}_{{_index}}"
            for _task in _tail_universe
            for _index in range(len(_tail_challenges[_task]["test"]))
        }}
        _missing = sorted(_expected - _tail_primary)
        _tail_tasks = sorted({{
            _output_key.rsplit("_", 1)[0]
            for _output_key in _missing
        }})[:{MAX_TAIL_TASKS}]
        _tail_path = _TailPath("/kaggle/working/arc2_uncovered_tail_tasks.json")
        _tail_path.write_text(_tail_json.dumps(_tail_tasks))
        _tail_status.update(
            tasks=_tail_tasks,
            missing_outputs=_missing,
            primary_outputs=len(_tail_primary),
        )
        if _tail_tasks:
            for _rank in range(4):
                _TailPath(f"/kaggle/worker{{_rank}}").unlink(missing_ok=True)
            _tail_env = dict(_tail_os.environ)
            _tail_env.update(
                {{
                    "ARC_TAIL_TASKS": str(_tail_path),
                    "ARC_OUTPUT_SUFFIX": ".p3",
                    "ARC_TRAIN_SEED": "{TAIL_SEEDS['train']}",
                    "ARC_LORA_SEED": "{TAIL_SEEDS['lora']}",
                    "ARC_EVAL_SEED": "{TAIL_SEEDS['eval']}",
                    "ARC_SCORE_SEED": "{TAIL_SEEDS['score']}",
                }}
            )
            _tail_completed = _tail_subprocess.run(
                [
                    _tail_sys.executable,
                    "starter.py",
                    "--end-time",
                    str(global_end_time),
                ],
                env=_tail_env,
                check=False,
            )
            _tail_status["returncode"] = _tail_completed.returncode
            if _tail_completed.returncode != 0:
                raise RuntimeError(
                    "tail starter exited with "
                    f"code {{_tail_completed.returncode}}"
                )
    except Exception as _tail_exc:
        _tail_status.update(
            reason=f"{{type(_tail_exc).__name__}}: {{_tail_exc}}",
            tasks=[],
        )
        _tail_dev_failure = not bool(
            _tail_os.environ.get("KAGGLE_IS_COMPETITION_RERUN")
        )
    else:
        _tail_dev_failure = False
_TailPath("/kaggle/working/arc2_uncovered_tail_status.json").write_text(
    _tail_json.dumps(_tail_status, indent=2, sort_keys=True) + "\\n"
)
print("ARC2_UNCOVERED_TAIL_STATUS", _tail_status, flush=True)
if _tail_dev_failure:
    raise RuntimeError(f"visible-dev tail failure: {{_tail_status['reason']}}")
'''


def build_notebook() -> dict[str, Any]:
    if _sha(CONTROL_NOTEBOOK) != CONTROL_SHA256:
        raise RuntimeError("Astra control hash changed")
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    cells[DECODER_CELL]["source"] = _lines(
        _decoder_with_uncovered_selector(_source(cells[DECODER_CELL]))
    )
    cells[SOLVER_CELL]["source"] = _lines(
        _solver_source_with_model_resolver(
            _solver_source(_source(cells[SOLVER_CELL]))
        )
    )
    cells[STARTER_CELL]["source"] = _lines(
        _starter_source(_source(cells[STARTER_CELL]))
    )
    cells[FINALIZER_CELL]["source"] = _lines(
        _finalizer_source(_source(cells[FINALIZER_CELL]))
    )
    cells.insert(
        RUN_CELL + 1,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(_tail_runtime_source()),
        },
    )
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(
        (CONTROL_DIR / "kernel-metadata.json").read_text(encoding="utf-8")
    )
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "is_private": True,
        }
    )
    return metadata


def build(
    output_dir: Path = OUTPUT_DIR,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    paths = {
        "notebook": output_dir / NOTEBOOK_NAME,
        "metadata": output_dir / "kernel-metadata.json",
        "readme": output_dir / "README.md",
        "manifest": output_dir / "candidate_manifest.json",
    }
    if not force and any(path.exists() for path in paths.values()):
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    notebook = build_notebook()
    if len(notebook["cells"]) != len(control["cells"]) + 1:
        raise RuntimeError("candidate must add exactly one runtime cell")
    output_dir.mkdir(parents=True, exist_ok=True)
    paths["notebook"].write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    paths["metadata"].write_text(
        json.dumps(build_metadata(), indent=2) + "\n",
        encoding="utf-8",
    )
    paths["readme"].write_text(
        "# ARC2 Koushik V1 Uncovered Tail\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `candidate_arc2_koushik_v1_astra_expert`\n"
        "- Trigger: output has no primary-pass candidate\n"
        f"- Tail cap: {MAX_TAIL_TASKS} tasks\n"
        "- Tail seeds: train=31, LoRA=211, eval=47, score=31047\n"
        "- Remote model path: resolved from Kaggle input mounts\n"
        f"- Visible-dev tail universe: {','.join(sorted(DEV_TAIL_UNIVERSE))}\n"
        "- Visible-dev tail errors fail loudly; scoring reruns remain fail-open\n"
        "- Selection: tail top-2 only for zero-candidate outputs\n"
        "- Existing attempts never change\n"
        "- Promotion status: shadow only\n"
        "- Push/dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "promotion_status": "shadow_only",
        "control": {
            "candidate": str(CONTROL_DIR),
            "kernel": "intoxicatinglips/arc2-koushik-v1-astra-expert",
            "notebook_sha256": CONTROL_SHA256,
        },
        "treatment": {
            "name": "uncovered_output_tail_pass",
            "trigger": "zero_primary_candidate_output",
            "max_tail_tasks": MAX_TAIL_TASKS,
            "minimum_remaining_seconds": 1800,
            "tail_seeds": TAIL_SEEDS,
            "visible_dev_tail_universe": sorted(DEV_TAIL_UNIVERSE),
            "visible_dev_failure": "loud",
            "scoring_rerun_failure": "fail_open",
            "remote_model_resolver": "known_paths_then_recursive_glob",
            "selection": "tail top-2 only for outputs absent from primary",
            "existing_attempts_changed": False,
            "fail_open": True,
            "runtime_verified": False,
            "full_training_runtime_verified": False,
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_after_dev_authorized": False,
        },
        "files": {
            name: {
                "path": str(path),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "bytes": path.stat().st_size,
            }
            for name, path in paths.items()
            if name != "manifest" and path.exists()
        },
    }
    paths["manifest"].write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build(args.output_dir, force=args.force),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
