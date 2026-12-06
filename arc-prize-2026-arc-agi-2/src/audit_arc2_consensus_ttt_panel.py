"""Audit KGMon, probmul and consensus on the exact local TTT panel."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
    / "local_work"
)
if str(LOCAL_WORK) not in sys.path:
    sys.path.insert(0, str(LOCAL_WORK))

import arc_decoder as D  # noqa: E402
from astra_bridge import run_expert  # noqa: E402
from src.score_consensus_probmul import (  # noqa: E402
    score_consensus_probmul,
    selector_decision,
)


PANEL_ROOT = ROOT / "research" / "local_ttt_consensus_panel"
TASKS = ("6e453dd6", "53fb4810", "b5ca7ac4")
OUTPUT = ROOT / "research" / "ARC2_CONSENSUS_TTT_PANEL_20261030.json"


def _unique_two(grids: list[np.ndarray]) -> list[np.ndarray]:
    selected = []
    seen = set()
    for grid in grids:
        key = D.hashable(grid)
        if key in seen:
            continue
        seen.add(key)
        selected.append(grid)
        if len(selected) == 2:
            break
    return selected


def _selected(samples: dict, selector) -> list[np.ndarray]:
    return _unique_two(
        selector(
            samples,
            score_kgmon=D.score_kgmon,
            score_full_probmul_3=D.score_full_probmul_3,
        )
    )


def _solve(
    selected: dict[str, list[np.ndarray]],
    truth: dict[str, np.ndarray],
) -> list[str]:
    return sorted(
        key
        for key, grids in selected.items()
        if any(np.array_equal(grid, truth[key]) for grid in grids[:2])
    )


def _submission(
    queries: dict[str, Any],
    selected: dict[str, list[np.ndarray]],
) -> dict[str, list[dict[str, list[list[int]]]]]:
    submission = {
        task: [
            {"attempt_1": [[0]], "attempt_2": [[0]]}
            for _ in queries[task]["test"]
        ]
        for task in TASKS
    }
    for key, grids in selected.items():
        task, raw_index = key.rsplit("_", 1)
        index = int(raw_index)
        values = [np.asarray(grid).tolist() for grid in grids[:2]]
        while len(values) < 2:
            values.append(values[-1] if values else [[0]])
        submission[task][index] = {
            "attempt_1": values[0],
            "attempt_2": values[1],
        }
    return submission


def _submission_solved(
    submission: dict[str, list[dict[str, list[list[int]]]]],
    truth: dict[str, np.ndarray],
) -> list[str]:
    return sorted(
        f"{task}_{index}"
        for task, outputs in submission.items()
        for index, output in enumerate(outputs)
        if any(
            np.array_equal(np.asarray(output[name]), truth[f"{task}_{index}"])
            for name in ("attempt_1", "attempt_2")
        )
    )


def audit() -> dict[str, Any]:
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text()
    )
    queries = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text()
    )
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task in TASKS
        for index, grid in enumerate(solutions[task])
    }
    decoder = D.ArcDecoder(None, 2)
    decoder.load_decoded_results(
        str(PANEL_ROOT / "inference_outputs")
    )
    expected = {
        f"{task}_{index}"
        for task in TASKS
        for index in range(len(queries[task]["test"]))
    }
    if set(decoder.decoded_results) != expected:
        raise RuntimeError(
            f"unexpected output keys: {sorted(decoder.decoded_results)}"
        )

    selected = {
        "kgmon": {
            key: _unique_two(D.score_kgmon(samples))
            for key, samples in decoder.decoded_results.items()
        },
        "probmul": {
            key: _unique_two(D.score_full_probmul_3(samples))
            for key, samples in decoder.decoded_results.items()
        },
        "consensus": {
            key: _selected(samples, score_consensus_probmul)
            for key, samples in decoder.decoded_results.items()
        },
    }
    decisions = {
        key: selector_decision(
            samples,
            score_kgmon=D.score_kgmon,
            score_full_probmul_3=D.score_full_probmul_3,
        )
        for key, samples in decoder.decoded_results.items()
    }
    solved = {
        name: _solve(ranked, truth)
        for name, ranked in selected.items()
    }
    panel_queries = {task: queries[task] for task in TASKS}
    astra = {}
    for name, ranked in selected.items():
        submission, diagnostics = run_expert(
            panel_queries,
            _submission(panel_queries, ranked),
            promote=True,
            time_budget_seconds=300,
        )
        astra[name] = {
            "solved": _submission_solved(submission, truth),
            "promoted": sorted(
                key
                for key, info in diagnostics.items()
                if info.get("status") == "promoted_to_attempt_2"
            ),
            "diagnostics": diagnostics,
        }

    top1_disagreements = sorted(
        key for key, decision in decisions.items() if not decision["top1_agree"]
    )
    checks = {
        "exact_panel_present": set(decoder.decoded_results) == expected,
        "panel_outputs": len(expected) == 3,
        "all_tasks_completed": all(
            len(decoder.decoded_results[key]) >= 2 for key in expected
        ),
        "consensus_no_loss_vs_kgmon": (
            set(solved["consensus"]) >= set(solved["kgmon"])
        ),
        "astra_consensus_no_loss_vs_kgmon": (
            set(astra["consensus"]["solved"])
            >= set(astra["kgmon"]["solved"])
        ),
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "tasks": list(TASKS),
        "outputs": len(expected),
        "top1_disagreements": top1_disagreements,
        "decisions": decisions,
        "solved": solved,
        "selector": {
            "gained": sorted(
                set(solved["consensus"]) - set(solved["kgmon"])
            ),
            "lost": sorted(
                set(solved["kgmon"]) - set(solved["consensus"])
            ),
        },
        "astra": astra,
        "checks": checks,
        "ok": all(checks.values()),
        "decision": (
            "neutral_on_exact_local_panel"
            if solved["consensus"] == solved["kgmon"]
            else "requires_review"
        ),
        "claim_boundary": (
            "The exact local checkpoint and source code were reused with one "
            "serial worker. This targeted panel is not the 4-worker Kaggle "
            "schedule, and answers were used only for post-run grading."
        ),
    }


def main() -> None:
    report = audit()
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

