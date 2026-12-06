"""Tests for single-arm evidence-loop dev output validation."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.validate_arc3_evidence_loop_dev_output import _log_checks


class EvidenceLoopDevOutputTests(unittest.TestCase):
    def test_clean_dev_log_passes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "run.log").write_text(
                "taaf.kaggle: TRUE_SUBMISSION=False\n"
                "DEV_SERVER_GATE ready after 12.0s\n"
                "[KA] startup keep-alive installed (2 edits)\n"
                "[GW] start retry installed\n",
                encoding="utf-8",
            )
            self.assertTrue(_log_checks(root)["ok"])

    def test_trim_config_error_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "run.log").write_text(
                "taaf.kaggle: TRUE_SUBMISSION=False\n"
                "DEV_SERVER_GATE ready after 12.0s\n"
                "[KA] startup keep-alive installed (2 edits)\n"
                "[GW] start retry installed\n"
                "EVIDENCE_LOOP trim refresh error ignored: AttributeError\n",
                encoding="utf-8",
            )
            report = _log_checks(root)
            self.assertFalse(report["ok"])
            self.assertEqual(len(report["trim_config_errors"]), 1)


if __name__ == "__main__":
    unittest.main()
