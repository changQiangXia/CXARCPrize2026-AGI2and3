"""Audit half-cost A+B frozen-primary selection on the test-shaped panel."""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(
    0,
    str(
        ROOT
        / "kaggle_kernels"
        / "candidate_nvarc_adaptive"
        / "local_work"
    ),
)

from arc_decoder import ArcDecoder  # noqa: E402
from arc_loader import ArcDataset  # noqa: E402
from src.arc2_exact_rule_attempt2_overlay import (  # noqa: E402
    overlay_unique_rules,
)
from src.arc2_halfcost_frozen_overlay import (  # noqa: E402
    overlay_frozen_primary,
)


RULE_SOURCE = (
    ROOT
    / "research"
    / "public_refresh_20261101"
    / "trm_source_cd"
    / "merge_agreement.py"
)
PLUS_SOURCE = ROOT / "src" / "exact_rule_library_plus.py"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_rules():
    base_spec = importlib.util.spec_from_file_location(
        "exact_rule_library",
        RULE_SOURCE,
    )
    if base_spec is None or base_spec.loader is None:
        raise RuntimeError("cannot load base rule library")
    base = importlib.util.module_from_spec(base_spec)
    base_spec.loader.exec_module(base)
    sys.modules["exact_rule_library"] = base
    plus_spec = importlib.util.spec_from_file_location(
        "exact_rule_library_plus",
        PLUS_SOURCE,
    )
    if plus_spec is None or plus_spec.loader is None:
        raise RuntimeError("cannot load plus rule library")
    plus = importlib.util.module_from_spec(plus_spec)
    plus_spec.loader.exec_module(plus)
    return plus


def _score(submission: dict, solutions: dict) -> tuple[float, set[str]]:
    solved = set()
    for task_id, outputs in solutions.items():
        for index, truth in enumerate(outputs):
            target = np.asarray(truth)
            row = submission[task_id][index]
            if any(
                np.array_equal(np.asarray(row[slot]), target)
                for slot in ("attempt_1", "attempt_2")
            ):
                solved.add(f"{task_id}_{index}")
    score = 100.0 * float(
        np.mean(
            [
                sum(
                    key.startswith(f"{task_id}_")
                    for key in solved
                )
                / len(outputs)
                for task_id, outputs in solutions.items()
            ]
        )
    )
    return score, solved


def audit(panel: Path, run_root: Path) -> dict:
    challenges = _load(panel / "challenges.json")
    solutions = _load(panel / "solutions.json")
    data = ArcDataset.from_file(
        panel / "challenges.json"
    ).load_replies(panel / "solutions.json")
    multi = data.split_multi_replies()
    expected = set(multi.keys)

    def decode(paths):
        decoder = ArcDecoder(multi, 2)
        for path, suffix in paths:
            decoder.load_decoded_results(str(path), run_name=suffix)
        decoder.decoded_results = {
            key: samples
            for key, samples in decoder.decoded_results.items()
            if key in expected
        }
        return decoder.run_selection_algo()

    primary = decode([(run_root / "A_outputs", ".a")])
    pooled = decode(
        [
            (run_root / "A_outputs", ".a"),
            (run_root / "B_outputs", ".b"),
        ]
    )
    control = data.get_submission(primary)
    frozen_ranked, frozen_diagnostics = overlay_frozen_primary(
        primary,
        pooled,
    )
    frozen = data.get_submission(frozen_ranked)
    rules = _load_rules()
    rule_treated, rule_diagnostics = overlay_unique_rules(
        challenges,
        frozen,
        rules,
        time_budget_seconds=180,
    )
    pooled_submission = data.get_submission(pooled)
    control_score, control_solved = _score(control, solutions)
    pooled_score, pooled_solved = _score(pooled_submission, solutions)
    frozen_score, frozen_solved = _score(frozen, solutions)
    rule_score, rule_solved = _score(rule_treated, solutions)
    telemetry = {}
    for name in ("A", "B"):
        path = run_root / f"{name}_telemetry.jsonl"
        rows = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ] if path.is_file() else []
        telemetry[name] = {
            "tasks": sorted({row["task"] for row in rows}),
            "timeouts": sorted(
                row["task"] for row in rows if row.get("hit_cap")
            ),
            "elapsed_seconds": sum(
                float(row.get("elapsed", 0.0)) for row in rows
            ),
        }
    checks = {
        "A_all_tasks": telemetry["A"]["tasks"] == sorted(challenges),
        "B_all_tasks": telemetry["B"]["tasks"] == sorted(challenges),
        "A_no_timeout": not telemetry["A"]["timeouts"],
        "B_no_timeout": not telemetry["B"]["timeouts"],
        "frozen_attempt1_matches_primary": all(
            frozen[task_id][index]["attempt_1"]
            == control[task_id][index]["attempt_1"]
            for task_id, task in challenges.items()
            for index in range(len(task["test"]))
        ),
        "rules_attempt1_matches_frozen": all(
            rule_treated[task_id][index]["attempt_1"]
            == frozen[task_id][index]["attempt_1"]
            for task_id, task in challenges.items()
            for index in range(len(task["test"]))
        ),
        "frozen_no_known_loss": not (
            control_solved - frozen_solved
        ),
        "rule_no_known_loss": not (
            frozen_solved - rule_solved
        ),
    }
    return {
        "schema_version": 1,
        "experiment_id": "ARC2_TEST_PANEL16_AB",
        "panel": str(panel),
        "run_root": str(run_root),
        "control": {
            "score": control_score,
            "solved": sorted(control_solved),
        },
        "pooled": {
            "score": pooled_score,
            "delta_points": pooled_score - control_score,
            "gains": sorted(pooled_solved - control_solved),
            "losses": sorted(control_solved - pooled_solved),
        },
        "frozen_primary": {
            "score": frozen_score,
            "delta_points": frozen_score - control_score,
            "gains": sorted(frozen_solved - control_solved),
            "losses": sorted(control_solved - frozen_solved),
            "changed_second": sorted(
                key
                for key, info in frozen_diagnostics.items()
                if info.get("source") == "pooled_novel"
            ),
        },
        "exact_rule_plus": {
            "score": rule_score,
            "delta_points": rule_score - frozen_score,
            "gains": sorted(rule_solved - frozen_solved),
            "losses": sorted(frozen_solved - rule_solved),
            "changed_outputs": sorted(
                key
                for key, info in rule_diagnostics.items()
                if info.get("status") == "attempt2_replaced"
            ),
        },
        "telemetry": telemetry,
        "checks": checks,
        "ok": all(checks.values()),
        "claim_boundary": (
            "Test-shaped tasks are public training tasks. Labels grade only "
            "after A/B decoding. No task ID or answer lookup is used by the "
            "candidate selector."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = audit(
        args.panel.resolve(),
        args.run_root.resolve(),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
