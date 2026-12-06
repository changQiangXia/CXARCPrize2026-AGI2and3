"""Tests for controller-owned layered memory."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.arc3_lab.memory import LayeredMemory, MemoryError


class LayeredMemoryTests(unittest.TestCase):
    def test_verified_fact_requires_evidence(self) -> None:
        with self.assertRaises(MemoryError):
            LayeredMemory("aa00").add_verified_fact(
                "r1",
                "UP moves north",
                scope="game",
                evidence=[],
            )

    def test_level_change_clears_local_state(self) -> None:
        memory = LayeredMemory("aa00", current_level=1)
        memory.add_verified_fact(
            "r1",
            "UP moves north",
            scope="game",
            evidence=["e1"],
        )
        memory.add_verified_fact(
            "l1",
            "key is at 3,4",
            scope="level",
            evidence=["e2"],
        )
        memory.add_hypothesis("h1", "the goal is the exit")
        memory.set_plan(["ACTION1", "ACTION6:3,4"])
        memory.on_level_change(2)
        self.assertEqual(memory.current_level, 2)
        self.assertEqual(memory.level_facts, [])
        self.assertEqual(memory.hypotheses, [])
        self.assertEqual(memory.plan, [])
        self.assertEqual(memory.rules[0].status, "assumed")
        self.assertEqual(memory.archived_levels[0]["level"], 1)

    def test_probe_ranking_prefers_split_hypotheses(self) -> None:
        memory = LayeredMemory("aa00")
        memory.add_hypothesis(
            "h1",
            "door mechanism",
            predictions={"ACTION5": "noop", "ACTION1": "change"},
        )
        memory.add_hypothesis(
            "h2",
            "movement mechanism",
            predictions={"ACTION5": "change", "ACTION1": "change"},
        )
        ranked = memory.rank_probes(["ACTION1", "ACTION5"])
        self.assertEqual(ranked[0]["action"], "ACTION5")
        self.assertEqual(ranked[0]["distinct_outcomes"], 2)

    def test_round_trip_and_markdown(self) -> None:
        memory = LayeredMemory("aa00")
        memory.add_assumed_fact("a1", "red may be fatal", scope="level")
        memory.add_hypothesis(
            "h1",
            "space toggles the switch",
            predictions={"ACTION5": "change"},
        )
        memory.record_hypothesis_evidence("h1", "event-4", supports=True)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "memory.json"
            memory.save(path)
            loaded = LayeredMemory.load(path)
        rendered = loaded.render_markdown()
        self.assertIn("red may be fatal", rendered)
        self.assertIn("[supported]", rendered)
        self.assertIn("event-4", rendered)


if __name__ == "__main__":
    unittest.main()

