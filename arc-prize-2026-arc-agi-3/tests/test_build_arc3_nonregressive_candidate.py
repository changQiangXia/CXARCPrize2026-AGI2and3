"""Tests for the fail-open ARC3 non-regressive composite builder."""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from src.build_arc3_nonregressive_candidate import (
    beta_patched_runtime_source,
    build_metadata,
    build_notebook,
    calibrated_tool_limits,
    posterior_patched_memory_source,
    source,
)


class NonregressiveCandidateBuilderTests(unittest.TestCase):
    def test_default_profile_is_safe_and_fail_open(self) -> None:
        notebook = build_notebook()
        text = "\n".join(source(cell) for cell in notebook["cells"])
        profile_text = next(
            source(cell)
            for cell in notebook["cells"]
            if "_PROFILE_SETTINGS" in source(cell)
        )
        self.assertIn('environ.get("ARC3_COMPOSITE_PROFILE", "safe")', text)
        self.assertIn('"ARC3_HP_EARLY_FORK": "0"', text)
        self.assertIn('"ARC3_GOAL_PREDICATE_VERIFIER": "0"', text)
        self.assertIn(
            '"ARC3_SLM_ACTION_PRIOR_MIN_TOP3_MASS": "0.8"',
            text,
        )
        self.assertIn(
            '"ARC3_PHASE_FAILURE_MIN_SUPPORT": "2"',
            text,
        )
        self.assertIn(
            '"ARC3_PHASE_FAILURE_MAX_SUCCESS_PROBABILITY": "0.2"',
            text,
        )
        self.assertIn(
            '"ARC3_SLM_ACTION_PRIOR_RANKER": "bayesian_ucb"',
            text,
        )
        self.assertIn(
            '"ARC3_HP_LEVEL1_RETRY_ACTIONS": "170"',
            text,
        )
        self.assertIn(
            '"ARC3_HP_LEVEL1_RETRY_STAGED": "1"',
            text,
        )
        self.assertIn(
            '"ARC3_HP_LEVEL1_RETRY_EARLY_ACTIONS": "120"',
            text,
        )
        self.assertIn(
            '"ARC3_HP_LEVEL1_RETRY_STAGNATION_THRESHOLD": "0.25"',
            text,
        )
        self.assertIn('"ARC3_SLM_MAX_ACTIONS": "0"', text)
        self.assertIn('"ARC3_SLM_REASONING_CHARS": "0"', text)
        self.assertIn('"ARC3_HP_CONTEXT_DRAIN": "0"', text)
        self.assertIn('"ARC3_HP_NO_PROGRESS_ACTIONS": "1000000000"', text)
        self.assertIn('"ARC3_HP_REPEAT_ACTIONS": "0"', text)
        self.assertIn('"ARC3_EPISODIC_MEMORY": "0"', profile_text)
        self.assertIn(
            "hypothesis probe inactive; continuing",
            text,
        )
        self.assertIn(
            "goal predicate verifier inactive; continuing",
            text,
        )
        self.assertIn(
            'metrics_dir=_FrontierPath("/kaggle/working/'
            'prediction_gate_metrics")',
            text,
        )
        self.assertNotIn(
            'metrics_path=_FrontierPath("/kaggle/working/'
            'prediction_gate_metrics.json")',
            text,
        )

    def test_safe_profile_is_low_disturbance(self) -> None:
        notebook = build_notebook()
        text = "\n".join(source(cell) for cell in notebook["cells"])
        self.assertIn("rule-only solved-level memory", text)
        self.assertIn("context-drain forced-action checkpoints", text)
        self.assertIn("generic no-progress probes", text)

    def test_full_and_v3_profiles_are_available(self) -> None:
        notebook = build_notebook()
        text = "\n".join(source(cell) for cell in notebook["cells"])
        self.assertIn("if _PROFILE == \"v3\":", text)
        self.assertIn("elif _PROFILE == \"full\":", text)
        self.assertIn('"ARC3_SLM_ACTION_PRIOR": "0"', text)
        self.assertIn('"ARC3_EPISTEMIC_CONTROLLER": "1"', text)
        self.assertIn('elif _PROFILE == "merged":', text)
        self.assertIn('"merged_profile_available": True', text)
        self.assertEqual(
            text.count('"ARC3_HP_EARLY_FORK": "1"'),
            2,
        )
        self.assertEqual(
            text.count('"ARC3_PREDICTION_GATE": "1"'),
            2,
        )

    def test_runtime_circuit_breaker_is_embedded_and_installed(self) -> None:
        notebook = build_notebook()
        text = "\n".join(source(cell) for cell in notebook["cells"])
        self.assertIn(
            "%%writefile /kaggle/arc3_composite_circuit_breaker.py",
            text,
        )
        self.assertIn("_CB_BASE_METHODS = _cb.capture_methods(", text)
        self.assertIn(
            "ARC3_COMPOSITE_CIRCUIT_BREAKER_STATUS",
            text,
        )

    def test_tool_risk_control_is_embedded_and_profile_gated(self) -> None:
        notebook = build_notebook()
        text = "\n".join(source(cell) for cell in notebook["cells"])
        self.assertIn(
            "%%writefile /kaggle/arc3_tool_risk_control.py",
            text,
        )
        self.assertIn("ARC3_TOOL_RISK_CONTROL_STATUS", text)
        self.assertIn('"ARC3_TOOL_RISK_CONTROL": "0"', text)
        self.assertEqual(
            text.count('"ARC3_TOOL_RISK_CONTROL": "1"'),
            3,
        )
        self.assertIn(
            '"ARC3_TOOL_RISK_DRIFT_FRACTION": "0.8"',
            text,
        )
        self.assertIn(
            '"ARC3_TOOL_RISK_DRIFT_MIN_CALLS": "5"',
            text,
        )
        self.assertIn(
            '"ARC3_TOOL_RISK_DRIFT_COOLDOWN_SECONDS": "120"',
            text,
        )

    def test_conservative_calibration_limits_are_used(self) -> None:
        limits = calibrated_tool_limits()
        self.assertEqual(limits["candidate_actions"], 5.0)
        self.assertEqual(limits["retrieve_similar_objects"], 5.0)
        self.assertEqual(limits["forecast_effect"], 5.0)

    def test_posterior_gate_suppresses_diffuse_history(self) -> None:
        namespace = {}
        exec(
            compile(
                posterior_patched_memory_source(),
                "<posterior-memory>",
                "exec",
            ),
            namespace,
        )
        diffuse = [{"actions": ["UP", "DOWN", "LEFT", "RIGHT", "INTERACT"] * 10}]
        concentrated = [
            {
                "actions": (
                    ["UP"] * 30
                    + ["DOWN"] * 8
                    + ["INTERACT"] * 7
                )
            }
        ]
        self.assertEqual(
            namespace["action_prior"](
                diffuse,
                3,
                30,
                0.8,
            ),
            [],
        )
        self.assertTrue(
            namespace["action_prior"](
                concentrated,
                3,
                30,
                0.8,
            )
        )
        config = namespace["MemoryConfig"].from_env(
            {
                "ARC3_SLM_ACTION_PRIOR": "1",
                "ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS": "30",
                "ARC3_SLM_ACTION_PRIOR_MIN_TOP3_MASS": "0.8",
                "ARC3_SLM_ACTION_PRIOR_RANKER": "bayesian_ucb",
            }
        )
        self.assertEqual(config.action_prior_min_top3_mass, 0.8)
        self.assertEqual(config.action_prior_ranker, "bayesian_ucb")

    def test_success_ucb_explores_successful_underexplored_control(
        self,
    ) -> None:
        namespace = {}
        exec(
            compile(
                posterior_patched_memory_source(),
                "<ucb-memory>",
                "exec",
            ),
            namespace,
        )
        history = [("UP", "noop")] * 20 + [
            ("DOWN", "gameplay_change")
        ] * 2
        level = {
            "actions": [action for action, _effect in history],
            "prior_action_effects": history,
        }
        ranked = namespace["action_prior"](
            [level],
            limit=3,
            min_actions=20,
            min_top3_mass=0.0,
            ranker="bayesian_ucb",
        )
        self.assertEqual(ranked[0], "DOWN")
        self.assertNotIn("UP", ranked)

    def test_runtime_features_and_level_effects_are_extracted(self) -> None:
        namespace = {}
        exec(
            compile(
                posterior_patched_memory_source(),
                "<effect-memory>",
                "exec",
            ),
            namespace,
        )

        def frame(grid, level=1):
            return SimpleNamespace(level=level, grid=grid)

        zero = [[0] * 8 for _ in range(8)]
        hud = [row[:] for row in zero]
        hud[0][0] = 1
        gameplay = [row[:] for row in hud]
        gameplay[4][4] = 1
        entries = [
            SimpleNamespace(action="", frame=frame(zero)),
            SimpleNamespace(action="UP", frame=frame(hud)),
            SimpleNamespace(action="DOWN", frame=frame(gameplay)),
        ]
        self.assertEqual(
            namespace["level_action_effects"](entries, 1),
            [("UP", "hud_only"), ("DOWN", "gameplay_change")],
        )

    def test_beta_guard_requires_support_and_abstains_on_success(self) -> None:
        namespace = {}
        exec(
            compile(
                beta_patched_runtime_source(),
                "<beta-runtime>",
                "exec",
            ),
            namespace,
        )
        RuntimeConfig = namespace["RuntimeConfig"]
        RuntimeController = namespace["RuntimeController"]
        phase_failure_key = namespace["phase_failure_key"]
        grid = [[0] * 8 for _ in range(8)]
        key = phase_failure_key(grid, 1, "UP", ())

        controller = RuntimeController(
            RuntimeConfig(
                immediate_repeat_latch=False,
                phase_failure_guard=True,
                phase_failure_min_support=2,
                phase_failure_max_success_probability=0.2,
            )
        )
        controller.phase_failures[key] = 1
        self.assertFalse(controller.check_phase_failure(grid, "UP")[0])
        self.assertEqual(
            controller.metrics.phase_failure_insufficient_support,
            1,
        )

        controller.phase_failures[key] = 2
        self.assertTrue(controller.check_phase_failure(grid, "UP")[0])

        controller.phase_failures[key] = 2
        controller.phase_successes[key] = 1
        self.assertFalse(controller.check_phase_failure(grid, "UP")[0])
        self.assertEqual(
            controller.metrics.phase_failure_posterior_abstentions,
            1,
        )

    def test_metadata_points_to_nonregressive_kernel(self) -> None:
        metadata = build_metadata()
        self.assertEqual(
            metadata["id"],
            "intoxicatinglips/arc3-nonregressive-memory-composite",
        )
        self.assertEqual(
            metadata["title"],
            "ARC3 Nonregressive Memory Composite",
        )


if __name__ == "__main__":
    unittest.main()
