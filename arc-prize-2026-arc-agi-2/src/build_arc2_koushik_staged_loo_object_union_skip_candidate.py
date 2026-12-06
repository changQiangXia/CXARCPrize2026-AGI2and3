"""Build the safe staged-LOO Koushik rule-skip candidate."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc2_koushik_task_loo_object_union_skip_candidate import (
    LOO_SOURCE,
    PARENT_DIR,
    PARENT_METADATA,
    PARENT_METADATA_SHA256,
    PARENT_NOTEBOOK,
    PARENT_NOTEBOOK_SHA256,
    _lines,
    _sha,
    _source,
    _writefile_cell,
)


OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_staged_loo_object_union_skip"
)
NOTEBOOK_NAME = (
    "candidate_arc2_koushik_staged_loo_object_union_skip.ipynb"
)
KERNEL_ID = (
    "intoxicatinglips/arc2-koushik-staged-loo-object-union-skip"
)
KERNEL_TITLE = "ARC2 Koushik Staged LOO Object Union Skip"
LOO_LEARNING_RATE = 1e-5
DEV_TASKS = ("31f7f899", "800d221b", "eee78d87")


def _patch_solver(source: str) -> str:
    import_anchor = "from arc_loader import ArcDataset, QwenFormatter\n"
    if source.count(import_anchor) != 1:
        raise RuntimeError("arc_solver import anchor not found")
    source = source.replace(
        import_anchor,
        import_anchor
        + "from arc2_task_loo_training import (\n"
        + "    build_task_loo_dataset,\n"
        + ")\n",
        1,
    )
    anchor = (
        '            del trainer\n'
        '\n'
        '        model = FastLanguageModel.for_inference(model)\n'
    )
    staged = (
        '            del trainer\n'
        '\n'
        '        loo_ds = build_task_loo_dataset(\n'
        '            puzzle_ds,\n'
        '            n_augment=1,\n'
        '            seed=74,\n'
        '        )\n'
        '        loo_ds = loo_ds.cut_to_len(\n'
        '            formatter=formatter,\n'
        '            name="text",\n'
        '            max_len=max_seq_length,\n'
        '        )\n'
        f'        loo_lr = {LOO_LEARNING_RATE!r}\n'
        '        loo_args = dict(\n'
        '            train_args,\n'
        '            learning_rate=loo_lr,\n'
        '            seed=42,\n'
        '        )\n'
        '        with io.StringIO() as loo_buf, \\\n'
        '                redirect_stdout(loo_buf), redirect_stderr(loo_buf):\n'
        '            loo_trainer = UnslothFixedTrainer(\n'
        '                model=model,\n'
        '                tokenizer=tokenizer,\n'
        '                data_collator=collator,\n'
        '                train_dataset=Dataset.from_list(\n'
        '                    loo_ds.as_list(formatter)\n'
        '                ),\n'
        '                dataset_text_field="text",\n'
        '                max_seq_length=max_seq_length,\n'
        '                args=UnslothTrainingArguments(**loo_args),\n'
        '            )\n'
        '            loo_stats = loo_trainer.train()\n'
        '            model = loo_trainer.accelerator.unwrap_model(\n'
        '                model,\n'
        '                keep_fp32_wrapper=False,\n'
        '            )\n'
        '            del loo_trainer\n'
        '        print(\n'
        '            f"[Rank {rank}] staged LOO: "\n'
        '            f"{loo_stats.global_step} steps, "\n'
        '            f"loss {float(loo_stats.training_loss):.5f}"\n'
        '        )\n'
        '\n'
        '        model = FastLanguageModel.for_inference(model)\n'
    )
    if source.count(anchor) != 1:
        raise RuntimeError("arc_solver staged-training anchor not found")
    return source.replace(anchor, staged, 1)


def _patch_starter(source: str) -> str:
    anchor = (
        '            if key not in ['
        '"0934a4d8", "36a08778", "981571dc", "aa4ec2a5"]:\n'
    )
    replacement = (
        '            if key not in ['
        + ", ".join(f'"{task}"' for task in DEV_TASKS)
        + "]:\n"
    )
    if source.count(anchor) != 1:
        raise RuntimeError("starter dev-task anchor not found")
    return source.replace(anchor, replacement, 1)


def build_notebook() -> tuple[dict, dict[str, bool]]:
    if _sha(PARENT_NOTEBOOK) != PARENT_NOTEBOOK_SHA256:
        raise RuntimeError("parent notebook hash changed")
    if _sha(PARENT_METADATA) != PARENT_METADATA_SHA256:
        raise RuntimeError("parent metadata hash changed")
    notebook = copy.deepcopy(
        json.loads(PARENT_NOTEBOOK.read_text(encoding="utf-8"))
    )
    solver_indices = [
        index
        for index, cell in enumerate(notebook["cells"])
        if _source(cell).startswith("%%writefile arc_solver.py\n")
    ]
    if len(solver_indices) != 1:
        raise RuntimeError("arc_solver writefile cell not found")
    solver_index = solver_indices[0]
    solver = notebook["cells"][solver_index]
    body = _source(solver).partition("\n")[2]
    patched = _patch_solver(body)
    compile(patched, "arc_solver.py", "exec")
    solver["source"] = _lines(
        "%%writefile arc_solver.py\n" + patched
    )
    starter_indices = [
        index
        for index, cell in enumerate(notebook["cells"])
        if _source(cell).startswith("%%writefile starter.py\n")
    ]
    if len(starter_indices) != 1:
        raise RuntimeError("starter writefile cell not found")
    starter = notebook["cells"][starter_indices[0]]
    starter["source"] = _lines(
        _patch_starter(_source(starter))
    )
    helper = LOO_SOURCE.read_text(encoding="utf-8")
    compile(helper, "arc2_task_loo_training.py", "exec")
    notebook["cells"].insert(
        solver_index,
        _writefile_cell("arc2_task_loo_training.py", helper),
    )
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    checks = {
        "parent_notebook_hash": True,
        "parent_metadata_hash": True,
        "loo_module_present": (
            joined.count("%%writefile arc2_task_loo_training.py\n") == 1
        ),
        "loo_import_present": (
            "from arc2_task_loo_training import (" in joined
        ),
        "staged_after_base_train": (
            joined.index("stats = trainer.train()")
            < joined.index("loo_stats = loo_trainer.train()")
        ),
        "base_ttt_preserved": (
            'train_ds = puzzle_ds.augment(' in patched
            and "append_task_loo_rows" not in patched
        ),
        "low_lr_exact": (
            f"loo_lr = {LOO_LEARNING_RATE!r}" in joined
        ),
        "attempt1_guard_preserved": (
            'after["attempt_1"] == before["attempt_1"]' in joined
        ),
        "rule_skip_preserved": (
            "ARC_SKIP_TASKS_FILE" in joined
            and "rule_coverage.json" in joined
        ),
        "dev_cases_cover_gain_preserve": all(
            f'"{task}"' in joined for task in DEV_TASKS
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"staged LOO build failed: {checks}")
    return notebook, checks


def build_metadata() -> dict:
    metadata = json.loads(PARENT_METADATA.read_text(encoding="utf-8"))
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
) -> dict:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    readme_path = output_dir / "README.md"
    manifest_path = output_dir / "candidate_manifest.json"
    paths = (notebook_path, metadata_path, readme_path, manifest_path)
    if not force and any(path.exists() for path in paths):
        raise RuntimeError(f"output already exists: {output_dir}")
    notebook, checks = build_notebook()
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    readme_path.write_text(
        "# ARC2 Koushik Staged LOO Object Union Skip\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        f"- Parent: `{PARENT_DIR.name}`\n"
        "- Ordinary task TTT runs first\n"
        "- Then 24 LOO rows continue at learning rate 1e-5\n"
        "- Keeps parent rule, skip and attempt-1 guards\n"
        "- Dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "parent": {
            "path": str(PARENT_DIR),
            "notebook_sha256": PARENT_NOTEBOOK_SHA256,
            "metadata_sha256": PARENT_METADATA_SHA256,
        },
        "mechanism": {
            "base_ttt_steps": 128,
            "loo_steps": 24,
            "loo_augment_per_holdout": 1,
            "loo_learning_rate": LOO_LEARNING_RATE,
            "attempt1_frozen": True,
        },
        "construction_checks": checks,
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "files": {
            "notebook": {
                "path": str(notebook_path),
                "sha256": _sha(notebook_path),
                "bytes": notebook_path.stat().st_size,
            },
            "metadata": {
                "path": str(metadata_path),
                "sha256": _sha(metadata_path),
                "bytes": metadata_path.stat().st_size,
            },
            "readme": {
                "path": str(readme_path),
                "sha256": _sha(readme_path),
                "bytes": readme_path.stat().st_size,
            },
        },
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    manifest["files"]["manifest"] = {
        "path": str(manifest_path),
        "sha256": _sha(manifest_path),
        "bytes": manifest_path.stat().st_size,
    }
    return manifest


def main() -> None:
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
