"""Score primitive actions by the first constrained action token."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.benchmark_arc3_qwen_planner import (
    DEFAULT_EVENTS,
    DEFAULT_MODEL,
    PRIMITIVE_ORDER,
    load_cases,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_QWEN_ACTION_CONFIDENCE.json"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events-dir", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--adapter-dir", type=Path)
    parser.add_argument("--load-in-4bit", action="store_true")
    parser.add_argument("--game", action="append", default=[])
    parser.add_argument("--per-game", type=int, default=100)
    parser.add_argument("--seed", type=int, default=20261032)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    import torch
    from peft import PeftModel
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        BitsAndBytesConfig,
    )

    cases = load_cases(
        args.events_dir,
        per_game=args.per_game,
        seed=args.seed,
        games=set(args.game) or None,
    )
    tokenizer = AutoTokenizer.from_pretrained(
        args.model_dir, local_files_only=True
    )
    tokenizer.padding_side = "left"
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    if args.load_in_4bit:
        quantization = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16,
            bnb_4bit_use_double_quant=True,
        )
        model = AutoModelForCausalLM.from_pretrained(
            args.model_dir,
            local_files_only=True,
            quantization_config=quantization,
            device_map={"": 0},
            low_cpu_mem_usage=True,
        )
    else:
        model = AutoModelForCausalLM.from_pretrained(
            args.model_dir,
            local_files_only=True,
            torch_dtype=torch.bfloat16,
            low_cpu_mem_usage=True,
        )
        if args.adapter_dir is not None:
            model = PeftModel.from_pretrained(
                model, args.adapter_dir, is_trainable=False
            )
        model.to("cuda")
    model.eval()
    action_token_ids = [
        tokenizer.encode(action, add_special_tokens=False)[0]
        for action in PRIMITIVE_ORDER
    ]
    rows = []
    for offset in range(0, len(cases), args.batch_size):
        batch = cases[offset : offset + args.batch_size]
        prompts = [
            tokenizer.apply_chat_template(
                [
                    {
                        "role": "system",
                        "content": (
                            "You are a concise ARC-AGI-3 action planner. "
                            "Return only the requested JSON object."
                        ),
                    },
                    {"role": "user", "content": case.prompt},
                ],
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=False,
            )
            + '{"action":"'
            for case in batch
        ]
        inputs = tokenizer(
            prompts,
            padding=True,
            truncation=True,
            max_length=8192,
            return_tensors="pt",
        ).to("cuda")
        with torch.inference_mode():
            logits = model(**inputs).logits[:, -1, :].float()
        selected = logits[:, action_token_ids]
        probabilities = torch.softmax(selected, dim=-1)
        top_two = probabilities.topk(min(2, probabilities.shape[1]), dim=-1)
        for index, case in enumerate(batch):
            order = probabilities[index].argsort(descending=True).tolist()
            prediction = PRIMITIVE_ORDER[order[0]]
            rows.append(
                {
                    "game": case.game,
                    "event_index": case.event_index,
                    "level": case.level,
                    "target": case.target_action,
                    "repeat_last": case.repeat_last,
                    "prediction": prediction,
                    "probability": float(probabilities[index, order[0]]),
                    "margin": float(
                        probabilities[index, order[0]]
                        - probabilities[index, order[1]]
                    ),
                    "ranking": [
                        {
                            "action": PRIMITIVE_ORDER[position],
                            "probability": float(probabilities[index, position]),
                        }
                        for position in order
                    ],
                }
            )
        print(
            f"score progress {min(offset + args.batch_size, len(cases))}/{len(cases)}",
            flush=True,
        )
    accuracy = sum(row["target"] == row["prediction"] for row in rows) / len(rows)
    report = {
        "schema_version": 1,
        "model": str(args.model_dir),
        "adapter": str(args.adapter_dir) if args.adapter_dir else None,
        "load_in_4bit": args.load_in_4bit,
        "cases": len(rows),
        "accuracy": accuracy,
        "rows": rows,
        "claim_boundary": (
            "Public-trace action confidence calibration only. These scores "
            "are not calibrated hidden-game completion probabilities."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"output": str(args.output), "cases": len(rows), "accuracy": accuracy}))


if __name__ == "__main__":
    main()
