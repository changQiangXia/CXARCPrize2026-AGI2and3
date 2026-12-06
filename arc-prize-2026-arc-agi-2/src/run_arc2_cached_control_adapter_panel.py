"""Run only an adapter arm against a frozen cached control candidate pool."""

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
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(
    0,
    str(ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"),
)

import src.run_arc2_global_meta_sft_panel as panel  # noqa: E402
from src.run_arc2_holdout_sft_panel import (  # noqa: E402
    _diversity_merge,
    _score,
)


CONTROL_OUTPUTS = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
    / "full_eval_passA"
)
CONTROL_TELEMETRY = CONTROL_OUTPUTS.parent / "telemetry.jsonl"
TASK_LOO_SOURCE = ROOT / "src" / "arc2_task_loo_training.py"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _enable_task_loo(work: Path) -> None:
    """Patch a disposable solver copy with task-level LOO adaptation rows."""
    if not TASK_LOO_SOURCE.is_file():
        raise FileNotFoundError(TASK_LOO_SOURCE)
    shutil.copy2(TASK_LOO_SOURCE, work / TASK_LOO_SOURCE.name)
    solver = work / "arc_solver.py"
    text = solver.read_text(encoding="utf-8")
    import_anchor = "from arc_loader import ArcDataset, QwenFormatter\n"
    import_patch = (
        import_anchor
        + "from arc2_task_loo_training import (\n"
        + "    append_task_loo_rows,\n"
        + "    build_task_loo_dataset,\n"
        + ")\n"
    )
    if text.count(import_anchor) != 1:
        raise RuntimeError("arc_solver import anchor not found")
    text = text.replace(import_anchor, import_patch, 1)
    train_anchor = (
        '        train_ds = puzzle_ds.augment('
        'n=plan["n_train_aug"], shfl_keys=True, '
        'seed=plan["train_seed"])\n'
    )
    train_patch = (
        train_anchor
        + '        if (\n'
        + '            os.getenv("ARC_TASK_LOO", "0") == "1"\n'
        + '            and os.getenv("ARC_TASK_LOO_STAGED", "0") != "1"\n'
        + '        ):\n'
        + '            loo_ds = build_task_loo_dataset(\n'
        + '                puzzle_ds,\n'
        + '                n_augment=int(os.getenv(\n'
        + '                    "ARC_TASK_LOO_AUGMENT", "1"\n'
        + '                )),\n'
        + '                seed=plan["train_seed"] + int(os.getenv(\n'
        + '                    "ARC_TASK_LOO_SEED", "73"\n'
        + '                )),\n'
        + '            )\n'
        + '            train_ds = append_task_loo_rows(\n'
        + '                train_ds,\n'
        + '                loo_ds,\n'
        + '            )\n'
    )
    if text.count(train_anchor) != 1:
        raise RuntimeError("arc_solver TTT augmentation anchor not found")
    text = text.replace(train_anchor, train_patch, 1)
    staged_anchor = (
        '            del trainer\n'
        '\n'
        '        model = FastLanguageModel.for_inference(model)\n'
    )
    staged_patch = (
        '            del trainer\n'
        '\n'
        '        if (\n'
        '            os.getenv("ARC_TASK_LOO", "0") == "1"\n'
        '            and os.getenv("ARC_TASK_LOO_STAGED", "0") == "1"\n'
        '        ):\n'
        '            loo_ds = build_task_loo_dataset(\n'
        '                puzzle_ds,\n'
        '                n_augment=int(os.getenv(\n'
        '                    "ARC_TASK_LOO_AUGMENT", "1"\n'
        '                )),\n'
        '                seed=plan["train_seed"] + int(os.getenv(\n'
        '                    "ARC_TASK_LOO_SEED", "73"\n'
        '                )),\n'
        '            )\n'
        '            loo_ds = loo_ds.cut_to_len(\n'
        '                formatter=formatter,\n'
        '                name="text",\n'
        '                max_len=max_seq_length,\n'
        '            )\n'
        '            base_loss_for_route = float(stats.training_loss)\n'
        '            low_lr = float(os.getenv(\n'
        '                "ARC_TASK_LOO_LR", "0.00001"\n'
        '            ))\n'
        '            high_lr = float(os.getenv(\n'
        '                "ARC_TASK_LOO_HIGH_LR", str(low_lr)\n'
        '            ))\n'
        '            loss_split = float(os.getenv(\n'
        '                "ARC_TASK_LOO_LOSS_SPLIT", "inf"\n'
        '            ))\n'
        '            loo_scope = os.getenv(\n'
        '                "ARC_TASK_LOO_SCOPE", "all"\n'
        '            )\n'
        '            if loo_scope not in {\n'
        '                "all", "no_embed_head", "attention", "head_scale"\n'
        '            }:\n'
        '                raise ValueError(\n'
        '                    f"unknown LOO scope: {loo_scope}"\n'
        '                )\n'
        '            head_scale = float(os.getenv(\n'
        '                "ARC_TASK_LOO_HEAD_SCALE", "1.0"\n'
        '            ))\n'
        '            if not 0.0 <= head_scale <= 1.0:\n'
        '                raise ValueError(\n'
        '                    f"invalid LOO head scale: {head_scale}"\n'
        '                )\n'
        '            loo_lr = (\n'
        '                high_lr\n'
        '                if base_loss_for_route >= loss_split\n'
        '                else low_lr\n'
        '            )\n'
        '            loo_args = dict(\n'
        '                train_args,\n'
        '                seed=plan["lora_seed"],\n'
        '                learning_rate=loo_lr,\n'
        '            )\n'
        '            saved_requires_grad = {}\n'
        '            pre_loo_head = {}\n'
        '            if loo_scope == "head_scale":\n'
        '                pre_loo_head = {\n'
        '                    name: value.detach().cpu().clone()\n'
        '                    for name, value in get_peft_model_state_dict(\n'
        '                        model, adapter_name="default"\n'
        '                    ).items()\n'
        '                    if "embed_tokens" in name or "lm_head" in name\n'
        '                }\n'
        '            for name, parameter in model.named_parameters():\n'
        '                if not parameter.requires_grad:\n'
        '                    continue\n'
        '                if loo_scope in {"all", "head_scale"}:\n'
        '                    enabled = True\n'
        '                elif loo_scope == "no_embed_head":\n'
        '                    enabled = (\n'
        '                        "embed_tokens" not in name\n'
        '                        and "lm_head" not in name\n'
        '                    )\n'
        '                else:\n'
        '                    enabled = any(\n'
        '                        marker in name\n'
        '                        for marker in (\n'
        '                            "q_proj", "k_proj", "v_proj", "o_proj"\n'
        '                        )\n'
        '                    )\n'
        '                saved_requires_grad[name] = parameter.requires_grad\n'
        '                parameter.requires_grad = enabled\n'
        '            info["loo_scope"] = loo_scope\n'
        '            info["loo_trainable_tensors"] = sum(\n'
        '                parameter.requires_grad\n'
        '                for parameter in model.parameters()\n'
        '            )\n'
        '            with io.StringIO() as buf, \\\n'
        '                    redirect_stdout(buf), redirect_stderr(buf):\n'
        '                loo_trainer = UnslothFixedTrainer(\n'
        '                    model=model,\n'
        '                    tokenizer=tokenizer,\n'
        '                    data_collator=collator,\n'
        '                    train_dataset=Dataset.from_list(\n'
        '                        loo_ds.as_list(formatter)\n'
        '                    ),\n'
        '                    dataset_text_field="text",\n'
        '                    max_seq_length=max_seq_length,\n'
        '                    args=UnslothTrainingArguments(**loo_args),\n'
        '                )\n'
        '                loo_stats = loo_trainer.train()\n'
        '                model = loo_trainer.accelerator.unwrap_model(\n'
        '                    model,\n'
        '                    keep_fp32_wrapper=False,\n'
        '                )\n'
        '                del loo_trainer\n'
        '            for name, parameter in model.named_parameters():\n'
        '                if name in saved_requires_grad:\n'
        '                    parameter.requires_grad = saved_requires_grad[name]\n'
        '            if loo_scope == "head_scale":\n'
        '                post_loo = get_peft_model_state_dict(\n'
        '                    model, adapter_name="default"\n'
        '                )\n'
        '                mixed_loo = {}\n'
        '                for name, value in post_loo.items():\n'
        '                    if name in pre_loo_head:\n'
        '                        previous = pre_loo_head[name].to(\n'
        '                            device=value.device,\n'
        '                            dtype=value.dtype,\n'
        '                        )\n'
        '                        mixed_loo[name] = previous + head_scale * (\n'
        '                            value - previous\n'
        '                        )\n'
        '                    else:\n'
        '                        mixed_loo[name] = value\n'
        '                set_peft_model_state_dict(\n'
        '                    model,\n'
        '                    mixed_loo,\n'
        '                    adapter_name="default",\n'
        '                )\n'
        '                info["loo_head_scale"] = head_scale\n'
        '            info["loo_steps"] = int(loo_stats.global_step)\n'
        '            info["loo_loss"] = round(\n'
        '                float(loo_stats.training_loss), 5\n'
        '            )\n'
        '            info["loo_lr"] = loo_lr\n'
        '            info["loo_base_loss"] = round(\n'
        '                base_loss_for_route, 5\n'
        '            )\n'
        '\n'
        '        model = FastLanguageModel.for_inference(model)\n'
    )
    if text.count(staged_anchor) != 1:
        raise RuntimeError("arc_solver staged-training anchor not found")
    text = text.replace(staged_anchor, staged_patch, 1)
    solver.write_text(text, encoding="utf-8")
    compile(text, str(solver), "exec")

    scheduler = work / "arc_sched.py"
    scheduler_text = scheduler.read_text(encoding="utf-8")
    tail_anchor = "    def _pick_tail(self, now):\n"
    tail_patch = (
        tail_anchor
        + '        if os.getenv("ARC_TASK_LOO_NO_TAIL", "1") == "1":\n'
        + "            return None\n"
    )
    if scheduler_text.count(tail_anchor) != 1:
        raise RuntimeError("arc_sched tail-pass anchor not found")
    scheduler_text = scheduler_text.replace(tail_anchor, tail_patch, 1)
    scheduler.write_text(scheduler_text, encoding="utf-8")
    compile(scheduler_text, str(scheduler), "exec")


