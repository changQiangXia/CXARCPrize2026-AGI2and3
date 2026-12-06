"""Score a local half-cost A/B pass pool against a frozen control."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(WORK))

from arc_decoder import ArcDecoder  # noqa: E402
from arc_loader import ArcDataset  # noqa: E402
from src.arc2_halfcost_frozen_overlay import (  # noqa: E402
    overlay_frozen_primary,
)


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _score(submission: dict, solutions: dict) -> tuple[float, set[str]]:
    solved: set[str] = set()
    for task, outputs in solutions.items():
        for index, truth in enumerate(outputs):
            target = np.asarray(truth)
            row = submission[task][index]
            if any(
                np.array_equal(np.asarray(row[slot]), target)
                for slot in ("attempt_1", "attempt_2")
            ):
                solved.add(f"{task}_{index}")
    score = sum(
        sum(key.startswith(f"{task}_") for key in solved) / len(outputs)
        for task, outputs in solutions.items()
    )
    return score, solved


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel-root", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    panel = args.panel_root.resolve()
    run = args.run_root.resolve()
    data = ArcDataset.from_file(panel / "challenges.json").load_replies(
        panel / "solutions.json"
    )
    multi = data.split_multi_replies()
    expected = set(multi.keys)
    solutions = _load(panel / "solutions.json")

    control_decoder = ArcDecoder(multi, 2)
    control_decoder.load_decoded_results(str(WORK / "full_eval_passA"))
    control_decoder.decoded_results = {
        key: samples
        for key, samples in control_decoder.decoded_results.items()
        if key in expected
    }
    control_ranked = control_decoder.run_selection_algo()
    control = data.get_submission(control_ranked)

    arms = {}
    arm_ranked = {}
    for name in ("A", "B"):
        decoder = ArcDecoder(multi, 2)
        decoder.load_decoded_results(
            str(run / f"{name}_outputs"),
            run_name=f".{name.lower()}",
        )
        decoder.decoded_results = {
            key: samples
            for key, samples in decoder.decoded_results.items()
            if key in expected
        }
        arm_ranked[name] = decoder.run_selection_algo()
        arms[name] = data.get_submission(arm_ranked[name])

    pooled_decoder = ArcDecoder(multi, 2)
    pooled_decoder.load_decoded_results(
        str(WORK / "full_eval_passA"),
        run_name=".control",
    )
    for name in ("A", "B"):
        pooled_decoder.load_decoded_results(
            str(run / f"{name}_outputs"),
            run_name=f".{name.lower()}",
        )
    pooled_decoder.decoded_results = {
        key: samples
        for key, samples in pooled_decoder.decoded_results.items()
        if key in expected
    }
    pooled_ranked = pooled_decoder.run_selection_algo()
    pooled = data.get_submission(pooled_ranked)

    control_score, control_solved = _score(control, solutions)
    result = {
        "schema_version": 1,
        "experiment_id": "ARC2_HALFCOST_PILOT",
        "panel": str(panel),
        "control": {
            "score": control_score,
            "solved": sorted(control_solved),
        },
        "arms": {},
        "pooled": {
            "score": _score(pooled, solutions)[0],
            "solved": sorted(_score(pooled, solutions)[1]),
        },
        "frozen_primary": {},
    }
    for name, submission in arms.items():
        score_value, solved = _score(submission, solutions)
        result["arms"][name] = {
            "score": score_value,
            "delta_points": score_value - control_score,
            "gains": sorted(solved - control_solved),
            "losses": sorted(control_solved - solved),
            "solved": sorted(solved),
        }
    pooled_score, pooled_solved = _score(pooled, solutions)
    result["pooled"].update(
        {
            "delta_points": pooled_score - control_score,
            "gains": sorted(pooled_solved - control_solved),
            "losses": sorted(control_solved - pooled_solved),
        }
    )
    for name, primary_ranked in (
        ("control_fullA", control_ranked),
        ("halfcost_A", arm_ranked["A"]),
    ):
        frozen_ranked, frozen_diagnostics = overlay_frozen_primary(
            primary_ranked,
            pooled_ranked,
        )
        frozen_submission = data.get_submission(frozen_ranked)
        frozen_score, frozen_solved = _score(
            frozen_submission,
            solutions,
        )
        result["frozen_primary"][name] = {
            "score": frozen_score,
            "delta_points": frozen_score - control_score,
            "gains": sorted(frozen_solved - control_solved),
            "losses": sorted(control_solved - frozen_solved),
            "solved": sorted(frozen_solved),
            "attempt1_changes": sum(
                frozen_submission[task][index]["attempt_1"]
                != control[task][index]["attempt_1"]
                for task, outputs in solutions.items()
                for index in range(len(outputs))
            ),
            "changed_second_outputs": sorted(
                key
                for key, info in frozen_diagnostics.items()
                if info.get("source") == "pooled_novel"
            ),
        }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
