"""Tests for the adaptive public portfolio candidate validator."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.build_arc3_adaptive_public_portfolio_candidate import (
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    VARIANTS,
)
from src.build_arc3_composite_candidate import source
from src.validate_arc3_adaptive_public_portfolio_candidate import validate


class AdaptivePublicPortfolioValidatorTests(unittest.TestCase):
    def test_generated_candidate_passes_static_gate(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_local_screen"])
        self.assertFalse(report["ready_for_remote_dev"])
        self.assertEqual(report["confirmed_delta_vs_30_23"], 0.0)
        self.assertGreaterEqual(report["registry_size"], 30)

    def test_profile_cells_execute_for_all_adaptive_modes(self) -> None:
        notebook = json.loads(
            (OUTPUT_DIR / NOTEBOOK_NAME).read_text(encoding="utf-8")
        )
        profile_source = next(
            source(cell)
            for cell in notebook["cells"]
            if "ARC3_COMPOSITE_PROFILE_STATUS" in source(cell)
        )
        base_environment = {
            "LOCAL_ANALYZER_CONTEXT_WINDOW": "139264",
            "LOCAL_ANALYZER_MAX_OUTPUT": "12288",
        }
        with tempfile.TemporaryDirectory() as temporary:
            status_path = Path(temporary) / "profile.json"
            executable = profile_source.replace(
                '"/kaggle/working/composite_profile_status.json"',
                repr(str(status_path)),
            )
            for profile in ("v3", "adaptive_floor", "adaptive"):
                with patch.dict(
                    os.environ,
                    {
                        **base_environment,
                        "ARC3_COMPOSITE_PROFILE": profile,
                    },
                    clear=True,
                ):
                    namespace = {
                        "__name__": "__arc3_profile_test__",
                    }
                    exec(executable, namespace)
                    saved = json.loads(
                        status_path.read_text(encoding="utf-8")
                    )
                self.assertEqual(saved["profile"], profile)
                settings = saved["settings"]
                if profile == "adaptive":
                    self.assertEqual(
                        settings["ARC3_ADAPTIVE_CONTEXT_BUDGET"],
                        "1",
                    )
                    self.assertEqual(
                        settings["ARC3_NOOP_REPEAT_GUARD"],
                        "1",
                    )
                    self.assertEqual(
                        settings["ARC3_PREDICTION_GATE"],
                        "0",
                    )
                elif profile == "adaptive_floor":
                    self.assertEqual(
                        settings["ARC3_ADAPTIVE_CONTEXT_BUDGET"],
                        "1",
                    )
                    self.assertEqual(
                        settings["ARC3_SLM_ACTION_PRIOR"],
                        "0",
                    )
                else:
                    self.assertEqual(
                        settings["ARC3_ADAPTIVE_CONTEXT_BUDGET"],
                        "0",
                    )

    def test_floor_and_v3_controls_share_the_same_static_gate(self) -> None:
        for profile in ("adaptive_floor", "v3"):
            report = validate(
                VARIANTS[profile]["output"],
                expected_profile=profile,
            )
            self.assertEqual(report["failed"], [], profile)
            self.assertTrue(report["ok"], profile)
            self.assertFalse(report["ready_for_remote_dev"], profile)


if __name__ == "__main__":
    unittest.main()