def prepare(
    panel_root: Path,
    run_root: Path,
    *,
    task_loo: bool = False,
) -> dict[str, Any]:
    manifest = _load(panel_root / "panel_manifest.json")
    tasks = manifest["tasks"]
    if run_root.exists() and any(run_root.iterdir()):
        raise SystemExit(f"non-empty run root: {run_root}")
    panel.WORK = run_root / "work"
    panel.TASKS = tuple(tasks)
    prepared = panel.prepare()
    if task_loo:
        _enable_task_loo(run_root / "work")
    return {
        **prepared,
        "panel_root": str(panel_root),
        "challenge_sha256": manifest["challenge_sha256"],
        "task_loo": task_loo,
    }


def run_treatment(
    *,
    panel_root: Path,
    run_root: Path,
    adapter: Path | None,
    minutes: int,
    task_loo: bool = False,
    task_loo_augment: int = 1,
    task_loo_seed: int = 73,
    task_loo_staged: bool = False,
    task_loo_lr: float = 1e-5,
    task_loo_high_lr: float | None = None,
    task_loo_loss_split: float | None = None,
    task_loo_scope: str = "all",
    task_loo_head_scale: float = 1.0,
    workers: int = 1,
) -> dict[str, Any]:
    if workers < 1:
        raise ValueError("workers must be positive")
    if task_loo_augment < 1:
        raise ValueError("task_loo_augment must be positive")
    if task_loo_lr <= 0:
        raise ValueError("task_loo_lr must be positive")
    if task_loo_high_lr is not None and task_loo_high_lr <= 0:
        raise ValueError("task_loo_high_lr must be positive")
    if task_loo_scope not in {
        "all",
        "no_embed_head",
        "attention",
        "head_scale",
    }:
        raise ValueError(f"unknown task_loo_scope: {task_loo_scope}")
    if not 0.0 <= task_loo_head_scale <= 1.0:
        raise ValueError("task_loo_head_scale must be in [0, 1]")
    if not (run_root / "work" / "starter.py").is_file():
        prepare(panel_root, run_root, task_loo=task_loo)
    elif task_loo:
        solver = run_root / "work" / "arc_solver.py"
        if "ARC_TASK_LOO" not in solver.read_text(encoding="utf-8"):
            raise RuntimeError(
                "prepared work directory does not contain task-LOO patch"
            )
    manifest = _load(panel_root / "panel_manifest.json")
    tasks = manifest["tasks"]
    output_dir = run_root / "treatment_outputs"
    output_dir.mkdir(exist_ok=False)
    flags = run_root / "treatment_flags"
    flags.mkdir(exist_ok=False)
    telemetry = run_root / "treatment_telemetry.jsonl"
    env = dict(os.environ)
    env.update(
        {
            "ARC_N_WORKERS": str(workers),
            "ARC_COMMIT_TASKS": ",".join(tasks),
            "ARC_TEST_PATH": str(panel_root / "challenges.json"),
            "ARC_MODEL_PATH": str(ROOT / "models" / "qwen3_4b_grids15_sft139"),
            "ARC_GLOBAL_ADAPTER": str(adapter) if adapter is not None else "",
            "ARC_TASK_LOO": "1" if task_loo else "0",
            "ARC_TASK_LOO_AUGMENT": str(task_loo_augment),
            "ARC_TASK_LOO_SEED": str(task_loo_seed),
            "ARC_TASK_LOO_STAGED": (
                "1" if task_loo_staged else "0"
            ),
            "ARC_TASK_LOO_LR": str(task_loo_lr),
            "ARC_TASK_LOO_HIGH_LR": str(
                task_loo_high_lr
                if task_loo_high_lr is not None
                else task_loo_lr
            ),
            "ARC_TASK_LOO_LOSS_SPLIT": str(
                task_loo_loss_split
                if task_loo_loss_split is not None
                else float("inf")
            ),
            "ARC_TASK_LOO_SCOPE": task_loo_scope,
            "ARC_TASK_LOO_HEAD_SCALE": str(task_loo_head_scale),
            "ARC_TASK_LOO_NO_TAIL": "1",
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
            str(run_root / "work" / "starter.py"),
            "--end-time",
            str(started + minutes * 60),
        ],
        cwd=run_root / "work",
        env=env,
        check=False,
    )
    return {
        "returncode": result.returncode,
        "elapsed_seconds": time.time() - started,
        "candidate_files": sum(path.is_file() for path in output_dir.rglob("*")),
        "telemetry": str(telemetry),
    }


