"""Build the scored Koushik v1 base plus the conservative Astra expert."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import textwrap
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_exact"
CONTROL_NOTEBOOK = CONTROL_DIR / "candidate_arc2_koushik_v1_exact.ipynb"
CONTROL_SHA256 = "f49762fcfc2b3a4d14640d0dd4ed508e2a4b8d4b71724cee870f2e714cb30fd2"
EXPERT_NOTEBOOK = (
    ROOT
    / "research"
    / "kernels"
    / "evgendvorkin-v21"
    / "v021__scriptVersionId-363301250"
    / "source.ipynb"
)
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_astra_expert"
)
NOTEBOOK_NAME = "candidate_arc2_koushik_v1_astra_expert.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-koushik-v1-astra-expert"
KERNEL_TITLE = "ARC2 Koushik V1 Astra Expert"
EXPERT_MODULES = (
    "arc2_d4_tools.py",
    "candidate_solver.py",
    "astra_bridge.py",
)
MODEL_PATH = (
    'model_name="/kaggle/input/qwen3_4b_grids15_sft139/'
    'transformers/bfloat16/1"'
)
MODEL_RESOLVER = r'''
import glob


def resolve_model_dir():
    """Resolve the attached Qwen grids15 model across Kaggle mount layouts."""
    candidates = [
        "/kaggle/input/models/sorokin/qwen3_4b_grids15_sft139/"
        "transformers/bfloat16/1",
        "/kaggle/input/models/sorokin/qwen3_4b_grids15_sft139/"
        "Transformers/bfloat16/1",
        "/kaggle/input/qwen3_4b_grids15_sft139/transformers/bfloat16/1",
        "/kaggle/input/qwen3_4b_grids15_sft139/Transformers/bfloat16/1",
    ]
    for candidate in candidates:
        if (
            os.path.isfile(os.path.join(candidate, "config.json"))
            and os.path.isfile(os.path.join(candidate, "tokenizer.json"))
        ):
            return candidate
    for config_path in glob.glob(
        "/kaggle/input/**/config.json", recursive=True
    ):
        candidate = os.path.dirname(config_path)
        if (
            "grids15" in candidate
            and os.path.isfile(os.path.join(candidate, "tokenizer.json"))
        ):
            return candidate
    raise FileNotFoundError(
        "qwen3_4b_grids15_sft139 model directory not found under /kaggle/input"
    )


'''


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _writefile_modules(notebook: Path) -> dict[str, str]:
    payload = json.loads(notebook.read_text(encoding="utf-8"))
    output = {}
    for cell in payload["cells"]:
        text = _source(cell)
        if not text.startswith("%%writefile "):
            continue
        header, _, body = text.partition("\n")
        name = header.split(maxsplit=1)[1].strip()
        if name in EXPERT_MODULES:
            output[name] = body
    missing = sorted(set(EXPERT_MODULES) - set(output))
    if missing:
        raise RuntimeError(f"missing expert modules: {missing}")
    return output


def _expert_finalizer(original: str) -> str:
    anchor = (
        'with open("submission.json", "w") as f:\n'
        "    json.dump(submission, f)\n"
    )
    if original.count(anchor) != 1:
        raise RuntimeError("cannot locate Koushik submission anchor")
    extension = textwrap.dedent(r'''

    # Optional conservative CPU postprocessor. It never changes attempt_1.
    import copy
    baseline_submission = copy.deepcopy(submission)
    expert_diagnostics = {}
    expert_status = "not_run"
    try:
        from astra_bridge import run_expert
        expert_task_ids = (
            set(data.keys)
            if rerun_mode
            else {
                "0934a4d8",
                "36a08778",
                "981571dc",
                "aa4ec2a5",
            }
        )
        expert_queries = {
            key: data.queries[key]
            for key in expert_task_ids
            if key in data.queries
        }
        submission, expert_diagnostics = run_expert(
            expert_queries,
            baseline_submission,
            promote=True,
            time_budget_seconds=300,
        )
        assert set(submission) == set(baseline_submission)
        for task_id in baseline_submission:
            assert len(submission[task_id]) == len(
                baseline_submission[task_id]
            )
            for after, before in zip(
                submission[task_id],
                baseline_submission[task_id],
            ):
                assert after["attempt_1"] == before["attempt_1"]
                for name in ("attempt_1", "attempt_2"):
                    grid = after[name]
                    assert isinstance(grid, list)
                    assert grid and isinstance(grid[0], list)
                    assert 1 <= len(grid) <= 30
                    assert 1 <= len(grid[0]) <= 30
                    assert all(
                        len(row) == len(grid[0])
                        and all(isinstance(v, int) and 0 <= v <= 9 for v in row)
                        for row in grid
                    )
        promoted = sorted(
            key
            for key, info in expert_diagnostics.items()
            if info.get("status") == "promoted_to_attempt_2"
        )
        expert_status = f"ok:{len(promoted)}"
        with open("astra_expert_diagnostics.json", "w") as f:
            json.dump(expert_diagnostics, f, indent=2)
        with open("qwen_baseline_submission.json", "w") as f:
            json.dump(baseline_submission, f)
        with open("submission.json", "w") as f:
            json.dump(submission, f)
    except Exception as expert_exc:
        submission = baseline_submission
        expert_status = (
            f"fail_open:{type(expert_exc).__name__}:{expert_exc}"
        )
        print("*** Astra expert fail-open:", expert_status)

''')
    original = original.replace(anchor, anchor + extension, 1)
    benchmark = (
        "if not rerun_mode:\n"
        "    decoder.benchmark_selection_algos()\n"
    )
    if original.count(benchmark) != 1:
        raise RuntimeError("cannot locate local benchmark block")
    guarded_benchmark = (
        "if not rerun_mode:\n"
        "    try:\n"
        "        decoder.benchmark_selection_algos()\n"
        "    except Exception as benchmark_exc:\n"
        "        print(\n"
        '            "*** Local benchmark skipped: "\n'
        "            f\"{type(benchmark_exc).__name__}: {benchmark_exc}\"\n"
        "        )\n"
    )
    return original.replace(benchmark, guarded_benchmark, 1)


def _model_resolver(source: str) -> str:
    if source.count(MODEL_PATH) != 1:
        raise RuntimeError("cannot locate hardcoded model path")
    source = source.replace(MODEL_PATH, "model_name=resolve_model_dir()", 1)
    worker_anchor = "def worker(rank, queue, end_time):\n"
    if source.count(worker_anchor) != 1:
        raise RuntimeError("cannot locate worker anchor")
    return source.replace(worker_anchor, MODEL_RESOLVER + worker_anchor, 1)


def build_notebook() -> dict[str, Any]:
    if _sha(CONTROL_NOTEBOOK) != CONTROL_SHA256:
        raise RuntimeError(f"control hash changed: {_sha(CONTROL_NOTEBOOK)}")
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    modules = _writefile_modules(EXPERT_NOTEBOOK)
    insertion = []
    for name in EXPERT_MODULES:
        insertion.append(
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": _lines(f"%%writefile {name}\n" + modules[name]),
            }
        )
    cells = copy.deepcopy(notebook["cells"])
    cells[4]["source"] = _lines(_model_resolver(_source(cells[4])))
    cells[7]["source"] = _lines(_expert_finalizer(_source(cells[7])))
    notebook["cells"] = cells[:7] + insertion + cells[7:]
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


def build(output_dir: Path = OUTPUT_DIR, *, force: bool = False) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    paths = {
        "notebook": output_dir / NOTEBOOK_NAME,
        "metadata": output_dir / "kernel-metadata.json",
        "readme": output_dir / "README.md",
        "manifest": output_dir / "candidate_manifest.json",
    }
    if not force and any(path.exists() for path in paths.values()):
        raise RuntimeError(f"output already exists: {output_dir}")
    notebook = build_notebook()
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    paths["notebook"].write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    paths["metadata"].write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    paths["readme"].write_text(
        "# ARC2 Koushik V1 Astra Expert\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `candidate_arc2_koushik_v1_exact`\n"
        "- Control public score: 33.89\n"
        "- Treatment: CPU-only D4 context-completion expert\n"
        "- Runtime: Kaggle model-mount resolver only; no model or TTT change\n"
        "- `attempt_1` is never modified\n"
        "- Local paired gain: +0.833 point, zero output losses\n"
        "- Dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "candidate": str(CONTROL_DIR),
            "kernel": "intoxicatinglips/arc2-koushik-v1-exact",
            "notebook_sha256": CONTROL_SHA256,
            "public_score": 33.89,
        },
        "single_treatment": {
            "name": "astra_d4_context_completion_attempt2",
            "modules": list(EXPERT_MODULES),
            "attempt_1_frozen": True,
            "only_attempt_2_changes": True,
            "time_budget_seconds": 300,
            "fail_open": True,
            "model_mount_resolver": True,
            "local_delta_points": 0.8333333333333321,
            "local_lost_outputs": [],
        },
        "local_reproduction": {
            "task": "dev_default_4",
            "neural_before_solved_tasks": 3,
            "neural_before_task_units": 3.0,
            "treatment_after_solved_tasks": 4,
            "treatment_after_task_units": 4.0,
            "promoted": ["0934a4d8:0"],
            "lost_outputs": [],
            "audit": "research/ARC2_KOUSHI_V1_LOCAL_DEV4_AUDIT.json",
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
