"""Tests for parametric environment verification."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.arc3_lab.environment import (
    EnvironmentError,
    verify_environment_edition,
)


class EnvironmentTests(unittest.TestCase):
    def test_verifies_fixed_seed_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            games = ["aa00", "bb11"]
            for game in games:
                folder = root / game
                folder.mkdir()
                (folder / "metadata.json").write_text("{}\n")
            (root / "arc3_lab_edition.json").write_text(
                json.dumps(
                    {
                        "seed": 10000,
                        "source_commit": "abc",
                        "games": games,
                    }
                )
            )
            result = verify_environment_edition(root, expected_games=games)
            self.assertTrue(result["ok"])
            self.assertEqual(result["seed"], 10000)
            with self.assertRaises(EnvironmentError):
                verify_environment_edition(
                    root,
                    expected_games=games,
                    expected_commit="different",
                )

    def test_rejects_missing_edition_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "arc3_lab_edition.json").write_text(
                json.dumps({"games": ["aa00"]})
            )
            with self.assertRaises(EnvironmentError):
                verify_environment_edition(root, expected_games=["aa00"])


if __name__ == "__main__":
    unittest.main()
