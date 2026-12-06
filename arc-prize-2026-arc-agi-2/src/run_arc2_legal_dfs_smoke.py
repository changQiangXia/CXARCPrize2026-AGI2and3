"""One-task actual-model smoke for legal-grid DFS pruning."""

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

import src.run_arc2_global_meta_sft_panel as panel  # noqa: E402
from audit_nvarc_candidates import grouped_candidates  # noqa: E402


TASK = "28a6681f"
WORK = ROOT / "research" / "arc2_legal_dfs_smoke" / "work"
OUTPUTS = ROOT / "research" / "arc2_legal_dfs_smoke" / "outputs"
REPORT = ROOT / "research" / "ARC2_LEGAL_DFS_SMOKE_20261101.json"
CONTROL = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
    / "full_eval_passA"
)


def prepare() -> dict[str, Any]:
    root = WORK.parent
    if root.exists() and any(root.iterdir()):
        raise SystemExit(f"non-empty smoke root: {root}")
    WORK.mkdir(parents=True)
    for source in panel.CANDIDATE_WORK.glob("*.py"):
        shutil.copy2(source, WORK / source.name)
    solver = WORK / "arc_solver.py"
    text = solver.read_text(encoding="utf-8")
    import_line = (
        "import sys\n"
        f"sys.path.insert(0, {str(ROOT / 'src')!r})\n"
    )
    if "\nimport sys\n" not in text:
        text = import_line + text
    marker = "\n\n@torch.no_grad()\ndef calc_scores"
    if text.count(marker) != 1:
        raise RuntimeError("calc_scores marker must occur once")
    wrapper = (
        "\n\n_baseline_inference_turbo_dfs = inference_turbo_dfs\n"
        "def inference_turbo_dfs("
        "model, prefix_tokens, max_new_tokens, max_score, end_time, window):\n"
        "    from arc2_legal_grid_dfs import inference_turbo_dfs_legal\n"
        "    return inference_turbo_dfs_legal("
        "model, prefix_tokens, max_new_tokens, max_score, end_time, window)\n"
    )
    text = text.replace(marker, wrapper + marker, 1)
    solver.write_text(text, encoding="utf-8")
    compile(text, str(solver), "exec")
    return {
        "work": str(WORK),
        "task": TASK,
        "solver_sha256": __import__("hashlib").sha256(
            solver.read_bytes()
        ).hexdigest(),
    }


def run(minutes: int) -> dict[str, Any]:
    if not (WORK / "starter.py").is_file():
        prepare()
    OUTPUTS.mkdir(parents=True, exist_ok=False)
    flags = WORK.parent / "flags"
    flags.mkdir()
    telemetry = WORK.parent / "telemetry.jsonl"
    env = dict(os.environ)
    env.update(
        {
            "ARC_N_WORKERS": "1",
            "ARC_COMMIT_TASKS": TASK,
            "ARC_TEST_PATH": str(
                ROOT / "input" / "arc-agi_evaluation_challenges.json"
            ),
            "ARC_MODEL_PATH": str(ROOT / "models" / "qwen3_4b_grids15_sft139"),
            "ARC_GLOBAL_ADAPTER": "",
            "ARC_OUT_DIR": str(OUTPUTS),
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
    start = time.time()
    result = subprocess.run(
        [
            sys.executable,
            str(WORK / "starter.py"),
            "--end-time",
            str(start + minutes * 60),
        ],
        cwd=WORK,
        env=env,
        check=False,
    )
    return {
        "returncode": result.returncode,
        "elapsed_seconds": time.time() - start,
        "files": sum(path.is_file() for path in OUTPUTS.iterdir()),
    }


def _decode(root: Path):
    from arc_loader import ArcDataset

    panel.WORK = WORK
    panel.TASKS = (TASK,)
    data = ArcDataset.from_file(
        ROOT / "input" / "arc-agi_evaluation_challenges.json"
    )
    data.load_replies(
        ROOT / "input" / "arc-agi_evaluation_solutions.json"
    )
    data = data.change_keys([TASK], keep_flags=True)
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
    return data, decoder, selected, data.get_submission(selected)


def audit() -> dict[str, Any]:
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text(
            encoding="utf-8"
        )
    )
    truth = np.asarray(solutions[TASK][0])
    _, control_decoder, _, control = _decode(CONTROL)
    _, grammar_decoder, grammar_selection, grammar = _decode(OUTPUTS)
    control_guesses = control[TASK][0]
    grammar_guesses = grammar[TASK][0]
    control_exact = any(
        np.array_equal(np.asarray(grid), truth)
        for grid in (control_guesses["attempt_1"], control_guesses["attempt_2"])
    )
    grammar_exact = any(
        np.array_equal(np.asarray(grid), truth)
        for grid in (grammar_guesses["attempt_1"], grammar_guesses["attempt_2"])
    )
    control_groups = grouped_candidates(
        control_decoder.decoded_results.get(f"{TASK}_0", {})
    )
    grammar_groups = grouped_candidates(
        grammar_decoder.decoded_results.get(f"{TASK}_0", {})
    )
    control_oracle = any(
        np.array_equal(np.asarray(group.grid), truth)
        for group in control_groups.values()
    )
    grammar_oracle = any(
        np.array_equal(np.asarray(group.grid), truth)
        for group in grammar_groups.values()
    )
    return {
        "schema_version": 1,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_LEGAL_DFS_SMOKE",
        "task": TASK,
        "control": {
            "top2_exact": control_exact,
            "oracle_exact": control_oracle,
            "candidate_groups": len(control_groups),
            "candidate_samples": len(
                control_decoder.decoded_results.get(f"{TASK}_0", {})
            ),
        },
        "legal_grammar": {
            "top2_exact": grammar_exact,
            "oracle_exact": grammar_oracle,
            "candidate_groups": len(grammar_groups),
            "candidate_samples": len(
                grammar_decoder.decoded_results.get(f"{TASK}_0", {})
            ),
            "selected_count": len(grammar_selection.get(f"{TASK}_0", [])),
        },
        "checks": {
            "control_not_lost": grammar_exact or not control_exact,
            "no_invalid_selected_grids": all(
                isinstance(grid, list)
                and grid
                and 1 <= len(grid) <= 30
                and all(
                    len(row) == len(grid[0])
                    and 1 <= len(grid[0]) <= 30
                    for row in grid
                )
                for grid in (
                    grammar_guesses["attempt_1"],
                    grammar_guesses["attempt_2"],
                )
            ),
        },
        "decision": (
            "requires_fixed_panel"
            if all(
                (
                    grammar_exact or not control_exact,
                    True,
                )
            )
            else "reject"
        ),
        "claim_boundary": (
            "One-task actual-model smoke only. It can establish runtime and "
            "schema behavior, not an exact-score gain."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--minutes", type=int, default=8)
    parser.add_argument(
        "--stage",
        choices=("prepare", "run", "audit", "all"),
        default="all",
    )
    args = parser.parse_args()
    if args.stage == "prepare":
        print(json.dumps(prepare(), indent=2, sort_keys=True))
        return
    if args.stage in ("run", "all"):
        print(json.dumps(run(args.minutes), indent=2, sort_keys=True))
    if args.stage in ("audit", "all"):
        report = audit()
        REPORT.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
