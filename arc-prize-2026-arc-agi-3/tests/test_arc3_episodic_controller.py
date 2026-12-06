"""Tests for the lossless episodic store and evidence-linked playbook."""

from __future__ import annotations

import json
import concurrent.futures
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "research" / "work" / "dprime-base" / "ARC3-Inference"
if str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))

from src.arc3_episodic_controller import (
    EpisodicConfig,
    EpisodicStore,
    EvidencePlaybook,
    _session_name,
    effect_class,
    grid_digest,
    parse_playbook_updates,
    patch_sandbox_source,
    save_playbook,
)


def frame(grid: list[list[int]], step: int, level: int = 1):
    return SimpleNamespace(grid=grid, step=step, level=level)


class EpisodicStoreTests(unittest.TestCase):
    def test_runtime_state_paths_get_distinct_session_names(self) -> None:
        artifacts = Path("/kaggle/working/artifacts")
        self.assertEqual(
            _session_name(
                artifacts
                / "game-a-01234567_tool_runtime_state.json"
            ),
            "game-a-01234567",
        )
        self.assertEqual(
            _session_name(
                artifacts
                / "game-b-89abcdef_tool_runtime_state.json"
            ),
            "game-b-89abcdef",
        )

    def test_concurrent_playbook_writes_leave_valid_json(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "playbook.json"

            def write(index):
                save_playbook(
                    path,
                    {
                        "schema_version": 1,
                        "next_id": index,
                        "facts": [],
                    },
                )

            with concurrent.futures.ThreadPoolExecutor(
                max_workers=16
            ) as executor:
                list(executor.map(write, range(128)))
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertIn("next_id", payload)
            self.assertEqual(list(path.parent.glob("*.tmp")), [])

    def test_effect_class_separates_hud_and_gameplay(self) -> None:
        before = [[0, 0, 0, 0, 0] for _ in range(5)]
        hud = [row[:] for row in before]
        hud[0][2] = 1
        gameplay = [row[:] for row in before]
        gameplay[2][2] = 1
        self.assertEqual(
            effect_class(before, hud, level_before=1, level_after=1)["effect"],
            "hud_only",
        )
        self.assertEqual(
            effect_class(
                before,
                gameplay,
                level_before=1,
                level_after=1,
            )["effect"],
            "gameplay_change",
        )

    def test_store_deduplicates_frames_and_has_stable_evidence_ids(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = EpisodicStore(Path(directory), "gtest")
            start = frame([[0, 0], [0, 0]], 0)
            first = frame([[0, 1], [0, 0]], 1)
            second = frame([[0, 1], [0, 0]], 2)
            history = [
                SimpleNamespace(
                    action="UP",
                    frame=first,
                    result={"gameplay_changed": True},
                ),
                SimpleNamespace(
                    action="MOUSE",
                    frame=second,
                    result={"gameplay_changed": False, "board_changed": False},
                ),
            ]
            report = store.sync(second, history)
            self.assertEqual(report["transition_count"], 2)
            events = store.load_events()
            self.assertEqual(
                [item["evidence_id"] for item in events],
                ["T000001", "T000002"],
            )
            self.assertEqual(events[-1]["effect"], "noop")
            self.assertEqual(len(list(store.frames_dir.glob("*.json"))), 1)
            again = store.sync(second, history)
            self.assertEqual(again["appended"], 0)
            self.assertEqual(
                report["current_frame_hash"],
                grid_digest([[0, 1], [0, 0]]),
            )
            self.assertEqual(start.grid, [[0, 0], [0, 0]])

    def test_store_recovers_truncated_event_log_prefix(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = EpisodicStore(Path(directory), "recover")
            first = frame([[0, 1], [0, 0]], 1)
            second = frame([[1, 0], [0, 0]], 2)
            first_history = [
                SimpleNamespace(
                    action="UP",
                    frame=first,
                    result={"gameplay_changed": True},
                ),
            ]
            store.sync(first, first_history)
            with store.events_path.open("a", encoding="utf-8") as handle:
                handle.write('{"broken":\n')

            recovered = store.load_events()
            self.assertEqual(len(recovered), 1)
            self.assertEqual(recovered[0]["evidence_id"], "T000001")
            self.assertEqual(
                store.events_recovery["status"],
                "recovered",
            )
            self.assertEqual(
                store.events_recovery["discarded_lines"],
                1,
            )
            self.assertTrue(list(store.session_dir.glob("*malformed_jsonl*.bak")))

            second_history = [
                *first_history,
                SimpleNamespace(
                    action="RIGHT",
                    frame=second,
                    result={"gameplay_changed": True},
                ),
            ]
            report = store.sync(second, second_history)
            self.assertEqual(report["appended"], 1)
            self.assertEqual(
                [item["evidence_id"] for item in store.load_events()],
                ["T000001", "T000002"],
            )
            self.assertEqual(
                report["events_recovery"]["valid_events"],
                1,
            )

        with tempfile.TemporaryDirectory() as directory:
            store = EpisodicStore(Path(directory), "blocked")
            first = frame([[0, 1], [0, 0]], 1)
            second = frame([[1, 0], [0, 0]], 2)
            first_history = [
                SimpleNamespace(
                    action="UP",
                    frame=first,
                    result={"gameplay_changed": True},
                ),
            ]
            store.sync(first, first_history)
            with store.events_path.open("a", encoding="utf-8") as handle:
                handle.write('{"broken":\n')
            original = store.events_path.read_text(encoding="utf-8")
            with patch(
                "src.arc3_episodic_controller.shutil.copy2",
                side_effect=OSError("disk unavailable"),
            ):
                recovered = store.load_events()
                second_history = [
                    *first_history,
                    SimpleNamespace(
                        action="RIGHT",
                        frame=second,
                        result={"gameplay_changed": True},
                    ),
                ]
                report = store.sync(second, second_history)
            self.assertEqual(len(recovered), 1)
            self.assertTrue(store.events_append_blocked)
            self.assertEqual(report["appended"], 0)
            self.assertEqual(
                store.events_path.read_text(encoding="utf-8"),
                original,
            )

    def test_playbook_rejects_unknown_evidence_and_invalidates_level(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = EpisodicStore(Path(directory), "gtest")
            event = SimpleNamespace(
                action="UP",
                frame=frame([[0, 1], [0, 0]], 1),
                result={"gameplay_changed": True},
            )
            store.sync(event.frame, [event])
            playbook = EvidencePlaybook(store)
            rejected = playbook.apply_updates(
                "PLAYBOOK VERIFIED: unsupported | evidence=T999999 | scope=level"
            )
            self.assertEqual(rejected["rejected"], 1)
            accepted = playbook.apply_updates(
                "PLAYBOOK VERIFIED: UP changes the board | "
                "evidence=T000001 | scope=level"
            )
            self.assertEqual(accepted["accepted"], 1)
            self.assertIn("PB0001", playbook.render(EpisodicConfig()))
            playbook.note_level(2)
            self.assertEqual(playbook.active_facts(), [])

    def test_playbook_demotes_level_facts_after_reset(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = EpisodicStore(Path(directory), "gtest")
            event = SimpleNamespace(
                action="UP",
                frame=frame([[0, 1], [0, 0]], 1),
                result={"gameplay_changed": True},
            )
            store.sync(event.frame, [event])
            playbook = EvidencePlaybook(store)
            playbook.apply_updates(
                "PLAYBOOK VERIFIED: temporary rule | "
                "evidence=T000001 | scope=level"
            )
            self.assertEqual(playbook.note_reset("T000009"), 1)
            self.assertEqual(playbook.active_facts(), [])
            self.assertEqual(
                playbook.data["facts"][0]["inactive_reason"],
                "reset_experiment_boundary",
            )

    def test_parser_requires_explicit_evidence_ids(self) -> None:
        updates = parse_playbook_updates(
            "PLAYBOOK VERIFIED: UP moves | evidence=T000003,T000004 | "
            "scope=game"
        )
        self.assertEqual(updates[0]["evidence"], ["T000003", "T000004"])
        self.assertEqual(updates[0]["scope"], "game")


class EpisodicSandboxHelpersTests(unittest.TestCase):
    def setUp(self) -> None:
        from inference.agent import python_tool_sandbox

        self.sandbox = python_tool_sandbox
        self.original = python_tool_sandbox._SANDBOX_BOOTSTRAP
        python_tool_sandbox._SANDBOX_BOOTSTRAP = patch_sandbox_source(
            self.original
        )

    def tearDown(self) -> None:
        self.sandbox._SANDBOX_BOOTSTRAP = self.original

    @staticmethod
    def _frame(grid: list[list[int]], step: int) -> dict:
        return {
            "ascii": "\n".join(
                "".join(str(value) for value in row) for row in grid
            ),
            "step": step,
            "level": 1,
            "shape": [len(grid), len(grid[0])],
            "grid": grid,
        }

    def test_inspect_search_read_and_route_are_available(self) -> None:
        initial = {
            "current_frame": self._frame([[0, 0], [0, 1]], 1),
            "history": [
                {
                    "action": "UP",
                    "frame": self._frame([[0, 0], [1, 0]], 1),
                    "result": {"gameplay_changed": True},
                }
            ],
            "valid_actions": ["ACTION1"],
            "last_action_call_result": {},
        }
        result = self.sandbox.run_sandboxed_python(
            code=(
                "profile = scene_profile()\n"
                "matches = history_search(action='UP')\n"
                "pixels = read_pixels()\n"
                "inspection = inspect_frame('T000001')\n"
                "frontier = frontier_graph()\n"
                "result = [profile, matches, pixels, inspection, frontier]\n"
            ),
            timeout_seconds=10,
            initial_state=initial,
            action_handler=lambda *_args, **_kwargs: {},
        )
        self.assertEqual(result["error"], "")
        profile, matches, pixels, inspection, frontier = result["result"]
        self.assertEqual(
            profile["recommended_route"],
            "control_relative_then_stable_continuation",
        )
        self.assertEqual(matches[0]["evidence_id"], "T000001")
        self.assertEqual(pixels["rows"], ["WW", "wW"])
        self.assertEqual(inspection["evidence_id"], "T000001")
        self.assertEqual(frontier["legal_actions"], ["UP"])
        self.assertEqual(frontier["untested_legal_actions"], ["UP"])

    def test_frontier_graph_finds_nearest_historical_open_control(self) -> None:
        state_a = [[0, 0, 0, 0, 0] for _ in range(5)]
        state_b = [row[:] for row in state_a]
        state_b[2][2] = 1
        initial = {
            "current_frame": self._frame(state_a, 3),
            "history": [
                {
                    "action": "RESET",
                    "frame": self._frame(state_a, 0),
                    "result": {},
                },
                {
                    "action": "UP",
                    "frame": self._frame(state_b, 1),
                    "result": {"gameplay_changed": True},
                },
                {
                    "action": "DOWN",
                    "frame": self._frame(state_a, 2),
                    "result": {"gameplay_changed": True},
                },
            ],
            "valid_actions": ["ACTION1"],
            "last_action_call_result": {},
        }
        result = self.sandbox.run_sandboxed_python(
            code="result = frontier_graph(max_depth=3)",
            timeout_seconds=10,
            initial_state=initial,
            action_handler=lambda *_args, **_kwargs: {},
        )
        graph = result["result"]
        self.assertTrue(graph["frontier_exhausted"])
        self.assertEqual(
            graph["nearest_historical_frontier"]["path"][0]["action"],
            "UP",
        )

    def test_state_action_lookup_exposes_unphased_and_phase_counts(self) -> None:
        grid = [[0, 0, 0, 0, 0] for _ in range(5)]
        initial = {
            "current_frame": self._frame(grid, 2),
            "history": [
                {
                    "action": "UP",
                    "frame": self._frame(grid, 1),
                    "result": {"gameplay_changed": False},
                },
                {
                    "action": "DOWN",
                    "frame": self._frame(grid, 2),
                    "result": {"gameplay_changed": False},
                },
            ],
            "valid_actions": ["ACTION1", "ACTION2"],
            "last_action_call_result": {},
        }
        result = self.sandbox.run_sandboxed_python(
            code=(
                "unphased = state_action_lookup('UP', ref='T000002', "
                "phase_mod=0)\n"
                "phased = state_action_lookup('UP', ref='T000002', "
                "phase_mod=2)\n"
                "result = [unphased, phased]\n"
            ),
            timeout_seconds=10,
            initial_state=initial,
            action_handler=lambda *_args, **_kwargs: {},
        )
        unphased, phased = result["result"]
        self.assertEqual(unphased["observations"], 1)
        self.assertEqual(unphased["phase_observations"], 1)
        self.assertEqual(phased["observations"], 1)
        self.assertEqual(phased["phase_observations"], 0)


if __name__ == "__main__":
    unittest.main()
