"""Tests for the integrated prediction-gated experiment session."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from src.arc3_lab.predictions import Step, Transition
from src.arc3_lab.session import ExperimentSession, SessionError


class ExperimentSessionTests(unittest.TestCase):
    def test_predictions_evidence_and_memory_are_linked(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            session = ExperimentSession("aa00", Path(temp))
            session.start([[0, 0], [0, 0]])
            session.memory.add_hypothesis(
                "h1",
                "UP changes the board",
                predictions={"ACTION1": "change"},
            )

            def execute(action: str) -> Transition:
                self.assertEqual(action, "ACTION1")
                return Transition(
                    action=action,
                    before=np.asarray([[0, 0], [0, 0]]),
                    after=np.asarray([[0, 1], [0, 0]]),
                    level_before=1,
                    level_after=1,
                )

            result = session.execute(
                [Step("ACTION1", "cell 1,0=1", hypothesis_id="h1")],
                execute,
            )
            self.assertTrue(result.ok)
            self.assertEqual(session.status()["events"], 2)
            self.assertEqual(
                session.memory.hypotheses[0].evidence_for,
                ["e1"],
            )
            rows = [
                json.loads(line)
                for line in session.paths.events.read_text(
                    encoding="utf-8"
                ).splitlines()
            ]
            self.assertEqual(rows[-1]["prediction_ok"], True)

    def test_level_change_archives_memory_and_resume_works(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            session = ExperimentSession("aa00", root)
            session.start([[0]])
            session.memory.add_assumed_fact(
                "l1",
                "local layout",
                scope="level",
            )

            def execute(action: str) -> Transition:
                return Transition(
                    action=action,
                    before=np.asarray([[0]]),
                    after=np.asarray([[1]]),
                    level_before=1,
                    level_after=2,
                )

            session.execute([Step("ACTION1", "level+1")], execute)
            self.assertEqual(session.memory.current_level, 2)
            resumed = ExperimentSession.resume("aa00", root)
            self.assertEqual(resumed.memory.current_level, 2)
            self.assertEqual(resumed.status()["events"], 2)

    def test_transition_state_mismatch_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            session = ExperimentSession("aa00", Path(temp))
            session.start([[0]])

            def execute(action: str) -> Transition:
                return Transition(
                    action=action,
                    before=np.asarray([[1]]),
                    after=np.asarray([[0]]),
                    level_before=1,
                    level_after=1,
                )

            result = session.execute(
                [Step("ACTION1", "change")],
                execute,
            )
            self.assertEqual(result.stopped_reason, "execution_error")
            self.assertIn("does not match", result.steps[0].error or "")


if __name__ == "__main__":
    unittest.main()
