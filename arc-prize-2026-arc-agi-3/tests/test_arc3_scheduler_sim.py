"""Tests for the offline ARC-AGI-3 scheduler simulation."""

from __future__ import annotations

import ast
import json
import math
import unittest
from dataclasses import replace
from pathlib import Path

from src.arc3_scheduler_sim import (
    GameProfile,
    KaplanMeierByLevel,
    base_priority_value,
    d_prime_value,
    form_d1_value,
    simulate_policy,
)

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_dprime"
    / "candidate_duck_dprime.ipynb"
)
FORM_NOTEBOOK = (
    ROOT
    / "research"
    / "public_arc3"
    / "weitaoguo_form_d1"
    / "v001__scriptVersionId-355255727"
    / "source.ipynb"
)


def profile(
    game_id: str,
    *,
    level: int = 1,
    total_levels: int = 8,
    initial_context: float = 10.0,
    context_growth_rate: float = 1.0,
    action_rate: float = 1.0,
) -> GameProfile:
    return GameProfile(
        game_id=f"{game_id}-00000000",
        short_game_id=game_id,
        total_levels=total_levels,
        level=level,
        completed_levels=level - 1,
        actions_since_level=10.0,
        tokens_since_level=10_000.0,
        mean_completed_level_tokens=30_000.0,
        action_rate=action_rate,
        token_rate=1_000.0,
        context_growth_rate=context_growth_rate,
        initial_context=initial_context,
        observed_max_context=initial_context,
        context_budget=20.0,
        trim_target=5.0,
    )


class DPrimeTests(unittest.TestCase):
    def test_deeper_level_has_higher_priority_at_same_cost(self) -> None:
        shallow = d_prime_value(
            level=1,
            actions=20,
            tokens=10_000,
            pace=30_000,
            total_levels=8,
        )
        deep = d_prime_value(
            level=3,
            actions=20,
            tokens=10_000,
            pace=30_000,
            total_levels=8,
        )
        self.assertGreater(deep, shallow)

    def test_stalled_game_has_lower_priority(self) -> None:
        fresh = d_prime_value(
            level=3,
            actions=20,
            tokens=10_000,
            pace=30_000,
            total_levels=8,
        )
        stalled = d_prime_value(
            level=3,
            actions=200,
            tokens=220_000,
            pace=30_000,
            total_levels=8,
        )
        self.assertGreater(fresh, stalled)

    def test_level1_floor_only_applies_during_first_75_actions(self) -> None:
        unfloored = base_priority_value(
            level=1,
            actions=30,
            tokens=200_000,
            total_levels=8,
        )
        floored = base_priority_value(
            level=1,
            actions=30,
            tokens=200_000,
            total_levels=8,
            level1_floor=True,
        )
        self.assertGreaterEqual(floored, 250.0)
        self.assertGreater(floored, unfloored)
        self.assertEqual(
            base_priority_value(
                level=1,
                actions=30,
                tokens=200_000,
                total_levels=8,
                level1_floor=True,
                level1_floor_value=500,
            ),
            500.0,
        )
        self.assertEqual(
            base_priority_value(
                level=1,
                actions=75,
                tokens=200_000,
                total_levels=8,
                level1_floor=True,
            ),
            base_priority_value(
                level=1,
                actions=75,
                tokens=200_000,
                total_levels=8,
            ),
        )

    def test_local_formula_matches_candidate_notebook(self) -> None:
        notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
        source = next(
            "".join(cell.get("source", []))
            for cell in notebook["cells"]
            if "D_PRIME = {" in "".join(cell.get("source", []))
        )
        outer_tree = ast.parse(source)
        embedded_source = next(
            ast.literal_eval(node.value)
            for node in outer_tree.body
            if isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name) and target.id == "_FP_SOURCE"
                for target in node.targets
            )
        )
        tree = ast.parse(embedded_source)
        selected = [
            node
            for node in tree.body
            if (
                isinstance(node, ast.Assign)
                and any(
                    isinstance(target, ast.Name)
                    and target.id == "D_PRIME"
                    for target in node.targets
                )
            )
            or (
                isinstance(node, ast.FunctionDef)
                and node.name in {"_levels", "d_parts", "d_value"}
            )
        ]
        self.assertEqual(len(selected), 4)
        namespace = {"math": math}
        exec(
            compile(ast.Module(body=selected, type_ignores=[]), "<dprime>", "exec"),
            namespace,
        )
        reference = namespace["d_value"]
        for level, actions, tokens, pace, total, phi in (
            (1, 0, 0, 0, 6, 1.0),
            (2, 35, 40_000, 30_000, 8, 0.7),
            (5, 180, 160_000, 75_000, 10, 0.25),
            (8, 400, 500_000, 120_000, 10, 0.0),
        ):
            self.assertAlmostEqual(
                d_prime_value(
                    level=level,
                    actions=actions,
                    tokens=tokens,
                    pace=pace,
                    total_levels=total,
                    tail_fraction=phi,
                ),
                reference(level, actions, tokens, pace, total, phi),
                places=12,
            )


