"""Tests for the ARC3 frontier factorial artifacts."""

from __future__ import annotations

import unittest

from src.build_arc3_frontier_factorial import ARMS, arm_notebook
from src.validate_arc3_frontier_factorial import validate


class FrontierFactorialTests(unittest.TestCase):
    def test_arm_switches_are_embedded(self) -> None:
        for arm, definition in ARMS.items():
            notebook = arm_notebook(arm)
            source = "\n".join(
                "".join(cell.get("source", []))
                for cell in notebook["cells"]
            )
            for key, value in definition["switches"].items():
                self.assertIn(
                    f'os.environ.setdefault("{key}", "{value}")',
                    source,
                    msg=f"{arm}: {key}",
                )

    def test_generated_matrix_passes_static_validation(self) -> None:
        report = validate()
        self.assertTrue(report["ok"])
        self.assertEqual(set(report["arms"]), set(ARMS))
        self.assertTrue(
            all(item["ok"] for item in report["arms"].values())
        )


if __name__ == "__main__":
    unittest.main()
