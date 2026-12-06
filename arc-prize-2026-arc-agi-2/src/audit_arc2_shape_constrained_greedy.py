"""Shape-constrained greedy generation for ARC2 identity-shape misses.

The prior TTT greedy audit established a zero-exact control on the same tasks.
This audit changes only the decoder grammar: when every demonstration preserves
input shape, generated rows and the number of rows are forced to the test-input
shape. It is a CPU-planned, GPU-run local experiment and never calls Kaggle.
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from src.arc2_shape_constraint import (  # noqa: E402
    allowed_shape_token_ids,
    constrained_output_length,
    strict_identity_shape,
)
from src.audit_arc2_greedy_fallback import (  # noqa: E402
    CONTROL_NOTEBOOK,
    DEFAULT_INPUT,
    DEFAULT_MODEL,
    _load_solver_module,
    _model_setup,
    _score_solution,
    _train_args,
    _train_model,
    group_generated_candidates,
    kgmon_score,
    prepare_runtime_modules,
    rank_generated_candidates,
)


DEFAULT_WORK = ROOT / "research" / "arc2_shape_constrained_greedy"
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC2_SHAPE_CONSTRAINED_GREEDY_20261101.json"
)
TTT_CONTROL = (
    ROOT / "research" / "ARC2_FALLBACK_GREEDY_TTT_AUDIT_20261031.json"
)
DEFAULT_TASKS = (
    "13e47133",
    "271d71e2",
    "446ef5d2",
    "6e4f6532",
)


def _left_pad(tokenizer, prompts: list[str]):
    import torch

    sequences = [tokenizer.encode(prompt) for prompt in prompts]
    max_length = max(map(len, sequences))
    rows = []
    masks = []
    for sequence in sequences:
        padding = max_length - len(sequence)
        rows.append([13] * padding + sequence)
        masks.append([0] * padding + [1] * len(sequence))
    return (
        torch.tensor(rows, dtype=torch.long),
        torch.tensor(masks, dtype=torch.long),
        max_length,
    )


def _generate_batch(
    *,
    solver: ModuleType,
    model,
    tokenizer,
    formatter,
    prompts: list[str],
    shapes: list[tuple[int, int]],
):
    if len(prompts) != len(shapes):
        raise ValueError("prompt and shape counts differ")
    input_ids, attention_mask, prompt_length = _left_pad(tokenizer, prompts)
    input_ids = input_ids.to(model.device)
    attention_mask = attention_mask.to(model.device)

    def allowed_tokens(batch_id: int, sequence) -> list[int]:
        output_index = int(sequence.shape[-1] - prompt_length)
        return sorted(allowed_shape_token_ids(shapes[batch_id], output_index))

    max_new_tokens = max(map(constrained_output_length, shapes))
    with solver.torch.inference_mode():
        generated = model.generate(
            input_ids=input_ids,
            attention_mask=attention_mask,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            num_beams=1,
            use_cache=True,
            eos_token_id=solver.EOS_ID,
            pad_token_id=solver.PAD_ID,
            prefix_allowed_tokens_fn=allowed_tokens,
        )
    suffixes = generated[:, prompt_length:].detach().cpu().tolist()
    arrays = [formatter.convert_tokens_to_array(tokens) for tokens in suffixes]
    return [
        (
            array
            if array is not None and tuple(array.shape) == tuple(shape)
            else None
        )
        for array, shape in zip(arrays, shapes, strict=True)
    ]


def _control_exact(output_key: str, control: dict) -> bool:
    task = output_key.rsplit("_", 1)[0]
    result = control.get("results", {}).get(task, {})
    return output_key in result.get("evaluation", {}).get("solved", [])


def _control_has_shape(
    output_key: str,
    shape: tuple[int, int],
    control: dict,
) -> bool:
    task = output_key.rsplit("_", 1)[0]
    result = control.get("results", {}).get(task, {})
    output = result.get("outputs", {}).get(output_key, {})
    return any(
        tuple(np.shape(candidate["solution"])) == tuple(shape)
        for candidate in output.get("all_candidates", [])
    )


def run_audit(args: argparse.Namespace) -> dict[str, Any]:
    prepare_runtime_modules(
        notebook_path=CONTROL_NOTEBOOK,
        work_dir=args.work_dir,
    )
    os.environ.update(
        {
            "CUDA_VISIBLE_DEVICES": "0",
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "UNSLOTH_DISABLE_STATISTICS": "1",
            "OMP_NUM_THREADS": str(args.omp_threads),
            "PYTHONHASHSEED": "0",
        }
    )
    solver = _load_solver_module(args.work_dir)
    solver.torch.set_default_device("cpu")
    tasks = [
        item.strip() for item in args.tasks.split(",") if item.strip()
    ]
    challenges = json.loads(
        (args.input_dir / "arc-agi_evaluation_challenges.json").read_text()
    )
    solutions = json.loads(
        (args.input_dir / "arc-agi_evaluation_solutions.json").read_text()
    )
    control = json.loads(args.control_report.read_text())
    unknown = sorted(set(tasks) - set(challenges))
    if unknown:
        raise SystemExit(f"unknown tasks: {unknown}")

    model, tokenizer, default_weights = _model_setup(
        solver,
        args.model_dir,
        args.max_sequence_length,
    )
    formatter = solver.QwenFormatter(tokenizer=tokenizer)
    max_output_tokens = formatter.max_new_tokens()
    report: dict[str, Any] = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "experiment_id": "ARC2_SHAPE_CONSTRAINED_GREEDY",
        "tasks": tasks,
        "seeds": {
            "ttt": args.seed,
            "train_aug": args.train_aug_seed,
            "eval_aug": args.eval_aug_seed,
        },
        "control_report": str(args.control_report),
        "results": {},
        "exact_matches": [],
        "claim_boundary": (
            "Local public-evaluation diagnostic only. Control is the exact "
            "same TTT greedy configuration from the prior zero-exact audit."
        ),
        "kaggle_action_authorized": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    overall_start = time.time()
    arc_dataset = solver.ArcDataset.from_file(
        args.input_dir / "arc-agi_evaluation_challenges.json"
    )

    for task_index, task in enumerate(tasks, start=1):
        if time.time() - overall_start > args.minutes * 60:
            report["stopped_at_minutes"] = args.minutes
            break
        if not any(
            strict_identity_shape(
                pair_list,
                test_input["input"],
            )
            is not None
            for pair_list, test_input in [
                (challenges[task]["train"], item)
                for item in challenges[task]["test"]
            ]
        ):
            report["results"][task] = {"skipped": "no_identity_shape"}
            continue

        task_start = time.time()
        puzzle_dataset = arc_dataset.change_keys([task])
        model, stats = _train_model(
            solver=solver,
            model=model,
            tokenizer=tokenizer,
            puzzle_dataset=puzzle_dataset,
            formatter=formatter,
            default_weights=default_weights,
            train_args=_train_args(solver),
            seed=args.seed,
            train_aug_seed=args.train_aug_seed,
            max_sequence_length=args.max_sequence_length,
        )
        puzzle_outputs = puzzle_dataset.split_multi_replies()
        eval_dataset = puzzle_outputs.augment(
            n=1,
            seed=args.eval_aug_seed,
        )
        eval_dataset = eval_dataset.cut_to_len(
            formatter=formatter,
            name="input",
            max_len=args.max_sequence_length - max_output_tokens,
        )
        subkeys_by_output = defaultdict(list)
        for subkey in sorted(eval_dataset.keys):
            subkeys_by_output[subkey.split(".")[0]].append(subkey)

        task_results = {}
        for output_key, subkeys in sorted(subkeys_by_output.items()):
            _, test_id = output_key.rsplit("_", 1)
            expected_shape = strict_identity_shape(
                challenges[task]["train"],
                challenges[task]["test"][int(test_id)]["input"],
            )
            if expected_shape is None:
                task_results[output_key] = {
                    "skipped": "no_identity_shape"
                }
                continue
            if _control_has_shape(output_key, expected_shape, control):
                task_results[output_key] = {
                    "skipped": "control_already_has_target_shape"
                }
                continue
            generated = []
            for start in range(0, len(subkeys), args.batch_size):
                batch_subkeys = subkeys[start : start + args.batch_size]
                prompts = [
                    eval_dataset.get(subkey, formatter)["input"]
                    for subkey in batch_subkeys
                ]
                shapes = [
                    tuple(
                        map(
                            int,
                            np.shape(
                                eval_dataset.queries[subkey]["test"][0][
                                    "input"
                                ]
                            ),
                        )
                    )
                    for subkey in batch_subkeys
                ]
                arrays = _generate_batch(
                    solver=solver,
                    model=model,
                    tokenizer=tokenizer,
                    formatter=formatter,
                    prompts=prompts,
                    shapes=shapes,
                )
                for subkey, shape, array in zip(
                    batch_subkeys,
                    shapes,
                    arrays,
                    strict=True,
                ):
                    if array is None:
                        continue
                    solution = puzzle_outputs.invert_mod(
                        array,
                        subkey,
                        inv_perm=True,
                    )
                    if tuple(np.shape(solution)) != tuple(expected_shape):
                        continue
                    scores = _score_solution(
                        solver=solver,
                        model=model,
                        tokenizer=tokenizer,
                        formatter=formatter,
                        puzzle_dataset=puzzle_outputs,
                        output_key=output_key,
                        solution=solution,
                        max_sequence_length=args.max_sequence_length,
                        max_new_tokens=constrained_output_length(
                            shape
                        ),
                    )
                    generated.append(
                        {
                            "solution": solution.tolist(),
                            "source_view": subkey,
                            "beam_score": 0.0,
                            "score_aug": scores,
                        }
                    )
            ranked = rank_generated_candidates(
                group_generated_candidates(generated),
                score_getter=kgmon_score,
            )
            exact = [
                item
                for item in ranked
                if np.array_equal(
                    np.asarray(item["solution"]),
                    np.asarray(solutions[task][int(test_id)]),
                )
            ]
            if exact:
                report["exact_matches"].append(output_key)
            task_results[output_key] = {
                "expected_shape": list(expected_shape),
                "generated_candidates": len(ranked),
                "control_exact": _control_exact(output_key, control),
                "exact_candidates": len(exact),
                "top_two": ranked[:2],
            }
        report["results"][task] = {
            "runtime_seconds": time.time() - task_start,
            "training": str(stats),
            "outputs": task_results,
        }
        report["exact_matches"] = sorted(
            set(report["exact_matches"])
        )
        args.output.write_text(
            json.dumps(report, indent=2) + "\n",
            encoding="utf-8",
        )
        print(
            f"[{task_index}/{len(tasks)}] {task} "
            f"runtime={time.time() - task_start:.1f}s "
            f"exact={report['exact_matches']}",
            flush=True,
        )
        del eval_dataset, puzzle_outputs
        gc.collect()
        solver.torch.cuda.empty_cache()

    control_exact = {
        output_key
        for task in report["results"]
        for output_key in (
            f"{task}_{index}"
            for index in range(len(solutions[task]))
        )
        if _control_exact(output_key, control)
    }
    gained = sorted(set(report["exact_matches"]) - control_exact)
    lost = sorted(control_exact - set(report["exact_matches"]))
    report["control_exact"] = sorted(control_exact)
    report["gained"] = gained
    report["lost"] = lost
    report["elapsed_seconds"] = time.time() - overall_start
    report["decision"] = (
        "advance_shape_constrained_greedy"
        if gained and not lost
        else "kill_shape_constrained_greedy"
    )
    args.output.write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tasks", default=",".join(DEFAULT_TASKS))
    parser.add_argument("--minutes", type=int, default=45)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--train-aug-seed", type=int, default=1)
    parser.add_argument("--eval-aug-seed", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--omp-threads", type=int, default=12)
    parser.add_argument("--max-sequence-length", type=int, default=8192)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--work-dir", type=Path, default=DEFAULT_WORK)
    parser.add_argument(
        "--control-report",
        type=Path,
        default=TTT_CONTROL,
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    for name in (
        "model_dir",
        "input_dir",
        "work_dir",
        "control_report",
        "output",
    ):
        setattr(args, name, getattr(args, name).expanduser().resolve())
    report = run_audit(args)
    print(
        json.dumps(
            {
                "exact_matches": report["exact_matches"],
                "gained": report["gained"],
                "lost": report["lost"],
                "decision": report["decision"],
                "elapsed_seconds": report["elapsed_seconds"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