class FormD1Tests(unittest.TestCase):
    def test_local_formula_matches_cached_public_notebook(self) -> None:
        notebook = json.loads(FORM_NOTEBOOK.read_text(encoding="utf-8"))
        source = next(
            "".join(cell.get("source", []))
            for cell in notebook["cells"]
            if "CHOSEN = {" in "".join(cell.get("source", []))
        )
        outer_tree = ast.parse(source)
        embedded_source = next(
            ast.literal_eval(node.value)
            for node in outer_tree.body
            if isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name) and target.id == "_FP_SOURCE"
                for target in node.targets
            )
        )
        tree = ast.parse(embedded_source)
        selected = [
            node
            for node in tree.body
            if (
                isinstance(node, ast.Assign)
                and any(
                    isinstance(target, ast.Name) and target.id == "CHOSEN"
                    for target in node.targets
                )
            )
            or (
                isinstance(node, ast.FunctionDef)
                and node.name in {"_levels", "form_value"}
            )
        ]
        self.assertGreaterEqual(len(selected), 3)
        namespace = {"math": math}
        exec(
            compile(ast.Module(body=selected, type_ignores=[]), "<form>", "exec"),
            namespace,
        )
        reference = namespace["form_value"]
        for level, actions, tokens, pace, total in (
            (1, 0, 0, 0, 6),
            (2, 35, 40_000, 30_000, 8),
            (5, 180, 160_000, 75_000, 10),
            (8, 400, 500_000, 120_000, 10),
        ):
            self.assertAlmostEqual(
                form_d1_value(
                    level=level,
                    actions=actions,
                    tokens=tokens,
                    pace=pace,
                    total_levels=total,
                ),
                reference(level, actions, tokens, pace, total),
                places=12,
            )


class SimulationTests(unittest.TestCase):
    def test_no_handover_before_context_trim(self) -> None:
        result = simulate_policy(
            [profile("a", initial_context=10.0, context_growth_rate=1.0)],
            policy="dprime",
            horizon_seconds=5.0,
            slots=1,
        )
        self.assertEqual(result["handovers"], 0)
        self.assertEqual(result["per_game"][0]["admissions"], 1)

    def test_waiting_game_starts_when_active_game_trims(self) -> None:
        result = simulate_policy(
            [
                profile("a", context_growth_rate=10.0),
                profile("b", context_growth_rate=1.0),
            ],
            policy="fcfs",
            horizon_seconds=2.0,
            slots=1,
        )
        self.assertTrue(result["all_started"])
        self.assertGreaterEqual(result["handovers"], 1)

    def test_long_horizon_admits_every_game(self) -> None:
        profiles = [
            profile(
                f"g{index}",
                context_growth_rate=1.0 + index / 10.0,
            )
            for index in range(6)
        ]
        result = simulate_policy(
            profiles,
            policy="dprime",
            horizon_seconds=200.0,
            slots=2,
        )
        self.assertTrue(result["all_started"])
        self.assertTrue(all(row["admissions"] > 0 for row in result["per_game"]))

    def test_coverage_policy_starts_all_games_before_context_trim(self) -> None:
        profiles = [
            profile(
                f"g{index}",
                initial_context=0.0,
                context_growth_rate=0.1,
            )
            for index in range(6)
        ]
        control = simulate_policy(
            profiles,
            policy="fcfs",
            horizon_seconds=25.0,
            slots=2,
        )
        coverage = simulate_policy(
            profiles,
            policy="coverage_fcfs",
            horizon_seconds=25.0,
            slots=2,
            slice_seconds=5.0,
        )
        self.assertFalse(control["all_started"])
        self.assertTrue(coverage["all_started"])
        self.assertEqual(coverage["handovers"], 0)
        self.assertLessEqual(
            max(
                row["first_admitted_at"]
                for row in coverage["per_game"]
            ),
            15.0,
        )

    def test_coverage_policy_gives_first_slice_to_each_game(self) -> None:
        profiles = [
            profile(
                f"g{index}",
                initial_context=0.0,
                context_growth_rate=0.1,
            )
            for index in range(4)
        ]
        result = simulate_policy(
            profiles,
            policy="coverage_dprime",
            horizon_seconds=20.0,
            slots=1,
            slice_seconds=5.0,
        )
        first_slice = sorted(
            row["active_seconds"] for row in result["per_game"]
        )
        self.assertTrue(result["all_started"])
        self.assertGreaterEqual(first_slice[0], 4.9)
        self.assertEqual(
            [row["admissions"] for row in result["per_game"]],
            [1, 1, 1, 1],
        )

    def test_coverage_policy_requires_positive_slice(self) -> None:
        with self.assertRaises(ValueError):
            simulate_policy(
                [profile("a")],
                policy="coverage_fcfs",
                horizon_seconds=10.0,
                slots=1,
            )

    def test_full_scale_panel_does_not_starve_by_three_hours(self) -> None:
        base = [
            profile(
                f"g{index}",
                context_growth_rate=1.0 + index / 10.0,
            )
            for index in range(8)
        ]
        expanded = [
            replace(
                item,
                game_id=f"{item.game_id}-r{replicate}",
                short_game_id=f"{item.short_game_id}{replicate}",
            )
            for replicate in range(15)
            for item in base
        ]
        result = simulate_policy(
            expanded,
            policy="dprime",
            horizon_seconds=10_800.0,
            slots=10,
        )
        self.assertEqual(result["games"], 120)
        self.assertTrue(result["all_started"])
        self.assertGreater(result["min_active_seconds"], 0)


class KaplanMeierTests(unittest.TestCase):
    def test_probability_is_monotonic_and_respects_censoring(self) -> None:
        records = [
            {
                "game_id": "a",
                "levels_completed": 1,
                "number_of_levels": 2,
                "agent_actions": [5, 10],
            },
            {
                "game_id": "b",
                "levels_completed": 0,
                "number_of_levels": 2,
                "agent_actions": [8, 0],
            },
        ]
        estimator = KaplanMeierByLevel(records)
        self.assertEqual(estimator.completed_by(0, 4), 0.0)
        probability = estimator.completed_by(0, 8)
        self.assertGreaterEqual(probability, 0.0)
        self.assertLessEqual(probability, 1.0)
        self.assertGreaterEqual(
            estimator.completed_by(0, 20),
            probability,
        )


if __name__ == "__main__":
    unittest.main()
