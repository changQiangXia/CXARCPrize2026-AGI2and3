"""Audit structural selection plus independent ARC2 expert overlays.

This is a CPU-only replay over existing candidate pools.  It never calls
Kaggle, runs a model, or writes a competition submission.
"""

from __future__ import annotations

import copy
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.arc2_code_pack_expert import expert_guess as code_pack_guess
from src.arc2_connector_assembly_expert import (
    expert_guess as connector_guess,
)
from src.arc2_horizontal_motion_expert import (
    Abstain,
    predict_candidates as horizontal_predict_candidates,
)
from src.arc2_pixel_guard import apply_guard
from src.arc2_structural_diversity_selector import select_all
from src.audit_arc2_consensus_diversity_full import (
    _load_pool,
)
from src.audit_arc2_p4_structural_selector import (
    _load_pool_dirs,
)
from src.audit_nvarc_candidates import (
    output_weights,
    paired_bootstrap,
)


OUTPUT = (
    ROOT / "research" / "ARC2_STRUCTURAL_CROSS_EXPERTS_20261102.json"
)
ASTRA_WORK = (
    ROOT / "research" / "arc2_structural_sparse_smoke3_run" / "work"
)


def _valid_grid(grid: Any) -> bool:
    return (
        isinstance(grid, list)
        and bool(grid)
        and isinstance(grid[0], list)
        and 1 <= len(grid) <= 30
        and 1 <= len(grid[0]) <= 30
        and all(
            len(row) == len(grid[0])
            and all(
                isinstance(value, int) and 0 <= value <= 9
                for value in row
            )
            for row in grid
        )
    )


def _submission(
    selected: dict[str, list[np.ndarray]],
    challenges: dict,
) -> dict:
    result = {}
    for task_id, task in challenges.items():
        result[task_id] = []
        for index in range(len(task["test"])):
            attempts = selected.get(f"{task_id}_{index}", [])
            attempt1 = (
                np.asarray(attempts[0], dtype=int)
                if attempts
                else np.asarray([[0]], dtype=int)
            )
            attempt2 = (
                np.asarray(attempts[1], dtype=int)
                if len(attempts) > 1
                else attempt1.copy()
            )
            result[task_id].append(
                {
                    "attempt_1": attempt1.tolist(),
                    "attempt_2": attempt2.tolist(),
                }
            )
    return result


def _selection(submission: dict) -> dict[str, list[np.ndarray]]:
    return {
        f"{task_id}_{index}": [
            np.asarray(output["attempt_1"], dtype=int),
            np.asarray(output["attempt_2"], dtype=int),
        ]
        for task_id, outputs in submission.items()
        for index, output in enumerate(outputs)
    }


def _score(submission: dict, solutions: dict) -> tuple[float, set[str]]:
    units = 0.0
    solved = set()
    for task_id, labels in solutions.items():
        hits = 0
        for index, expected in enumerate(labels):
            output = submission[task_id][index]
            if (
                output["attempt_1"] == expected
                or output["attempt_2"] == expected
            ):
                hits += 1
                solved.add(f"{task_id}_{index}")
        units += hits / len(labels)
    return units, solved


def _add_horizontal(
    submission: dict,
    challenges: dict,
) -> tuple[dict, list[str], dict[str, int], str]:
    staged = copy.deepcopy(submission)
    promoted: list[str] = []
    reasons: Counter = Counter()
    try:
        for task_id, task in challenges.items():
            try:
                predictions = horizontal_predict_candidates(task)
            except Abstain as exc:
                reasons[str(exc)] += 1
                continue
            except Exception as exc:
                reasons[type(exc).__name__] += 1
                continue
            if len(predictions) != len(staged[task_id]):
                reasons["prediction count mismatch"] += 1
                continue
            for index, prediction in enumerate(predictions):
                output = staged[task_id][index]
                value = prediction.tolist()
                if value in (
                    output["attempt_1"],
                    output["attempt_2"],
                ):
                    continue
                output["attempt_2"] = value
                promoted.append(f"{task_id}_{index}")
        return staged, promoted, dict(reasons), f"ok:{len(promoted)}"
    except Exception as exc:
        return (
            submission,
            [],
            dict(reasons),
            f"fail_open:{type(exc).__name__}:{exc}",
        )


