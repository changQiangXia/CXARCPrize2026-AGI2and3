"""Tests for fail-closed run preflight checks."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from src.arc3_lab.panels import Panel
from src.arc3_lab.preflight import run_preflight


class PreflightTests(unittest.TestCase):
    def test_complete_preflight_passes(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            model = root / "model"
            model.mkdir()
            for name, payload in {
                "config.json": b"{}",
                "tokenizer.json": b"{}",
                "model.safetensors": b"weights",
            }.items():
                (model / name).write_bytes(payload)
            env_dir = root / "environments"
            (env_dir / "aa00-deadbeef").mkdir(parents=True)
            event_log = root / "events.jsonl"
            event_log.write_text(
                json.dumps({"type": "action", "board": [[0]]}) + "\n"
            )
            expected = hashlib.sha256(b"weights").hexdigest()
            panel = Panel(
                name="unit",
                games=("aa00",),
                role="unit",
                training_allowed=False,
                metadata={},
            )
            result = run_preflight(
                model_dir=model,
                expected_model_sha256={"model.safetensors": expected},
                environment_dir=env_dir,
                panel=panel,
                artifact_path=root / "artifacts" / "run",
                event_log=event_log,
            )
        self.assertTrue(result["ok"])
        self.assertEqual(result["failed"], 0)

    def test_missing_model_and_environment_fail(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            panel = Panel(
                name="unit",
                games=("aa00",),
                role="unit",
                training_allowed=False,
                metadata={},
            )
            result = run_preflight(
                model_dir=root / "missing-model",
                environment_dir=root / "missing-env",
                panel=panel,
            )
        self.assertFalse(result["ok"])
        self.assertGreaterEqual(result["failed"], 2)


if __name__ == "__main__":
    unittest.main()
