"""Build a bounded conditional C-pass on top of Koushik+Astra."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = (
    ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_astra_expert"
)
CONTROL_NOTEBOOK = (
    CONTROL_DIR / "candidate_arc2_koushik_v1_astra_expert.ipynb"
)
CONTROL_SHA256 = (
    "57561747776f4ab647b53a741a38fbaf7fbe18a9222012e05fdc925126272afd"
)
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_conditional_c"
)
NOTEBOOK_NAME = "candidate_arc2_koushik_v1_conditional_c.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-koushik-v1-conditional-c"
KERNEL_TITLE = "ARC2 Koushik V1 Conditional C"
DECODER_CELL = 3
SOLVER_CELL = 4
STARTER_CELL = 5
RUN_CELL = 6
FINALIZER_CELL = 10
MAX_TAIL_TASKS = 32
TAIL_QUANTILE = 0.4


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _replace_once(text: str, old: str, new: str, label: str) -> str:
    if text.count(old) != 1:
        raise RuntimeError(f"cannot locate {label}")
    return text.replace(old, new, 1)


def _decoder_source(original: str) -> str:
    original = _replace_once(
        original,
        (
            "        for key in os.listdir(store):\n"
            "            with bz2.BZ2File(os.path.join(store, key)) as f:\n"
            "                outputs = pickle.load(f)\n"
        ),
        (
            "        for key in os.listdir(store):\n"
            "            try:\n"
            "                with bz2.BZ2File(os.path.join(store, key)) as f:\n"
            "                    outputs = pickle.load(f)\n"
            "            except Exception as exc:\n"
            "                print(f'*** skipping unreadable result file {key}: {exc!r}')\n"
            "                continue\n"
        ),
        "decoder result loading",
    )
    original = _replace_once(
        original,
        (
            "def score_kgmon(guesses):\n"
            "    return score_sum(guesses, getter_kgmon)\n"
        ),
        (
            "def score_kgmon(guesses):\n"
            "    return score_sum(guesses, getter_kgmon)\n"
            "\n"
            "\n"
            "def ranked_kgmon_with_support(guesses):\n"
            "    grouped = {}\n"
            "    for guess in guesses.values():\n"
            "        key = hashable(guess['solution'])\n"
            "        grouped.setdefault(key, {'solution': guess['solution'], 'guesses': []})['guesses'].append(guess)\n"
            "    ranked = [\n"
            "        (getter_kgmon(group['guesses']), len(group['guesses']), group['solution'])\n"
            "        for group in grouped.values()\n"
            "    ]\n"
            "    ranked.sort(key=lambda item: (-float(item[0]), tuple(map(tuple, item[2]))))\n"
            "    return ranked\n"
            "\n"
            "\n"
            "def ranked_kgmon(guesses):\n"
            "    return [\n"
            "        (score, solution)\n"
            "        for score, support, solution in ranked_kgmon_with_support(guesses)\n"
            "    ]\n"
            "\n"
            "\n"
            "def select_low_support_tail_tasks(decoded_results, all_tasks, quantile=0.4, max_support=3, max_tasks=32):\n"
            "    details = {}\n"
            "    for output_key, samples in decoded_results.items():\n"
            "        primary_samples = {\n"
            "            sample_id: sample\n"
            "            for sample_id, sample in samples.items()\n"
            "            if '.p3' not in sample_id.split('.out', 1)[0]\n"
            "        }\n"
            "        if not primary_samples:\n"
            "            continue\n"
            "        score, support, solution = ranked_kgmon_with_support(primary_samples)[0]\n"
            "        details[output_key] = (float(score), int(support))\n"
            "    threshold = (\n"
            "        float(np.quantile([score for score, support in details.values()], quantile))\n"
            "        if details else float('-inf')\n"
            "    )\n"
            "    covered_tasks = {output_key.rsplit('_', 1)[0] for output_key in details}\n"
            "    task_scores = {}\n"
            "    for output_key, (score, support) in details.items():\n"
            "        if support > max_support:\n"
            "            continue\n"
            "        task = output_key.rsplit('_', 1)[0]\n"
            "        task_scores[task] = min(task_scores.get(task, float('inf')), score)\n"
            "    for task in all_tasks:\n"
            "        if task not in covered_tasks:\n"
            "            task_scores[task] = float('-inf')\n"
            "    ranked = sorted(\n"
            "        ((score, task) for task, score in task_scores.items() if score <= threshold),\n"
            "        key=lambda item: (item[0], item[1]),\n"
            "    )\n"
            "    return {\n"
            "        'tasks': [task for _, task in ranked[:max_tasks]],\n"
            "        'threshold': threshold,\n"
            "        'output_count': len(details),\n"
            "        'task_scores': task_scores,\n"
            "    }\n"
        ),
        "kgmon anchor",
    )
    method_anchor = (
        "    def run_selection_algo(self, selection_algorithm=score_kgmon):\n"
        "        return {bk: selection_algorithm({k: g for k, g in v.items()}) for bk, v in self.decoded_results.items()}\n"
    )
    gated_method = method_anchor + r'''

    def run_gated_pass_selection_algo(self, quantile=0.4):
        """Switch whole top-2 only when a low-confidence tail pass is stronger."""
        primary = {}
        secondary = {}
        for output_key, samples in self.decoded_results.items():
            primary_samples = {}
            secondary_samples = {}
            for sample_id, sample in samples.items():
                stem = sample_id.split(".out", 1)[0]
                if ".p3" in stem:
                    secondary_samples[sample_id] = sample
                else:
                    primary_samples[sample_id] = sample
            if primary_samples:
                primary[output_key] = primary_samples
            if secondary_samples:
                secondary[output_key] = secondary_samples

        primary_ranked = {
            key: ranked_kgmon_with_support(samples)
            for key, samples in primary.items()
        }
        secondary_ranked = {
            key: ranked_kgmon_with_support(samples)
            for key, samples in secondary.items()
        }
        confidences = [
            ranked[0][0]
            for ranked in primary_ranked.values()
            if ranked
        ]
        threshold = (
            float(np.quantile(confidences, quantile))
            if confidences
            else float("-inf")
        )
        selected = {}
        for output_key in sorted(set(primary_ranked) | set(secondary_ranked)):
            base = primary_ranked.get(output_key, [])
            alternate = secondary_ranked.get(output_key, [])
            use_alternate = bool(
                alternate
                and (
                    not base
                    or (
                        base[0][0] <= threshold
                        and base[0][1] <= 3
                        and alternate[0][0] > base[0][0]
                    )
                )
            )
            chosen = alternate if use_alternate else base
            fallback = base if use_alternate else alternate
            grids = [
                solution
                for _, _, solution in chosen[:self.n_guesses]
            ]
            if len(grids) < self.n_guesses:
                for _, _, solution in fallback:
                    if any(np.array_equal(solution, existing) for existing in grids):
                        continue
                    grids.append(solution)
                    if len(grids) == self.n_guesses:
                        break
            selected[output_key] = grids
        return selected
'''
    return _replace_once(
        original,
        method_anchor,
        gated_method,
        "selection method anchor",
    )


def _solver_source(original: str) -> str:
    original = _replace_once(
        original,
        "import os\n",
        "import os\nimport zlib\n",
        "solver os import",
    )
    original = _replace_once(
        original,
        "def worker(rank, queue, end_time):\n",
        (
            "def worker(rank, queue, end_time):\n"
            "    pass_train_seed = int(os.environ.get('ARC_TRAIN_SEED', '1'))\n"
            "    pass_lora_seed = int(os.environ.get('ARC_LORA_SEED', '42'))\n"
            "    pass_eval_seed = int(os.environ.get('ARC_EVAL_SEED', '2'))\n"
            "    pass_output_suffix = os.environ.get('ARC_OUTPUT_SUFFIX', '')\n"
            "    pass_score_seed = os.environ.get('ARC_SCORE_SEED', '')\n"
        ),
        "worker anchor",
    )
    original = _replace_once(
        original,
        "        random_state=42,\n",
        "        random_state=pass_lora_seed,\n",
        "LoRA random state",
    )
    original = _replace_once(
        original,
        "        seed=42,\n",
        "        seed=pass_lora_seed,\n",
        "trainer seed",
    )
    original = _replace_once(
        original,
        "        train_ds = puzzle_ds.augment(n=16, shfl_keys=True, seed=1)\n",
        "        train_ds = puzzle_ds.augment(n=16, shfl_keys=True, seed=pass_train_seed)\n",
        "training augmentation seed",
    )
    original = _replace_once(
        original,
        "        eval_ds = puzzle_ds_multi.augment(n=2, seed=2)\n",
        "        eval_ds = puzzle_ds_multi.augment(n=2, seed=pass_eval_seed)\n",
        "evaluation augmentation seed",
    )
    original = _replace_once(
        original,
        "                            aug_dataset = aug_dataset.augment(seed=hash(bk) % 1024**2)\n",
        (
            "                            if pass_score_seed:\n"
            "                                score_seed = (zlib.crc32(bk.encode('utf-8')) + int(pass_score_seed)) % (1024**2)\n"
            "                            else:\n"
            "                                score_seed = hash(bk) % 1024**2\n"
            "                            aug_dataset = aug_dataset.augment(seed=score_seed)\n"
        ),
        "score augmentation seed",
    )
    return _replace_once(
        original,
        '                        with bz2.BZ2File(os.path.join(dir_outputs, subkey), "w") as f:\n',
        '                        output_name = subkey + pass_output_suffix\n'
        '                        with bz2.BZ2File(os.path.join(dir_outputs, output_name), "w") as f:\n',
        "output path",
    )


def _starter_source(original: str) -> str:
    old = (
        "    queue = mp.Manager().Queue()\n"
        "\n"
        "    for key in sorted(data.keys()):\n"
        "        if not rerun_mode:\n"
        "            if key not in [\"0934a4d8\", \"36a08778\", \"981571dc\", \"aa4ec2a5\"]:\n"
        "                continue\n"
        "        queue.put(key)\n"
    )
    new = (
        "    queue = mp.Manager().Queue()\n"
        "    tail_tasks = os.environ.get(\"ARC_TAIL_TASKS\", \"\").strip()\n"
        "    if tail_tasks:\n"
        "        with open(tail_tasks) as tail_file:\n"
        "            task_keys = json.load(tail_file)\n"
        "        task_keys = [key for key in task_keys if key in data]\n"
        "    else:\n"
        "        task_keys = sorted(data.keys())\n"
        "        if not rerun_mode:\n"
        "            allowed = {\"0934a4d8\", \"36a08778\", \"981571dc\", \"aa4ec2a5\"}\n"
        "            task_keys = [key for key in task_keys if key in allowed]\n"
        "    for key in task_keys:\n"
        "        queue.put(key)\n"
    )
    return _replace_once(original, old, new, "starter task queue")


def _finalizer_source(original: str) -> str:
    return _replace_once(
        original,
        "submission = data.get_submission(decoder.run_selection_algo())\n",
        (
            "submission = data.get_submission(\n"
            "    decoder.run_gated_pass_selection_algo(quantile="
            + str(TAIL_QUANTILE)
            + ")\n"
            ")\n"
        ),
        "finalizer selection",
    )


def _tail_runtime_source() -> str:
    return f'''import json as _tail_json
import os as _tail_os
import subprocess as _tail_subprocess
import sys as _tail_sys
import time as _tail_time
from pathlib import Path as _TailPath

from arc_decoder import (
    ArcDecoder as _TailDecoder,
    select_low_support_tail_tasks as _tail_select,
)

_TAIL_DISABLE = _tail_os.environ.get("ARC_TAIL_DISABLE", "").strip().lower() in {{"1", "true", "on", "yes"}}
_tail_remaining = float(global_end_time) - _tail_time.time()
_tail_status = {{"enabled": not _TAIL_DISABLE, "remaining_seconds": round(_tail_remaining, 1)}}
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
        if not _tail_mode:
            _tail_local_allowed = {{
                "0934a4d8",
                "36a08778",
                "981571dc",
                "aa4ec2a5",
            }}
            _tail_challenges = {{
                _task: _value
                for _task, _value in _tail_challenges.items()
                if _task in _tail_local_allowed
            }}
        _tail_decoder = _TailDecoder(None, 2)
        _tail_decoder.load_decoded_results("/kaggle/inference_outputs")
        _tail_selection = _tail_select(
            _tail_decoder.decoded_results,
            _tail_challenges,
            quantile={TAIL_QUANTILE},
            max_support=3,
            max_tasks={MAX_TAIL_TASKS},
        )
        _tail_tasks = _tail_selection["tasks"]
        _tail_path = _TailPath("/kaggle/working/arc2_tail_tasks.json")
        _tail_path.write_text(_tail_json.dumps(_tail_tasks))
        _tail_status.update(
            threshold=round(_tail_selection["threshold"], 6),
            tasks=_tail_tasks,
            primary_outputs=_tail_selection["output_count"],
        )
        if _tail_tasks:
            for _rank in range(4):
                _TailPath(f"/kaggle/worker{{_rank}}").unlink(missing_ok=True)
            _tail_env = dict(_tail_os.environ)
            _tail_env.update(
                {{
                    "ARC_TAIL_TASKS": str(_tail_path),
                    "ARC_OUTPUT_SUFFIX": ".p3",
                    "ARC_TRAIN_SEED": "31",
                    "ARC_LORA_SEED": "211",
                    "ARC_EVAL_SEED": "47",
                    "ARC_SCORE_SEED": "31047",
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
    except Exception as _tail_exc:
        _tail_status.update(
            reason=f"{{type(_tail_exc).__name__}}: {{_tail_exc}}",
            tasks=[],
        )
_TailPath("/kaggle/working/arc2_tail_status.json").write_text(
    _tail_json.dumps(_tail_status, indent=2, sort_keys=True) + "\\n"
)
print("ARC2_CONDITIONAL_C_STATUS", _tail_status, flush=True)
'''


def build_notebook() -> dict[str, Any]:
    if _sha(CONTROL_NOTEBOOK) != CONTROL_SHA256:
        raise RuntimeError(f"control hash changed: {_sha(CONTROL_NOTEBOOK)}")
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    cells[DECODER_CELL]["source"] = _lines(
        _decoder_source(_source(cells[DECODER_CELL]))
    )
    cells[SOLVER_CELL]["source"] = _lines(
        _solver_source(_source(cells[SOLVER_CELL]))
    )
    cells[STARTER_CELL]["source"] = _lines(
        _starter_source(_source(cells[STARTER_CELL]))
    )
    finalizer_index = FINALIZER_CELL
    cells[finalizer_index]["source"] = _lines(
        _finalizer_source(_source(cells[finalizer_index]))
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
        raise RuntimeError(f"output already exists: {output_dir}")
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
        "# ARC2 Koushik V1 Conditional C\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `candidate_arc2_koushik_v1_astra_expert`\n"
        "- Tail gate: bottom 40% KGMon confidence\n"
        "- Tail cap: 32 tasks\n"
        "- Tail seeds: train=31, LoRA=211, eval=47\n"
        "- Selection: whole-pass top-2 only; no cross-pass score pooling\n"
        "- Runtime cell dry-run: verified with training subprocess stubbed\n"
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
            "name": "conditional_c_tail_pass",
            "confidence_quantile": TAIL_QUANTILE,
            "max_tail_tasks": MAX_TAIL_TASKS,
            "minimum_remaining_seconds": 1800,
            "maximum_top1_support": 3,
            "tail_seeds": {
                "train": 31,
                "lora": 211,
                "eval": 47,
                "score": 31047,
            },
            "selection": "whole stronger pass top-2",
            "cross_pass_score_pooling": False,
            "targeted_evidence": {
                "output": "b5ca7ac4_0",
                "exact_a_truth_in_top2": False,
                "archived_correct_pass_rank": 2,
                "archived_correct_pass_top1_score": -3.698605537414551,
                "exact_a_top1_score": -5.094980835914612,
                "decision": "supports_gate_but_requires_remote_integration"
            },
            "runtime_dry_run_verified": True,
            "full_training_runtime_verified": False,
            "fail_open": True,
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_after_dev_authorized": False,
        },
        "files": {
            name: {
                "path": str(path),
                "sha256": _sha(path),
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