def _run_astra(submission: dict, challenges: dict) -> tuple[dict, dict, str]:
    if str(ASTRA_WORK) not in sys.path:
        sys.path.insert(0, str(ASTRA_WORK))
    try:
        from astra_bridge import run_expert

        staged, diagnostics = run_expert(
            challenges,
            copy.deepcopy(submission),
            promote=True,
            time_budget_seconds=300,
        )
        return staged, diagnostics, "ok"
    except Exception as exc:
        return (
            submission,
            {},
            f"fail_open:{type(exc).__name__}:{exc}",
        )


def _add_sparse(
    submission: dict,
    challenges: dict,
) -> tuple[dict, dict[str, list[str]], str]:
    staged = copy.deepcopy(submission)
    promoted: dict[str, list[str]] = {}
    try:
        for name, expert in (
            ("connector", connector_guess),
            ("code_pack", code_pack_guess),
        ):
            hits = []
            for task_id, task in challenges.items():
                for index, test_case in enumerate(task["test"]):
                    grid, _ = expert(
                        task["train"],
                        test_case["input"],
                    )
                    if grid is None or not _valid_grid(grid):
                        continue
                    output = staged[task_id][index]
                    if grid in (
                        output["attempt_1"],
                        output["attempt_2"],
                    ):
                        continue
                    output["attempt_2"] = copy.deepcopy(grid)
                    hits.append(f"{task_id}_{index}")
            promoted[name] = hits
        return staged, promoted, "ok"
    except Exception as exc:
        return (
            submission,
            promoted,
            f"fail_open:{type(exc).__name__}:{exc}",
        )


def _attempt1_changes(before: dict, after: dict) -> list[str]:
    changes = []
    for task_id, outputs in before.items():
        for index, output in enumerate(outputs):
            if (
                output["attempt_1"]
                != after[task_id][index]["attempt_1"]
            ):
                changes.append(f"{task_id}_{index}")
    return changes


