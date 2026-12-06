"""CLI smoke tests for the ARC3 experiment platform."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from src.arc3_lab.cli import main


class CliTests(unittest.TestCase):
    def test_panels_and_plan_commands(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            plan = Path(temp) / "plan.json"
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(["panels", "--json"]), 0)
                self.assertEqual(
                    main(
                        [
                            "plan",
                            "init",
                            "--id",
                            "unit",
                            "--panel",
                            "stable_screen",
                            "--passes",
                            "8",
                            "--output",
                            str(plan),
                        ]
                    ),
                    0,
                )
            self.assertIn("stable_screen", output.getvalue())
            payload = json.loads(plan.read_text(encoding="utf-8"))
            self.assertEqual(payload["target_passes"], 8)
            self.assertEqual(len(payload["seeds"]), 8)
            self.assertEqual(set(payload["variants"]), {"control", "treatment"})

    def test_prediction_fixture_command(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            fixture = Path(temp) / "fixture.json"
            fixture.write_text(
                json.dumps(
                    {
                        "steps": [
                            {"action": "ACTION1", "prediction": "change"}
                        ],
                        "outcomes": [
                            {
                                "action": "ACTION1",
                                "before": [[0]],
                                "after": [[1]],
                                "level_before": 1,
                                "level_after": 1,
                            }
                        ],
                    }
                )
            )
            output = io.StringIO()
            with redirect_stdout(output):
                code = main(["check-prediction", str(fixture)])
            self.assertEqual(code, 0)
            payload = json.loads(output.getvalue())
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["executed_actions"], 1)

    def test_serving_profile_command_is_gpu_free(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            serve = root / "serve.log"
            serve.write_text(
                "Decode batch, #running-req: 10, #full token: 1000, "
                "full token usage: 0.30, mamba num: 40, "
                "mamba usage: 0.50, accept len: 3.00, "
                "accept rate: 0.75, cuda graph: True, "
                "gen throughput (token/s): 800.00, #queue-req: 0\n",
                encoding="utf-8",
            )
            output = root / "profile.json"
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = main(
                    [
                        "profile-serving",
                        "--serve-log",
                        str(serve),
                        "--graph-bs",
                        "1,2,4,7,8,9,10",
                        "--output-json",
                        str(output),
                    ]
                )
            self.assertEqual(code, 0)
            payload = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(payload["decode"]["samples"], 1)
            self.assertEqual(
                payload["decode"]["cuda_graph_samples"],
                1,
            )


if __name__ == "__main__":
    unittest.main()
