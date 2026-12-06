"""Generate and audit verified Python programs on a fixed ARC2 panel."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.arc2_code_program_agent import (  # noqa: E402
    candidate_receipt,
    extract_program,
    message_prompt,
)


MODEL = ROOT.parent / "models" / "qwen2_5_coder_7b_instruct"
DEFAULT_PANEL = ROOT / "research" / "arc2_adapter_tail_public16"
DEFAULT_OUTPUT = ROOT / "research" / "ARC2_CODE_AGENT_PILOT_20261102.json"
CONTROL_OUTPUTS = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
    / "full_eval_passA"
)
PILOT_TASKS = (
    "8f3a5a89",
    "31f7f899",
    "332f06d7",
    "800d221b",
)


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _prompt(
    tokenizer: Any,
    task: dict,
    max_prompt_tokens: int,
    *,
    grid_format: str = "digits",
) -> str:
    messages = message_prompt(task, grid_format=grid_format)
    if getattr(tokenizer, "chat_template", None):
        kwargs = {
            "tokenize": False,
            "add_generation_prompt": True,
        }
        try:
            prompt = tokenizer.apply_chat_template(
                messages,
                enable_thinking=False,
                **kwargs,
            )
        except TypeError:
            prompt = tokenizer.apply_chat_template(messages, **kwargs)
    else:
        prompt = (
            f"<|im_start|>system\n{messages[0]['content']}<|im_end|>\n"
            f"<|im_start|>user\n{messages[1]['content']}<|im_end|>\n"
            "<|im_start|>assistant\n"
        )
    token_count = len(tokenizer.encode(prompt))
    if token_count > max_prompt_tokens:
        raise ValueError(
            f"prompt has {token_count} tokens > {max_prompt_tokens}"
        )
    return prompt


def _generate_programs(
    model: Any,
    tokenizer: Any,
    task: dict,
    *,
    samples: int,
    max_prompt_tokens: int,
    max_new_tokens: int,
    grid_format: str,
    temperature: float,
    top_p: float,
    top_k: int,
) -> tuple[list[str | None], list[str], dict[str, Any]]:
    import torch

    prompt = _prompt(
        tokenizer,
        task,
        max_prompt_tokens,
        grid_format=grid_format,
    )
    encoded = tokenizer(prompt, return_tensors="pt")
    encoded = {
        key: value.to(model.device)
        for key, value in encoded.items()
    }
    started = time.time()
    with torch.inference_mode():
        generated = model.generate(
            **encoded,
            max_new_tokens=max_new_tokens,
            do_sample=True,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            num_return_sequences=samples,
            pad_token_id=tokenizer.pad_token_id,
            eos_token_id=tokenizer.eos_token_id,
            use_cache=True,
        )
    prompt_length = encoded["input_ids"].shape[1]
    texts = tokenizer.batch_decode(
        generated[:, prompt_length:],
        skip_special_tokens=True,
    )
    programs = [extract_program(text) for text in texts]
    return programs, texts, {
        "prompt_tokens": int(prompt_length),
        "generated_sequences": int(generated.shape[0]),
        "generated_tokens": int(generated[:, prompt_length:].numel()),
        "elapsed_seconds": time.time() - started,
    }


def _control_pool(panel: dict, tasks: list[str]) -> dict[str, set[tuple]]:
    work = CONTROL_OUTPUTS.parent
    sys.path.insert(0, str(work))
    from arc_decoder import ArcDecoder
    from arc_loader import ArcDataset

    data = ArcDataset.from_file(
        ROOT / "input" / "arc-agi_evaluation_challenges.json"
    )
    data = data.change_keys(tasks, keep_flags=True)
    decoder = ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(str(CONTROL_OUTPUTS))
    keys = set(data.split_multi_replies().keys)
    decoder.decoded_results = {
        key: samples
        for key, samples in decoder.decoded_results.items()
        if key in keys
    }
    return {
        key: {
            (
                tuple(np.asarray(sample["solution"]).shape),
                np.asarray(sample["solution"]).tobytes(),
            )
            for sample in samples.values()
        }
        for key, samples in decoder.decoded_results.items()
    }


def _grid_key(grid: Any) -> tuple:
    value = np.asarray(grid, dtype=int)
    return tuple(value.shape), value.tobytes()


def audit_candidates(
    panel_root: Path,
    records: list[dict[str, Any]],
) -> dict[str, Any]:
    manifest = _load(panel_root / "panel_manifest.json")
    challenges = _load(panel_root / "challenges.json")
    solutions = _load(panel_root / "solutions.json")
    tasks = manifest["tasks"]
    control = _control_pool(manifest, tasks)
    rows = []
    total_outputs = 0
    verified_candidates = 0
    exact_candidates = []
    exact_outside_control = []
    for record in records:
        task_id = record["task_id"]
        task = challenges[task_id]
        for output_index, output in enumerate(record["outputs"]):
            total_outputs += 1
            if output.get("status") != "verified_vote":
                continue
            verified_candidates += 1
            key = f"{task_id}_{output_index}"
            target = np.asarray(solutions[task_id][output_index], dtype=int)
            exact = np.array_equal(
                np.asarray(output["grid"], dtype=int),
                target,
            )
            outside = _grid_key(output["grid"]) not in control.get(key, set())
            if exact:
                exact_candidates.append(key)
                if outside:
                    exact_outside_control.append(key)
            rows.append(
                {
                    "key": key,
                    "shape": list(np.asarray(output["grid"]).shape),
                    "target_shape": list(target.shape),
                    "support": output["support"],
                    "distinct": output["distinct"],
                    "verified_programs": output["verified_programs"],
                    "exact": exact,
                    "outside_control_pool": outside,
                }
            )
    return {
        "tasks": len(records),
        "outputs": total_outputs,
        "verified_candidates": verified_candidates,
        "exact_candidates": sorted(exact_candidates),
        "exact_outside_control_pool": sorted(exact_outside_control),
        "wrong_candidates": sum(not row["exact"] for row in rows),
        "rows": rows,
        "selection_uses_answers_after_generation": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel-root", type=Path, default=DEFAULT_PANEL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--model", type=Path, default=MODEL)
    parser.add_argument("--tasks", default=",".join(PILOT_TASKS))
    parser.add_argument("--samples", type=int, default=4)
    parser.add_argument("--min-support", type=int, default=2)
    parser.add_argument("--max-prompt-tokens", type=int, default=6000)
    parser.add_argument("--max-new-tokens", type=int, default=3072)
    parser.add_argument(
        "--grid-format",
        choices=("digits", "json"),
        default="digits",
    )
    parser.add_argument("--temperature", type=float, default=0.8)
    parser.add_argument("--top-p", type=float, default=0.95)
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--program-timeout", type=float, default=10.0)
    args = parser.parse_args()

    tasks = [
        task.strip()
        for task in args.tasks.split(",")
        if task.strip()
    ]
    if not tasks or len(tasks) != len(set(tasks)):
        raise SystemExit("tasks must be non-empty and unique")
    challenges = _load(args.panel_root.resolve() / "challenges.json")
    missing = sorted(set(tasks) - set(challenges))
    if missing:
        raise SystemExit(f"tasks absent from panel: {missing}")

    os.environ.update(
        {
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "TOKENIZERS_PARALLELISM": "false",
            "OMP_NUM_THREADS": "12",
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
        }
    )
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        args.model.resolve(),
        local_files_only=True,
        trust_remote_code=True,
    )
    model = AutoModelForCausalLM.from_pretrained(
        args.model.resolve(),
        local_files_only=True,
        trust_remote_code=True,
        torch_dtype=torch.bfloat16,
        device_map="cuda",
    )
    model.eval()

    records = []
    started = time.time()
    for task_id in tasks:
        task = challenges[task_id]
        print(
            f"[code-agent] generating {args.samples} programs for {task_id}",
            flush=True,
        )
        programs, texts, generation = _generate_programs(
            model,
            tokenizer,
            task,
            samples=args.samples,
            max_prompt_tokens=args.max_prompt_tokens,
            max_new_tokens=args.max_new_tokens,
            grid_format=args.grid_format,
            temperature=args.temperature,
            top_p=args.top_p,
            top_k=args.top_k,
        )
        receipt = candidate_receipt(
            task_id,
            task,
            programs,
            timeout_seconds=args.program_timeout,
            min_support=args.min_support,
        )
        receipt["generation"] = generation
        receipt["raw_outputs"] = texts
        records.append(receipt)
        print(
            f"[code-agent] {task_id}: extracted "
            f"{receipt['programs_extracted']}/{args.samples}, verified "
            f"{receipt['verified_programs']}, candidates "
            f"{sum(row['status'] == 'verified_vote' for row in receipt['outputs'])}",
            flush=True,
        )

    report = {
        "schema_version": 1,
        "created_at_utc": time.strftime(
            "%Y-%m-%dT%H:%M:%SZ",
            time.gmtime(),
        ),
        "competition": "arc-prize-2026-arc-agi-2",
        "mechanism": "model-written transform programs, demonstration-verified",
        "model": str(args.model.resolve()),
        "panel": str(args.panel_root.resolve() / "panel_manifest.json"),
        "tasks": tasks,
        "settings": {
            "samples": args.samples,
            "min_support": args.min_support,
            "max_prompt_tokens": args.max_prompt_tokens,
            "max_new_tokens": args.max_new_tokens,
            "grid_format": args.grid_format,
            "temperature": args.temperature,
            "top_p": args.top_p,
            "top_k": args.top_k,
            "program_timeout_seconds": args.program_timeout,
        },
        "records": records,
        "elapsed_wall_seconds": time.time() - started,
        "claim_boundary": (
            "Generation uses demonstrations and test inputs only. Solutions "
            "are opened after every candidate is frozen."
        ),
    }
    report["audit"] = audit_candidates(
        args.panel_root.resolve(),
        records,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["audit"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