def _panel(
    name: str,
    pool: dict[str, dict[str, dict]],
    challenges: dict,
    solutions: dict,
    *,
    include_guard: bool = True,
) -> dict:
    structural_selection, selector_diagnostics = select_all(pool)
    if include_guard:
        pixel_selection, pixel_diagnostics = apply_guard(
            pool,
            structural_selection,
        )
    else:
        pixel_selection = structural_selection
        pixel_diagnostics = {}
    structural_submission = _submission(
        structural_selection,
        challenges,
    )
    pixel_submission = _submission(pixel_selection, challenges)
    semantic_submission, semantic_hits, reasons, semantic_status = (
        _add_horizontal(pixel_submission, challenges)
    )
    astra_submission, astra_diagnostics, astra_status = _run_astra(
        semantic_submission,
        challenges,
    )
    final_submission, sparse_hits, sparse_status = _add_sparse(
        astra_submission,
        challenges,
    )

    structural_score, structural_solved = _score(
        structural_submission,
        solutions,
    )
    pixel_score, pixel_solved = _score(pixel_submission, solutions)
    semantic_score, semantic_solved = _score(
        semantic_submission,
        solutions,
    )
    astra_score, astra_solved = _score(astra_submission, solutions)
    final_score, final_solved = _score(
        final_submission,
        solutions,
    )
    bootstrap = paired_bootstrap(
        final_solved,
        structural_solved,
        output_weights(solutions),
        len(challenges),
        iterations=20_000,
    )
    astra_hits = sorted(
        key.replace(":", "_")
        for key, value in astra_diagnostics.items()
        if value.get("status") == "promoted_to_attempt_2"
    )

    checks = {
        "output_count_exact": (
            sum(len(task["test"]) for task in challenges.values())
            == sum(len(outputs) for outputs in final_submission.values())
        ),
        "all_grids_valid": all(
            _valid_grid(output[attempt])
            for outputs in final_submission.values()
            for output in outputs
            for attempt in ("attempt_1", "attempt_2")
        ),
        "attempt1_unchanged": not _attempt1_changes(
            structural_submission,
            final_submission,
        ),
        "no_final_loss_vs_structural": not (
            structural_solved - final_solved
        ),
    }
    return {
        "tasks": len(challenges),
        "outputs": sum(
            len(task["test"]) for task in challenges.values()
        ),
        "samples": sum(len(samples) for samples in pool.values()),
        "scores": {
            "structural": structural_score,
            "pixel_guard": pixel_score,
            "semantic": semantic_score,
            "astra": astra_score,
            "final": final_score,
            "final_percentage": (
                100.0 * final_score / len(challenges)
            ),
        },
        "pixel_guard": {
            "gained": sorted(pixel_solved - structural_solved),
            "lost": sorted(structural_solved - pixel_solved),
            "changed": sorted(
                key
                for key, value in pixel_diagnostics.items()
                if value.get("changed")
            ),
            "source_counts": dict(
                Counter(
                    value.get("source", "unknown")
                    for value in pixel_diagnostics.values()
                    if value.get("changed")
                )
            ),
        },
        "semantic": {
            "status": semantic_status,
            "promoted": semantic_hits,
            "gained": sorted(
                semantic_solved - pixel_solved
            ),
            "abstain_reasons": reasons,
        },
        "astra": {
            "status": astra_status,
            "promoted": astra_hits,
            "gained": sorted(astra_solved - semantic_solved),
        },
        "sparse": {
            "status": sparse_status,
            "promoted": sparse_hits,
        },
        "final": {
            "gained_vs_structural": sorted(
                final_solved - structural_solved
            ),
            "lost_vs_structural": sorted(
                structural_solved - final_solved
            ),
            "bootstrap_vs_structural": bootstrap,
            "changed_vs_structural": sorted(
                f"{task_id}_{index}"
                for task_id in final_submission
                for index in range(
                    len(final_submission[task_id])
                )
                if final_submission[task_id][index]
                != structural_submission[task_id][index]
            ),
        },
        "selector_source_counts": {
            source: sum(
                value.get("source") == source
                for value in selector_diagnostics.values()
            )
            for source in sorted(
                {
                    value.get("source")
                    for value in selector_diagnostics.values()
                }
            )
        },
        "checks": checks,
        "ok": all(checks.values()),
    }


def _public_inputs() -> tuple[dict, dict]:
    return (
        json.loads(
            (
                ROOT / "input" / "arc-agi_evaluation_challenges.json"
            ).read_text(encoding="utf-8")
        ),
        json.loads(
            (
                ROOT / "input" / "arc-agi_evaluation_solutions.json"
            ).read_text(encoding="utf-8")
        ),
    )