def _decode(
    root: Path,
    panel_root: Path,
    tasks: list[str],
    work_dir: Path,
):
    from arc_loader import ArcDataset

    panel.WORK = work_dir
    panel.TASKS = tuple(tasks)
    data = ArcDataset.from_file(panel_root / "challenges.json")
    data.load_replies(panel_root / "solutions.json")
    data = data.change_keys(tasks, keep_flags=True)
    module = panel._decoder_module()
    decoder = module.ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(str(root))
    keys = set(data.split_multi_replies().keys)
    decoder.decoded_results = {
        key: samples
        for key, samples in decoder.decoded_results.items()
        if key in keys
    }
    selected = decoder.run_selection_algo()
    return decoder, data.get_submission(selected)


def audit(
    panel_root: Path,
    run_root: Path,
    adapter: Path | None,
    control_outputs: Path = CONTROL_OUTPUTS,
    control_telemetry: Path | None = None,
) -> dict[str, Any]:
    manifest = _load(panel_root / "panel_manifest.json")
    tasks = manifest["tasks"]
    solutions = _load(panel_root / "solutions.json")
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, grids in solutions.items()
        for index, grid in enumerate(grids)
    }
    work_dir = run_root / "work"
    control_decoder, control = _decode(
        control_outputs,
        panel_root,
        tasks,
        work_dir,
    )
    treatment_decoder, treatment = _decode(
        run_root / "treatment_outputs",
        panel_root,
        tasks,
        work_dir,
    )
    adapter_primary = panel._decoder_module().ArcDecoder(
        control_decoder.dataset,
        2,
    )
    adapter_primary.decoded_results = {
        key: {
            sample_id: sample
            for sample_id, sample in samples.items()
            if ".p2" not in sample_id.split(".out", 1)[0]
        }
        for key, samples in treatment_decoder.decoded_results.items()
    }
    adapter_primary.decoded_results = {
        key: samples
        for key, samples in adapter_primary.decoded_results.items()
        if samples
    }
    diversity, changes = _diversity_merge(
        control,
        control_decoder,
        adapter_primary,
    )
    control_score, control_solved = _score(control, truth, solutions)
    treatment_score, treatment_solved = _score(treatment, truth, solutions)
    diversity_score, diversity_solved = _score(diversity, truth, solutions)
    telemetry_path = run_root / "treatment_telemetry.jsonl"
    telemetry_rows = (
        [
            json.loads(line)
            for line in telemetry_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if telemetry_path.is_file()
        else []
    )
    treatment_tasks = sorted({row["task"] for row in telemetry_rows})
    timeouts = sorted(
        {row["task"] for row in telemetry_rows if row.get("timed_out")}
    )
    if control_telemetry is None:
        control_telemetry = control_outputs.parent / "telemetry.jsonl"
    control_telemetry_rows = (
        [
            json.loads(line)
            for line in control_telemetry.read_text(
                encoding="utf-8"
            ).splitlines()
            if line.strip()
        ]
        if control_telemetry.is_file()
        else []
    )
    control_tasks = {
        row["task"]
        for row in control_telemetry_rows
        if row.get("task") in set(tasks)
    }

    def valid_submission(submission: dict) -> bool:
        for outputs in submission.values():
            for output in outputs:
                for attempt in ("attempt_1", "attempt_2"):
                    grid = output.get(attempt)
                    if (
                        not isinstance(grid, list)
                        or not grid
                        or not isinstance(grid[0], list)
                        or not 1 <= len(grid) <= 30
                        or not 1 <= len(grid[0]) <= 30
                    ):
                        return False
                    width = len(grid[0])
                    if any(
                        len(row) != width
                        or any(
                            not isinstance(value, int) or not 0 <= value <= 9
                            for value in row
                        )
                        for row in grid
                    ):
                        return False
        return True

    checks = {
        "control_all_tasks": control_tasks == set(tasks),
        "treatment_all_tasks": treatment_tasks == sorted(tasks),
        "no_treatment_timeouts": not timeouts,
        "zero_losses": not (control_solved - diversity_solved),
        "net_new_output": bool(diversity_solved - control_solved),
        "valid_schema": valid_submission(diversity),
        "attempt1_unchanged": all(
            np.array_equal(
                np.asarray(control[task][index]["attempt_1"]),
                np.asarray(diversity[task][index]["attempt_1"]),
            )
            for task in tasks
            for index in range(len(control[task]))
        ),
    }
    return {
        "schema_version": 1,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_CACHED_CONTROL_ADAPTER_PANEL",
        "adapter": str(adapter) if adapter is not None else None,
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
        "confident_novelty_diversity": {
            "score": diversity_score,
            "delta_points": diversity_score - control_score,
            "gained": sorted(diversity_solved - control_solved),
            "lost": sorted(control_solved - diversity_solved),
            "changes": changes,
        },
        "telemetry": {
            "control_tasks": sorted(control_tasks),
            "treatment_tasks": treatment_tasks,
            "timeouts": timeouts,
        },
        "checks": checks,
        "ok": all(checks.values()),
        "decision": (
            "promote_adapter_confirmation"
            if all(checks.values())
            else "reject_or_shadow_only"
        ),
        "claim_boundary": (
            "Task-disjoint public-evaluation confirmation using a frozen "
            "cached control pool and a new adapter treatment run."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel-root", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--adapter", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--control-outputs",
        type=Path,
        default=CONTROL_OUTPUTS,
    )
    parser.add_argument(
        "--control-telemetry",
        type=Path,
        help=(
            "Optional control telemetry JSONL. Defaults to "
            "<control-outputs>/../telemetry.jsonl."
        ),
    )
    parser.add_argument("--minutes", type=int, default=180)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument(
        "--task-loo",
        action="store_true",
        help="Append leave-one-demonstration-out rows to every task TTT.",
    )
    parser.add_argument("--task-loo-augment", type=int, default=1)
    parser.add_argument("--task-loo-seed", type=int, default=73)
    parser.add_argument("--task-loo-staged", action="store_true")
    parser.add_argument("--task-loo-lr", type=float, default=1e-5)
    parser.add_argument("--task-loo-high-lr", type=float)
    parser.add_argument("--task-loo-loss-split", type=float)
    parser.add_argument(
        "--task-loo-scope",
        choices=("all", "no_embed_head", "attention", "head_scale"),
        default="all",
    )
    parser.add_argument("--task-loo-head-scale", type=float, default=1.0)
    parser.add_argument(
        "--stage",
        choices=("prepare", "treatment", "audit", "all"),
        default="all",
    )
    args = parser.parse_args()
    panel_root = args.panel_root.resolve()
    run_root = args.run_root.resolve()
    adapter = args.adapter.resolve() if args.adapter is not None else None
    if (
        adapter is not None
        and not (adapter / "adapter_model.safetensors").is_file()
    ):
        raise SystemExit(f"missing adapter: {adapter}")
    if args.task_loo and adapter is not None:
        raise SystemExit("--task-loo and --adapter are separate experiments")
    if args.stage == "prepare":
        print(json.dumps(
            prepare(
                panel_root,
                run_root,
                task_loo=args.task_loo,
            ),
            indent=2,
            sort_keys=True,
        ))
        return
    if args.stage in ("treatment", "all"):
        print(
            json.dumps(
                run_treatment(
                    panel_root=panel_root,
                    run_root=run_root,
                    adapter=adapter,
                    minutes=args.minutes,
                    task_loo=args.task_loo,
                    task_loo_augment=args.task_loo_augment,
                    task_loo_seed=args.task_loo_seed,
                    task_loo_staged=args.task_loo_staged,
                    task_loo_lr=args.task_loo_lr,
                    task_loo_high_lr=args.task_loo_high_lr,
                    task_loo_loss_split=args.task_loo_loss_split,
                    task_loo_scope=args.task_loo_scope,
                    task_loo_head_scale=args.task_loo_head_scale,
                    workers=args.workers,
                ),
                indent=2,
                sort_keys=True,
            )
        )
    if args.stage in ("audit", "all"):
        report = audit(
            panel_root,
            run_root,
            adapter,
            args.control_outputs.resolve(),
            (
                args.control_telemetry.resolve()
                if args.control_telemetry is not None
                else None
            ),
        )
        args.output.resolve().write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
