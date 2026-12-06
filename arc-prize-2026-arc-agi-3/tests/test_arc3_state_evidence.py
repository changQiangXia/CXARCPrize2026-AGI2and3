"""Tests for deterministic checkpoint board evidence."""

from __future__ import annotations

import json
import unittest

import numpy as np

from src.arc3_state_evidence import (
    EvidenceConfig,
    arbitrate_probe_modalities,
    detect_interior_cycle_period,
    render_action_effect_evidence,
    render_board_evidence,
    summarize_action_effects,
    summarize_board_evidence,
)


class StateEvidenceTests(unittest.TestCase):
    def test_probe_arbitration_prefers_controls_and_caps_exposure(self) -> None:
        board = {
            "probe_candidates": {
                "action_probes": ["DOWN"],
                "coordinate_probes_rc": [[1, 1], [2, 2]],
                "primary_modality": "controls",
            }
        }
        effects = {
            "controls": [{"action": "DOWN"}],
            "probe_controls": [
                {"action": "LEFT", "reason": "untried"},
                {"action": "UP", "reason": "changes"},
                {"action": "SPACE", "reason": "mixed"},
            ],
        }
        arbitrated = arbitrate_probe_modalities(board, effects)
        candidates = arbitrated["probe_candidates"]
        self.assertEqual(candidates["action_probes"], ["LEFT", "UP"])
        self.assertEqual(candidates["coordinate_probes_rc"], [])
        self.assertEqual(candidates["primary_modality"], "controls")
        self.assertEqual(
            candidates["probe_reasons"],
            {"LEFT": "untried", "UP": "changes"},
        )
        self.assertEqual(
            [item["action"] for item in effects["probe_controls"]],
            ["LEFT", "UP"],
        )

        click_board = {
            "probe_candidates": {
                "action_probes": [],
                "coordinate_probes_rc": [[1, 1], [2, 2]],
                "primary_modality": "click",
            }
        }
        self.assertEqual(
            arbitrate_probe_modalities(
                click_board,
                {"controls": [], "probe_controls": []},
            )["probe_candidates"]["coordinate_probes_rc"],
            [[1, 1]],
        )

    def test_probe_arbitration_continues_stable_control_without_cycle(self) -> None:
        board = {
            "last_action": "UP",
            "effect": "local_change",
            "border_only": False,
            "cycle_period": 0,
            "probe_candidates": {
                "action_probes": ["LEFT"],
                "coordinate_probes_rc": [],
                "primary_modality": "controls",
            },
        }
        effects = {
            "controls": [
                {
                    "action": "UP",
                    "mixed": False,
                    "effect": "local_change",
                },
                {
                    "action": "LEFT",
                    "mixed": False,
                    "effect": "local_change",
                },
            ],
            "probe_controls": [
                {"action": "LEFT", "reason": "changes"},
            ],
        }
        arbitrated = arbitrate_probe_modalities(board, effects)
        probes = arbitrated["probe_candidates"]
        self.assertEqual(probes["action_probes"], ["UP", "LEFT"])
        self.assertEqual(
            probes["probe_reasons"],
            {
                "UP": "continue stable effect",
                "LEFT": "changes",
            },
        )
        self.assertEqual(
            [item["action"] for item in effects["probe_controls"]],
            ["UP", "LEFT"],
        )

    def test_probe_arbitration_switches_on_cycle_or_noop(self) -> None:
        for risky in (
            {"cycle_period": 2},
            {"effect": "noop"},
            {"border_only": True, "effect": "border_only"},
        ):
            board = {
                "last_action": "UP",
                "probe_candidates": {
                    "action_probes": ["LEFT"],
                    "coordinate_probes_rc": [],
                    "primary_modality": "controls",
                },
                **risky,
            }
            effects = {
                "controls": [
                    {
                        "action": "UP",
                        "mixed": False,
                        "effect": "local_change",
                    }
                ],
                "probe_controls": [
                    {"action": "LEFT", "reason": "changes"},
                ],
            }
            arbitrated = arbitrate_probe_modalities(board, effects)
            self.assertEqual(
                arbitrated["probe_candidates"]["action_probes"],
                ["LEFT"],
            )
            self.assertEqual(
                arbitrated["probe_candidates"]["probe_reasons"],
                {"LEFT": "changes"},
            )

    def test_click_continuation_tracks_repeated_component_shape(self) -> None:
        frames = []
        for offset in (0, 1, 2):
            board = np.zeros((8, 10), dtype=np.int16)
            board[2:5, 2 + offset : 5 + offset] = 1
            frames.append(board)
        effects = summarize_action_effects(
            frames,
            [
                "",
                "MOUSE(row=3, col=3)",
                "MOUSE(row=3, col=4)",
            ],
            valid_actions=["MOUSE"],
        )
        json.dumps(effects)
        continuation = effects["click_continuation"]
        self.assertIsNotNone(continuation)
        self.assertEqual(continuation["reason"], "repeat click target")
        self.assertEqual(continuation["target_center_rc"], [3, 5])
        self.assertEqual(effects["coordinate_probes_rc"][0], [3, 5])
        unavailable = summarize_action_effects(
            frames,
            [
                "",
                "MOUSE(row=3, col=3)",
                "MOUSE(row=3, col=4)",
            ],
            valid_actions=["UP", "DOWN"],
        )
        self.assertIsNone(unavailable["click_continuation"])
        self.assertEqual(unavailable["coordinate_probes_rc"], [])

        board = {
            "effect": "local_change",
            "border_only": False,
            "cycle_period": 0,
            "probe_candidates": {
                "action_probes": [],
                "coordinate_probes_rc": [],
                "primary_modality": "click",
            },
        }
        arbitrated = arbitrate_probe_modalities(board, effects)
        probes = arbitrated["probe_candidates"]
        self.assertEqual(probes["coordinate_probes_rc"], [[3, 5]])
        self.assertEqual(
            probes["coordinate_probe_reasons"],
            {"3,5": "repeat click target"},
        )
        self.assertEqual(probes["primary_modality"], "click")

        mixed_board = {
            "effect": "local_change",
            "border_only": False,
            "cycle_period": 0,
            "last_action": "MOUSE(row=3,col=4)",
            "probe_candidates": {
                "action_probes": ["UP"],
                "coordinate_probes_rc": [],
                "primary_modality": "controls",
            },
        }
        mixed = arbitrate_probe_modalities(
            mixed_board,
            effects,
        )["probe_candidates"]
        self.assertEqual(mixed["coordinate_probes_rc"], [[3, 5]])
        self.assertEqual(mixed["action_probes"], [])
        self.assertEqual(mixed["primary_modality"], "click")

        interact_available = {
            **effects,
            "valid_actions": ["INTERACT", "MOUSE"],
            "probe_controls": [
                {"action": "INTERACT", "reason": "changes"},
            ],
            "controls": [
                {
                    "action": "INTERACT",
                    "mixed": False,
                    "effect": "local_change",
                    "observations": 2,
                }
            ],
        }
        protected = arbitrate_probe_modalities(
            {
                **mixed_board,
                "probe_candidates": {
                    "action_probes": ["INTERACT"],
                    "coordinate_probes_rc": [],
                    "primary_modality": "controls",
                },
            },
            interact_available,
        )["probe_candidates"]
        self.assertEqual(protected["action_probes"][0], "INTERACT")
        self.assertEqual(protected["coordinate_probes_rc"], [])
        self.assertEqual(protected["primary_modality"], "controls")

        risky = {
            "effect": "local_change",
            "border_only": False,
            "cycle_period": 2,
            "probe_candidates": {
                "action_probes": [],
                "coordinate_probes_rc": [],
                "primary_modality": "click",
            },
        }
        arbitrated = arbitrate_probe_modalities(risky, effects)
        self.assertEqual(
            arbitrated["probe_candidates"]["coordinate_probes_rc"],
            [],
        )
        self.assertEqual(
            arbitrated["probe_candidates"]["primary_modality"],
            "none",
        )

    def test_click_targets_exclude_hud_but_allow_compact_border_objects(self) -> None:
        board = np.zeros((8, 10), dtype=np.int16)
        board[0, 2:6] = 1
        board[3:5, 4:6] = 2
        board[0:2, 7:9] = 3
        effects = summarize_action_effects(
            [board],
            [""],
            valid_actions=["MOUSE"],
        )
        self.assertIn([3, 4], effects["coordinate_probes_rc"])
        self.assertIn([0, 7], effects["coordinate_probes_rc"])
        self.assertNotIn([0, 3], effects["coordinate_probes_rc"])

    def test_unique_same_shape_successor_is_offered_after_one_click(self) -> None:
        frames = []
        for offset in (0, 1):
            board = np.zeros((8, 10), dtype=np.int16)
            board[2:5, 2 + offset : 5 + offset] = 1
            frames.append(board)
        effects = summarize_action_effects(
            frames,
            ["", "MOUSE(row=3, col=3)"],
            valid_actions=["MOUSE"],
        )
        self.assertIsNone(effects["click_continuation"])
        self.assertEqual(
            effects["click_successor"]["reason"],
            "unique same-shape successor",
        )
        self.assertEqual(
            effects["click_successor"]["target_center_rc"],
            [3, 4],
        )
        board = {
            "effect": "local_change",
            "border_only": False,
            "cycle_period": 0,
            "last_action": "MOUSE(row=3,col=3)",
            "probe_candidates": {
                "action_probes": ["UP"],
                "coordinate_probes_rc": [],
                "primary_modality": "controls",
            },
        }
        probes = arbitrate_probe_modalities(
            board,
            effects,
        )["probe_candidates"]
        self.assertEqual(probes["coordinate_probes_rc"], [[3, 4]])
        self.assertEqual(probes["action_probes"], [])
        self.assertEqual(probes["primary_modality"], "click")

    def test_action_effect_operator_recovers_controls_and_click_outcome(self) -> None:
        frames = []
        for row in (2, 1, 0, 1, 1):
            board = np.zeros((6, 6), dtype=np.int16)
            board[row, 2] = 1
            frames.append(board)
        report = summarize_action_effects(
            frames,
            ["", "UP", "UP", "DOWN", "MOUSE(row=4, col=4)"],
            valid_actions=["UP", "DOWN", "LEFT", "MOUSE"],
        )
        controls = {
            item["action"]: item for item in report["controls"]
        }
        self.assertEqual(controls["UP"]["observations"], 2)
        self.assertEqual(controls["UP"]["dominant_delta_rc"], [-1, 0])
        self.assertEqual(controls["DOWN"]["dominant_delta_rc"], [1, 0])
        self.assertEqual(report["unobserved_controls"], ["LEFT"])
        self.assertEqual(
            report["probe_controls"][0],
            {"action": "UP", "reason": "changes"},
        )
        self.assertEqual(report["mouse"][0]["action"], "MOUSE(4,4)")
        self.assertEqual(report["mouse"][0]["effect"], "noop")
        rendered = render_action_effect_evidence(report)
        self.assertIn("Action-effect operator", rendered)
        self.assertIn("Unobserved controls", rendered)
        self.assertIn("Probe rank", rendered)
        self.assertLessEqual(len(render_action_effect_evidence(report, max_chars=120)), 120)

    def test_action_effect_operator_marks_state_dependent_outcomes(self) -> None:
        board_a = np.zeros((6, 6), dtype=np.int16)
        board_b = board_a.copy()
        board_b[2, 2] = 1
        report = summarize_action_effects(
            [board_a, board_b, board_b],
            ["", "SPACE", "SPACE"],
            valid_actions=["SPACE"],
        )
        self.assertTrue(report["controls"][0]["mixed"])
        self.assertEqual(
            report["probe_controls"][0],
            {"action": "SPACE", "reason": "mixed"},
        )
        self.assertEqual(
            report["controls"][0]["effect_counts"],
            {"local_change": 1, "noop": 1},
        )
        rendered = render_action_effect_evidence(report)
        self.assertIn("mixed(local=1, noop=1)", rendered)

    def test_action_effect_operator_infers_unseen_inverse_direction(self) -> None:
        board_a = np.zeros((6, 6), dtype=np.int16)
        board_a[2, 2] = 1
        board_b = np.zeros((6, 6), dtype=np.int16)
        board_b[2, 3] = 1
        report = summarize_action_effects(
            [board_a, board_b],
            ["", "RIGHT"],
            valid_actions=["UP", "DOWN", "LEFT", "RIGHT"],
        )
        self.assertEqual(
            report["inferred_controls"],
            [
                {
                    "action": "LEFT",
                    "source_action": "RIGHT",
                    "expected_delta_rc": [0, -1],
                    "reason": "inverse",
                }
            ],
        )
        self.assertNotIn("LEFT", report["unobserved_controls"])
        self.assertIn(
            "LEFT",
            [item["action"] for item in report["probe_controls"]],
        )
        rendered = render_action_effect_evidence(report)
        self.assertIn("Inferred inverse controls", rendered)
        self.assertIn("from `RIGHT`", rendered)

    def test_interior_cycle_detection_uses_recent_frames(self) -> None:
        board_a = np.zeros((6, 6), dtype=np.int16)
        board_b = board_a.copy()
        board_b[2, 3] = 1
        self.assertEqual(
            detect_interior_cycle_period(
                board_b,
                [board_a, board_b, board_a, board_b],
            ),
            2,
        )

    def test_components_active_bbox_and_local_change(self) -> None:
        before = [
            [0, 0, 0, 0, 0, 0],
            [0, 1, 1, 0, 2, 0],
            [0, 1, 1, 0, 0, 0],
            [0, 0, 0, 0, 2, 0],
            [0, 0, 0, 0, 0, 0],
        ]
        after = [row[:] for row in before]
        after[2][4] = 3
        report = summarize_board_evidence(after, before)
        self.assertEqual(report["background"], "W")
        self.assertEqual(report["effect"], "local_change")
        self.assertEqual(report["changed_cells"], 1)
        self.assertEqual(report["changed_bbox"], [2, 4, 2, 4])
        colors = {item["color"]: item for item in report["objects"]}
        self.assertEqual(colors["w"]["count"], 1)
        self.assertEqual(colors["g"]["count"], 2)
        self.assertIsNotNone(report["active_bbox"])
        self.assertEqual(report["largest_objects"][0]["color"], "w")
        self.assertEqual(
            report["largest_objects"][0]["largest_bbox"],
            [1, 1, 2, 2],
        )

    def test_border_only_change_is_flagged(self) -> None:
        before = [[0] * 8 for _ in range(8)]
        after = [row[:] for row in before]
        after[0][4] = 9
        report = summarize_board_evidence(after, before)
        self.assertEqual(report["effect"], "border_only")
        self.assertTrue(report["border_only"])
        text = render_board_evidence(report)
        self.assertIn("alternate probe", text)

    def test_recent_cycle_is_detected(self) -> None:
        state_a = [[0] * 8 for _ in range(8)]
        state_b = [row[:] for row in state_a]
        state_b[4][4] = 1
        report = summarize_board_evidence(
            state_a,
            state_b,
            [state_a, state_b, state_a],
        )
        self.assertEqual(report["cycle_period"], 2)

    def test_component_translation_is_reported(self) -> None:
        before = [[0] * 8 for _ in range(8)]
        after = [[0] * 8 for _ in range(8)]
        for row in (1, 2):
            for col in (1, 2):
                before[row][col] = 1
        for row in (3, 4):
            for col in (4, 5):
                after[row][col] = 1
        report = summarize_board_evidence(after, before)
        self.assertEqual(len(report["component_moves"]), 1)
        self.assertEqual(
            report["component_moves"][0]["delta_rc"],
            [2, 3],
        )

    def test_exploration_probes_are_actionable_but_not_commands(self) -> None:
        grid = [[0] * 10 for _ in range(10)]
        for row in (2, 3):
            for col in (4, 5):
                grid[row][col] = 1
        report = summarize_board_evidence(
            grid,
            valid_actions=["UP", "DOWN", "MOUSE"],
            last_action="UP",
        )
        self.assertEqual(report["last_action"], "UP")
        probes = report["probe_candidates"]
        self.assertEqual(probes["coordinate_probes_rc"], [])
        self.assertEqual(probes["action_probes"], ["DOWN"])
        self.assertEqual(probes["primary_modality"], "controls")
        text = render_board_evidence(report)
        self.assertIn("Primary probes (not commands): controls", text)
        self.assertNotIn("secondary MOUSE centers", text)
        click_only = summarize_board_evidence(
            grid,
            valid_actions=["MOUSE"],
        )
        self.assertEqual(
            click_only["probe_candidates"]["coordinate_probes_rc"],
            [[2, 4]],
        )
        self.assertEqual(
            click_only["probe_candidates"]["primary_modality"],
            "click",
        )
        revisited = summarize_board_evidence(
            grid,
            valid_actions=["MOUSE"],
            last_action="MOUSE(row=2, col=4)",
            recent_actions=["MOUSE(row=2, col=4)"],
        )
        self.assertEqual(
            revisited["probe_candidates"]["coordinate_probes_rc"],
            [],
        )
        self.assertEqual(
            revisited["probe_candidates"]["primary_modality"],
            "none",
        )

    def test_rendered_text_is_bounded(self) -> None:
        grid = [[0] * 16 for _ in range(16)]
        for row in range(2, 8):
            grid[row][3] = 1
        report = summarize_board_evidence(grid)
        text = render_board_evidence(
            report,
            config=EvidenceConfig(max_chars=300),
        )
        self.assertLessEqual(len(text), 300)
        self.assertIn("Code-derived visible evidence", text)
        self.assertIn("Grid 16x16", text)
        self.assertIn("centered", text)


if __name__ == "__main__":
    unittest.main()