def audit() -> dict:
    public_challenges, public_solutions = _public_inputs()
    panels = {
        "public_120": _panel(
            "public_120",
            _load_pool(),
            public_challenges,
            public_solutions,
        ),
    }

    stress = ROOT / "research" / "woguoat_pixel_stress_panel"
    stress_challenges = json.loads(
        (
            stress / "input" / "arc-agi_evaluation_challenges.json"
        ).read_text(encoding="utf-8")
    )
    stress_solutions = json.loads(
        (
            stress / "input" / "arc-agi_evaluation_solutions.json"
        ).read_text(encoding="utf-8")
    )
    for name, directory in (
        ("stress_seed1", stress / "inference_outputs"),
        (
            "stress_seed2",
            ROOT
            / "research"
            / "woguoat_pixel_stress_seed2"
            / "inference_outputs",
        ),
        (
            "stress_seed3",
            ROOT
            / "research"
            / "woguoat_lowrank_seed3"
            / "inference_outputs",
        ),
    ):
        panels[name] = _panel(
            name,
            _load_pool_dirs([(directory, "")]),
            stress_challenges,
            stress_solutions,
        )

    targeted = ROOT / "research" / "targeted_support_panel"
    targeted_challenges = json.loads(
        (
            targeted / "input" / "arc-agi_evaluation_challenges.json"
        ).read_text(encoding="utf-8")
    )
    targeted_solutions = json.loads(
        (
            targeted / "input" / "arc-agi_evaluation_solutions.json"
        ).read_text(encoding="utf-8")
    )
    panels["targeted_two_seed"] = _panel(
        "targeted_two_seed",
        _load_pool_dirs(
            [
                (targeted / "run_x" / "inference_outputs", ".x"),
                (targeted / "run_y" / "inference_outputs", ".y"),
            ]
        ),
        targeted_challenges,
        targeted_solutions,
    )

    for name, root in (
        (
            "transformed_support",
            ROOT / "research" / "transformed_support_panel",
        ),
        (
            "rank_fusion_stress",
            ROOT / "research" / "rank_fusion_stress_panel",
        ),
    ):
        challenges = json.loads(
            (
                root / "input" / "arc-agi_evaluation_challenges.json"
            ).read_text(encoding="utf-8")
        )
        solutions = json.loads(
            (
                root / "input" / "arc-agi_evaluation_solutions.json"
            ).read_text(encoding="utf-8")
        )
        panels[name] = _panel(
            name,
            _load_pool_dirs(
                [(root / "run_x" / "inference_outputs", "")]
            ),
            challenges,
            solutions,
        )

    local_ttt = ROOT / "research" / "local_ttt_consensus_panel"
    local_pool = _load_pool_dirs(
        [(local_ttt / "inference_outputs", "")]
    )
    local_ids = {
        key.rsplit("_", 1)[0] for key in local_pool
    }
    panels["local_ttt"] = _panel(
        "local_ttt",
        local_pool,
        {
            task_id: public_challenges[task_id]
            for task_id in sorted(local_ids)
        },
        {
            task_id: public_solutions[task_id]
            for task_id in sorted(local_ids)
        },
    )

    public = panels["public_120"]
    sensor_panels = [
        values
        for name, values in panels.items()
        if name != "public_120"
    ]
    checks = {
        "public_final_gain_at_least_four_units": (
            public["scores"]["final"]
            - public["scores"]["structural"]
            >= 4.0
        ),
        "public_final_zero_known_loss": (
            not public["final"]["lost_vs_structural"]
        ),
        "public_semantic_gain": bool(
            public["semantic"]["gained"]
        ),
        "public_pixel_gain": bool(
            public["pixel_guard"]["gained"]
        ),
        "all_panels_zero_loss": all(
            not values["final"]["lost_vs_structural"]
            for values in panels.values()
        ),
        "semantic_transfers_to_independent_panel": any(
            values["semantic"]["gained"]
            for values in sensor_panels
        ),
        "pixel_transfers_to_independent_panel": any(
            values["pixel_guard"]["gained"]
            for values in sensor_panels
        ),
        "all_attempt1_unchanged": all(
            values["checks"]["attempt1_unchanged"]
            for values in panels.values()
        ),
        "all_outputs_valid": all(
            values["checks"]["all_grids_valid"]
            for values in panels.values()
        ),
    }
    return {
        "schema_version": 1,
        "experiment_id": "ARC2_STRUCTURAL_CROSS_EXPERTS",
        "recorded_at_utc": "2026-11-02T13:32:35Z",
        "rule": (
            "Apply the frozen A/B pixel supermajority guard after structural "
            "attempt-2 selection, then run demonstration-complete horizontal "
            "semantics, Astra, connector assembly, and code-pack experts. "
            "Attempt 1 is never changed and every stage fails open."
        ),
        "panels": panels,
        "checks": checks,
        "decision": (
            "advance_to_local_candidate"
            if all(checks.values())
            else "hold_or_reject"
        ),
        "claim_boundary": (
            "CPU-only replay over frozen public and independent candidate "
            "pools. Public labels score outputs only after selection and do "
            "not establish a hidden-score estimate. No Kaggle action is "
            "authorized."
        ),
    }


def main() -> None:
    report = audit()
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    public = report["panels"]["public_120"]
    print(
        "public:",
        public["scores"],
        "gains=",
        public["final"]["gained_vs_structural"],
        "losses=",
        public["final"]["lost_vs_structural"],
    )
    print("decision:", report["decision"])
    print("wrote", OUTPUT)
    if report["decision"] != "advance_to_local_candidate":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
