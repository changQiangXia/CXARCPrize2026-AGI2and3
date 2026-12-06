"""Measure greedy candidates for ARC2 outputs with no neural candidates.

The production ARC2 selector can leave one or both attempts empty.  Exact-match
pass@2 is monotone in unused slots: filling a vacant slot cannot damage an
existing answer.  This script tests whether deterministic greedy decoding can
turn those vacant slots into exact grids.

The experiment uses only task demonstrations and test inputs for decoding.
Evaluation solutions are read after generation for grading.  It never calls the
Kaggle API and never submits anything.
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
from typing import Any, Iterable

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
CONTROL_NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_exact"
    / "candidate_arc2_koushik_v1_exact.ipynb"
)
DEFAULT_MODEL = ROOT / "models" / "qwen3_4b_grids15_sft139"
DEFAULT_INPUT = ROOT / "input"
DEFAULT_WORK = ROOT / "research" / "local_fallback_greedy"
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC2_FALLBACK_GREEDY_ZEROSHOT_AUDIT_20261030.json"
)
DEFAULT_TASKS = (
    "13e47133",
    "271d71e2",
    "291dc1e1",
    "446ef5d2",
    "5dbc8537",
    "6e4f6532",
)


def _cell_source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def embedded_modules(notebook_path: Path) -> dict[str, str]:
    notebook = json.loads(notebook_path.read_text())
    modules = {}
    for cell in notebook["cells"]:
        text = _cell_source(cell)
        if not text.startswith("%%writefile "):
            continue
        header, _, body = text.partition("\n")
        modules[header.split(maxsplit=1)[1].strip()] = body
    return modules


def prepare_runtime_modules(
    *,
    notebook_path: Path,
    work_dir: Path,
) -> None:
    modules = embedded_modules(notebook_path)
    required = {"arc_loader.py", "arc_solver.py"}
    missing = required - set(modules)
    if missing:
        raise RuntimeError(f"missing notebook modules: {sorted(missing)}")
    work_dir.mkdir(parents=True, exist_ok=True)
    for name in required:
        (work_dir / name).write_text(modules[name], encoding="utf-8")


def grid_key(grid: list[list[int]]) -> tuple[tuple[int, ...], ...]:
    return tuple(tuple(int(value) for value in row) for row in grid)


def group_generated_candidates(
    generated: Iterable[dict[str, Any]],
) -> list[dict[str, Any]]:
    grouped: dict[tuple[tuple[int, ...], ...], dict[str, Any]] = {}
    for item in generated:
        key = grid_key(item["solution"])
        entry = grouped.setdefault(
            key,
            {
                "solution": item["solution"],
                "samples": [],
                "source_views": [],
            },
        )
        entry["samples"].append(
            {
                "beam_score": float(item.get("beam_score", 0.0)),
                "score_aug": [
                    float(score) for score in item["score_aug"]
                ],
                "solution": np.asarray(item["solution"]),
            }
        )
        entry["source_views"].append(item["source_view"])
    return list(grouped.values())


def rank_generated_candidates(
    grouped: Iterable[dict[str, Any]],
    *,
    score_getter,
) -> list[dict[str, Any]]:
    ranked = []
    for entry in grouped:
        guesses = entry["samples"]
        ranked.append(
            {
                "solution": entry["solution"],
                "support": len(guesses),
                "kgmon": float(score_getter(guesses)),
                "mean_aug_nll": float(
                    np.mean([np.mean(sample["score_aug"]) for sample in guesses])
                ),
                "source_views": entry["source_views"],
            }
        )
    ranked.sort(
        key=lambda item: (
            -item["kgmon"],
            -item["support"],
            grid_key(item["solution"]),
        )
    )
    return ranked


def kgmon_score(samples: list[dict[str, Any]]) -> float:
    return float(
        len(samples)
        - np.mean(
            [
                np.mean(sample["score_aug"])
                for sample in samples
            ]
        )
    )


def fill_only_vacant_attempts(
    attempts: list[list[list[int]]],
    replacements: list[list[list[int]]],
) -> tuple[list[list[list[int]]], list[int]]:
    if len(replacements) != 2:
        raise ValueError("exactly two fallback grids are required")
    result = [np.asarray(grid).copy() for grid in attempts]
    occupied = {grid_key(np.asarray(grid).tolist()) for grid in result}
    removed = []
    for index, current in enumerate(result):
        if grid_key(current.tolist()) not in {grid_key([[0]])}:
            continue
        for candidate in replacements:
            candidate_key = grid_key(candidate)
            if candidate_key in occupied:
                continue
            result[index] = np.asarray(candidate).copy()
            occupied.add(candidate_key)
            removed.append(index)
            break
    return [grid.tolist() for grid in result], removed


def _left_pad_batch(
    tokenizer,
    prompts: list[str],
):
    import torch

    sequences = [tokenizer.encode(prompt) for prompt in prompts]
    max_length = max(len(sequence) for sequence in sequences)
    input_rows = []
    masks = []
    for sequence in sequences:
        padding = max_length - len(sequence)
        input_rows.append([13] * padding + sequence)
        masks.append([0] * padding + [1] * len(sequence))
    return (
        torch.tensor(input_rows, dtype=torch.long),
        torch.tensor(masks, dtype=torch.long),
    )


def _greedy_generate(
    *,
    solver: ModuleType,
    model,
    tokenizer,
    formatter,
    prompts: list[str],
    max_new_tokens: int,
):
    input_ids, attention_mask = _left_pad_batch(tokenizer, prompts)
    input_ids = input_ids.to(model.device)
    attention_mask = attention_mask.to(model.device)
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
        )
    suffix = generated[:, input_ids.shape[1] :].detach().cpu().tolist()
    return [
        formatter.convert_tokens_to_array(tokens)
        for tokens in suffix
    ]


def _score_solution(
    *,
    solver: ModuleType,
    model,
    tokenizer,
    formatter,
    puzzle_dataset,
    output_key: str,
    solution: np.ndarray,
    max_sequence_length: int,
    max_new_tokens: int,
) -> list[float]:
    aug_dataset = solver.ArcDataset(
        keys=[output_key],
        queries={output_key: puzzle_dataset.queries.get(output_key)},
        replies={output_key: [solution.tolist()]},
    )
    aug_dataset = aug_dataset.augment(
        seed=hash(output_key) % 1024**2
    )
    aug_dataset = aug_dataset.cut_to_len(
        formatter=formatter,
        name="input",
        max_len=max_sequence_length - max_new_tokens,
    )
    queries = []
    answers = []
    for sample in aug_dataset.as_list(formatter):
        queries.append(sample["input"])
        answers.append(sample["reply"])
    first = solver.calc_scores(queries[:4], answers[:4], tokenizer, model)
    second = solver.calc_scores(queries[4:], answers[4:], tokenizer, model)
    return [float(value) for value in first + second]


def _train_model(
    *,
    solver: ModuleType,
    model,
    tokenizer,
    puzzle_dataset,
    formatter,
    default_weights,
    train_args,
    seed: int,
    train_aug_seed: int,
    max_sequence_length: int,
):
    solver.set_peft_model_state_dict(
        model,
        default_weights.copy(),
        adapter_name="default",
    )
    model = solver.FastLanguageModel.for_training(model)
    train_dataset = puzzle_dataset.augment(
        n=16,
        shfl_keys=True,
        seed=train_aug_seed,
    )
    train_dataset = train_dataset.cut_to_len(
        formatter=formatter,
        name="text",
        max_len=max_sequence_length,
    )
    args = solver.UnslothTrainingArguments(
        **{
            **train_args,
            "seed": seed,
        }
    )
    trainer = solver.UnslothFixedTrainer(
        model=model,
        tokenizer=tokenizer,
        data_collator=solver.QwenDataCollatorForCompletionOnlyLM(
            tokenizer=tokenizer,
            mlm=False,
        ),
        train_dataset=solver.Dataset.from_list(
            train_dataset.as_list(formatter)
        ),
        dataset_text_field="text",
        max_seq_length=max_sequence_length,
        args=args,
    )
    stats = trainer.train()
    model = trainer.accelerator.unwrap_model(
        model,
        keep_fp32_wrapper=False,
    )
    del trainer
    del train_dataset
    gc.collect()
    solver.torch.cuda.empty_cache()
    model = solver.FastLanguageModel.for_inference(model)
    return model, stats


def _load_solver_module(work_dir: Path) -> ModuleType:
    if str(work_dir) not in sys.path:
        sys.path.insert(0, str(work_dir))
    os.chdir(work_dir)
    import arc_solver  # noqa: PLC0415

    return arc_solver


def _model_setup(
    solver: ModuleType,
    model_dir: Path,
    max_sequence_length: int,
):
    peft_params = dict(
        r=256,
        target_modules=[
            "q_proj",
            "k_proj",
            "v_proj",
            "o_proj",
            "gate_proj",
            "up_proj",
            "down_proj",
            "embed_tokens",
            "lm_head",
        ],
        lora_alpha=32,
        lora_dropout=0.0,
        bias="none",
        use_gradient_checkpointing=False,
        random_state=42,
        use_rslora=True,
        loftq_config=None,
    )
    model, tokenizer = solver.FastLanguageModel.from_pretrained(
        model_name=str(model_dir),
        full_finetuning=False,
        load_in_4bit=False,
        local_files_only=True,
        use_gradient_checkpointing=False,
        max_seq_length=max_sequence_length,
    )
    model = solver.FastLanguageModel.get_peft_model(model, **peft_params)
    for _, parameter in model.named_parameters():
        if parameter.dtype == solver.torch.float32:
            parameter.data = parameter.data.to(solver.torch.bfloat16)
    default_weights = solver.get_peft_model_state_dict(
        model,
        adapter_name="default",
    )
    default_weights = {
        key: value.clone().detach()
        for key, value in default_weights.items()
    }
    return model, tokenizer, default_weights


def _train_args(solver: ModuleType) -> dict[str, Any]:
    return dict(
        per_device_eval_batch_size=1,
        per_device_train_batch_size=1,
        gradient_accumulation_steps=1,
        num_train_epochs=1,
        warmup_steps=0,
        warmup_ratio=0.1,
        max_grad_norm=1.0,
        learning_rate=5e-5,
        optim="adamw_torch",
        weight_decay=0.0,
        lr_scheduler_type="cosine",
        seed=42,
        report_to="none",
        save_strategy="no",
        eval_strategy="no",
        logging_strategy="no",
        fp16=False,
        bf16=True,
        fsdp="",
        ddp_find_unused_parameters=False,
        dataloader_num_workers=0,
        gradient_checkpointing=False,
    )


def _evaluate_outputs(
    *,
    tasks: list[str],
    candidates: dict[str, list[dict[str, Any]]],
    solutions: dict[str, list[list[list[int]]]],
) -> dict[str, Any]:
    solved = []
    failed = []
    for task in tasks:
        for index, expected in enumerate(solutions[task]):
            output_key = f"{task}_{index}"
            top_two = candidates.get(output_key, [])[:2]
            if any(
                np.array_equal(np.asarray(item["solution"]), np.asarray(expected))
                for item in top_two
            ):
                solved.append(output_key)
            else:
                failed.append(output_key)
    return {
        "output_count": len(solved) + len(failed),
        "solved": solved,
        "failed": failed,
        "exact_matches": len(solved),
    }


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

    challenges = json.loads(
        (args.input_dir / "arc-agi_evaluation_challenges.json").read_text()
    )
    solutions = json.loads(
        (args.input_dir / "arc-agi_evaluation_solutions.json").read_text()
    )
    tasks = [
        item.strip()
        for item in args.tasks.split(",")
        if item.strip()
    ]
    unknown = sorted(set(tasks) - set(challenges))
    if unknown:
        raise SystemExit(f"unknown tasks: {unknown}")

    model, tokenizer, default_weights = _model_setup(
        solver,
        args.model_dir,
        args.max_sequence_length,
    )
    formatter = solver.QwenFormatter(tokenizer=tokenizer)
    max_new_tokens = formatter.max_new_tokens()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    report: dict[str, Any] = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "hypothesis_id": (
            "H_FALLBACK_GREEDY_TTT"
            if args.ttt
            else "H_FALLBACK_GREEDY_ZEROSHOT"
        ),
        "mode": "ttt" if args.ttt else "zero_shot",
        "tasks": tasks,
        "model_dir": str(args.model_dir.resolve()),
        "seeds": {
            "ttt": args.seed,
            "train_aug": args.train_aug_seed,
            "eval_aug": args.eval_aug_seed,
        },
        "results": {},
        "exact_matches": [],
        "claim_boundary": (
            "Public-evaluation diagnostic only. Solutions grade post-generation "
            "top two and were not available to decoding or candidate ranking."
        ),
        "kaggle_action_authorized": False,
    }
    overall_start = time.time()
    args.output.parent.mkdir(parents=True, exist_ok=True)

    arc_dataset = solver.ArcDataset.from_file(
        args.input_dir / "arc-agi_evaluation_challenges.json"
    )
    for task_index, task in enumerate(tasks, start=1):
        if time.time() - overall_start > args.minutes * 60:
            report["stopped_at_minutes"] = args.minutes
            break
        task_start = time.time()
        puzzle_dataset = arc_dataset.change_keys([task])
        stats = None
        if args.ttt:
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
        else:
            model = solver.FastLanguageModel.for_inference(model)

        puzzle_outputs = puzzle_dataset.split_multi_replies()
        eval_dataset = puzzle_outputs.augment(
            n=1,
            seed=args.eval_aug_seed,
        )
        eval_dataset = eval_dataset.cut_to_len(
            formatter=formatter,
            name="input",
            max_len=args.max_sequence_length - max_new_tokens,
        )
        subkeys_by_output = defaultdict(list)
        for subkey in sorted(eval_dataset.keys):
            output_key = subkey.split(".")[0]
            subkeys_by_output[output_key].append(subkey)

        task_results = {}
        for output_key, subkeys in sorted(subkeys_by_output.items()):
            generated = []
            for start in range(0, len(subkeys), args.greedy_batch_size):
                batch_subkeys = subkeys[start : start + args.greedy_batch_size]
                prompts = [
                    eval_dataset.get(subkey, formatter)["input"]
                    for subkey in batch_subkeys
                ]
                arrays = _greedy_generate(
                    solver=solver,
                    model=model,
                    tokenizer=tokenizer,
                    formatter=formatter,
                    prompts=prompts,
                    max_new_tokens=max_new_tokens,
                )
                for subkey, array in zip(batch_subkeys, arrays):
                    if array is None:
                        continue
                    solution = puzzle_outputs.invert_mod(
                        array,
                        subkey,
                        inv_perm=True,
                    )
                    scores = _score_solution(
                        solver=solver,
                        model=model,
                        tokenizer=tokenizer,
                        formatter=formatter,
                        puzzle_dataset=puzzle_outputs,
                        output_key=output_key,
                        solution=solution,
                        max_sequence_length=args.max_sequence_length,
                        max_new_tokens=max_new_tokens,
                    )
                    generated.append(
                        {
                            "solution": solution.tolist(),
                            "source_view": subkey,
                            "beam_score": 0.0,
                            "score_aug": scores,
                        }
                    )
            grouped = group_generated_candidates(generated)
            ranked = rank_generated_candidates(
                grouped,
                score_getter=kgmon_score,
            )
            task_results[output_key] = {
                "generated_candidates": len(ranked),
                "top_two": ranked[:2],
                "all_candidates": ranked,
            }
        task_solved = _evaluate_outputs(
            tasks=[task],
            candidates={
                key: value["all_candidates"]
                for key, value in task_results.items()
            },
            solutions=solutions,
        )
        task_runtime = time.time() - task_start
        report["results"][task] = {
            "runtime_seconds": task_runtime,
            "training": (
                str(stats)
                if stats is not None
                else None
            ),
            "outputs": task_results,
            "evaluation": task_solved,
        }
        report["exact_matches"].extend(task_solved["solved"])
        report["exact_matches"] = sorted(set(report["exact_matches"]))
        report["completed_tasks"] = task_index
        args.output.write_text(json.dumps(report, indent=2) + "\n")
        print(
            f"[{task_index}/{len(tasks)}] {task} "
            f"runtime={task_runtime:.1f}s "
            f"outputs={len(task_results)} "
            f"exact={task_solved['solved']}",
            flush=True,
        )
        del eval_dataset
        del puzzle_outputs
        gc.collect()
        solver.torch.cuda.empty_cache()

    report["elapsed_seconds"] = time.time() - overall_start
    report["decision"] = (
        "keep_as_vacant_slot_filler"
        if report["exact_matches"]
        else "kill_no_exact_fallback"
    )
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tasks", default=",".join(DEFAULT_TASKS))
    parser.add_argument("--ttt", action="store_true")
    parser.add_argument("--minutes", type=int, default=30)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--train-aug-seed", type=int, default=1)
    parser.add_argument("--eval-aug-seed", type=int, default=2)
    parser.add_argument("--greedy-batch-size", type=int, default=4)
    parser.add_argument("--omp-threads", type=int, default=12)
    parser.add_argument("--max-sequence-length", type=int, default=8192)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--work-dir", type=Path, default=DEFAULT_WORK)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_WORK / "generated_candidates",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    for name in (
        "model_dir",
        "input_dir",
        "work_dir",
        "output_dir",
        "output",
    ):
        setattr(args, name, getattr(args, name).expanduser().resolve())
    if not args.model_dir.joinpath("config.json").exists():
        raise SystemExit(f"missing model config: {args.model_dir / 'config.json'}")
    report = run_audit(args)
    print(
        f"mode={report['mode']} exact={report['exact_matches']} "
        f"decision={report['decision']} "
        f"elapsed={report['elapsed_seconds']:.1f}s"
    )


if __name__ == "__main__":
    main()
