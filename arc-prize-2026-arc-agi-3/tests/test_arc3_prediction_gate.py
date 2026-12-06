"""Tests for the runtime prediction-gated ARC3 action wrapper."""

from __future__ import annotations

import sys
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "research" / "work" / "dprime-base" / "ARC3-Inference"
if str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))

from src.arc3_prediction_gate import (
    PredictionGateError,
    grade_prediction,
    install,
    parse_prediction,
    patch_sandbox_source,
    run_self_test,
)


class PredictionGatePureTests(unittest.TestCase):
    def test_parses_and_grades_supported_claims(self) -> None:
        claims = parse_prediction(
            "cell 1,0=1; region 0:2,0:1; level+1"
        )
        grades = grade_prediction(
            claims,
            before=[[0, 0], [0, 0]],
            after=[[0, 1], [0, 0]],
            level_before=2,
            level_after=3,
            state_after="PLAYING",
        )
        self.assertTrue(all(grade["ok"] for grade in grades))

    def test_rejects_free_text(self) -> None:
        with self.assertRaises(PredictionGateError):
            parse_prediction("the door should open")

    def test_cell_accepts_model_visible_color_letter(self) -> None:
        claims = parse_prediction("cell 2,1=R")
        self.assertEqual(claims[0]["params"]["value"], 8)

    def test_hud_only_change_is_a_noop_for_gameplay_claims(self) -> None:
        noop = grade_prediction(
            parse_prediction("noop"),
            before=[[0, 0]],
            after=[[0, 1]],
            level_before=1,
            level_after=1,
            state_after="PLAYING",
            gameplay_changed=False,
        )
        change = grade_prediction(
            parse_prediction("change"),
            before=[[0, 0]],
            after=[[0, 1]],
            level_before=1,
            level_after=1,
            state_after="PLAYING",
            gameplay_changed=False,
        )
        self.assertTrue(noop[0]["ok"])
        self.assertFalse(change[0]["ok"])


class PredictionGateSandboxTests(unittest.TestCase):
    def setUp(self) -> None:
        from inference.agent import python_tool_sandbox

        self.sandbox = python_tool_sandbox
        self.original_bootstrap = python_tool_sandbox._SANDBOX_BOOTSTRAP
        python_tool_sandbox._SANDBOX_BOOTSTRAP = patch_sandbox_source(
            self.original_bootstrap
        )

    def tearDown(self) -> None:
        self.sandbox._SANDBOX_BOOTSTRAP = self.original_bootstrap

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

    def _run(
        self,
        code: str,
        *,
        second_grid: list[list[int]] | None = None,
    ) -> tuple[dict, list[str]]:
        calls: list[str] = []
        first_grid = [[0]]
        second_grid = second_grid or [[1]]

        def handler(actions: list[dict], **_kwargs) -> dict:
            calls.append(str(actions[0]["action"]))
            grid = second_grid
            result = {
                "executed": True,
                "action_num": len(calls),
                "level": 1,
                "score": 0,
                "reward": 0.0,
                "state": "PLAYING",
                "valid_actions": ["ACTION1", "ACTION2"],
                "board_changed": grid != first_grid,
                "done": False,
                "level_completed": False,
                "game_over": False,
                "run_complete": False,
            }
            return {
                "action_result": result,
                "state": {
                    "current_frame": self._frame(grid, len(calls)),
                    "history": [],
                    "valid_actions": ["ACTION1", "ACTION2"],
                    "last_action_call_result": result,
                    "last_action_result": result,
                    "death_ledger": {"attempts": []},
                },
            }

        response = self.sandbox.run_sandboxed_python(
            code=code,
            timeout_seconds=10,
            initial_state={
                "current_frame": self._frame(first_grid, 0),
                "history": [],
                "valid_actions": ["ACTION1", "ACTION2"],
                "last_action_call_result": {},
                "last_action_result": {},
                "death_ledger": {"attempts": []},
            },
            action_handler=handler,
        )
        return response, calls

    def test_missing_prediction_on_batch_costs_no_action(self) -> None:
        response, calls = self._run("action(['ACTION1', 'ACTION2'])")
        self.assertEqual(calls, [])
        self.assertIn(
            "prediction required for a multi-action queue",
            response["error"],
        )

    def test_single_exploratory_action_may_omit_prediction(self) -> None:
        response, calls = self._run("action('ACTION1')")
        self.assertEqual(calls, ["ACTION1"])
        self.assertEqual(response["error"], "")
        summary = response["action_results"][-1]["prediction_gate_summary"]
        self.assertEqual(summary["mode"], "exploratory")

    def test_malformed_later_prediction_costs_no_action(self) -> None:
        response, calls = self._run(
            "action(['ACTION1','ACTION2'], predictions=['change','free text'])"
        )
        self.assertEqual(calls, [])
        self.assertIn("unsupported prediction", response["error"])

    def test_batch_stops_at_first_mismatch(self) -> None:
        response, calls = self._run(
            "action(['ACTION1','ACTION2','ACTION1'], "
            "predictions=['change','change','change'])",
            second_grid=[[1]],
        )
        self.assertEqual(calls, ["ACTION1", "ACTION2"])
        self.assertIn("prediction mismatch at action 2/3", response["error"])
        self.assertEqual(len(response["action_results"]), 2)

    def test_matching_batch_executes_all_steps(self) -> None:
        response, calls = self._run(
            "action(['ACTION1','ACTION2'], predictions=['change','noop'])",
            second_grid=[[1]],
        )
        self.assertEqual(calls, ["ACTION1", "ACTION2"])
        self.assertEqual(response["error"], "")
        self.assertEqual(
            response["action_results"][-1]["prediction_gate_summary"],
            {"requested_count": 2, "executed_count": 2, "all_ok": True},
        )

    def test_matching_noop_allows_one_recovery_step(self) -> None:
        calls: list[str] = []

        def handler(actions: list[dict], **_kwargs) -> dict:
            calls.append(str(actions[0]["action"]))
            result = {
                "executed": True,
                "action_num": len(calls),
                "level": 1,
                "state": "PLAYING",
                "valid_actions": ["ACTION1", "ACTION2"],
                "board_changed": False,
                "gameplay_changed": False,
                "done": False,
                "level_completed": False,
                "game_over": False,
                "run_complete": False,
            }
            return {
                "action_result": result,
                "state": {
                    "current_frame": self._frame([[0]], len(calls)),
                    "history": [],
                    "valid_actions": ["ACTION1", "ACTION2"],
                    "last_action_call_result": result,
                },
            }

        response = self.sandbox.run_sandboxed_python(
            code=(
                "action(['ACTION1','ACTION2'], "
                "predictions=['noop','noop'])"
            ),
            timeout_seconds=10,
            initial_state={
                "current_frame": self._frame([[0]], 0),
                "history": [],
                "valid_actions": ["ACTION1", "ACTION2"],
                "last_action_call_result": {},
            },
            action_handler=handler,
        )
        self.assertEqual(calls, ["ACTION1", "ACTION2"])
        self.assertEqual(response["error"], "")

    def test_hud_only_stops_remaining_queue(self) -> None:
        calls: list[str] = []

        def handler(actions: list[dict], **_kwargs) -> dict:
            calls.append(str(actions[0]["action"]))
            result = {
                "executed": True,
                "action_num": len(calls),
                "level": 1,
                "state": "PLAYING",
                "valid_actions": ["ACTION1", "ACTION2"],
                "board_changed": True,
                "gameplay_changed": False,
                "done": False,
                "level_completed": False,
                "game_over": False,
                "run_complete": False,
            }
            return {
                "action_result": result,
                "state": {
                    "current_frame": self._frame([[1]], len(calls)),
                    "history": [],
                    "valid_actions": ["ACTION1", "ACTION2"],
                    "last_action_call_result": result,
                },
            }

        response = self.sandbox.run_sandboxed_python(
            code=(
                "action(['ACTION1','ACTION2'], "
                "predictions=['noop','noop'])"
            ),
            timeout_seconds=10,
            initial_state={
                "current_frame": self._frame([[0]], 0),
                "history": [],
                "valid_actions": ["ACTION1", "ACTION2"],
                "last_action_call_result": {},
            },
            action_handler=handler,
        )
        self.assertEqual(calls, ["ACTION1"])
        self.assertIn("hud_only unproductive barrier", response["error"])


class PredictionGateMetricsTests(unittest.TestCase):
    def test_runtime_state_paths_get_separate_metric_files(self) -> None:
        code = f"""
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, {str(VENDOR)!r})
sys.path.insert(0, {str(ROOT)!r})
from inference.agent import tool_agent
from src.arc3_prediction_gate import install
os.environ["ARC3_PREDICTION_GATE"] = "1"
tool_agent.ToolAgent._run_python_tool = lambda *_args, **_kwargs: (
    SimpleNamespace(content="prediction required")
)
root = Path({str(Path('/tmp'))!r})
with __import__("tempfile").TemporaryDirectory() as directory:
    root = Path(directory)
    metrics_dir = root / "prediction_gate_metrics"
    status = install(metrics_dir=metrics_dir)
    artifacts = root / "artifacts"
    for name in (
        "game-a-01234567_tool_runtime_state.json",
        "game-b-89abcdef_tool_runtime_state.json",
    ):
        tool_agent.ToolAgent._run_python_tool(
            object(), artifacts / name, {{}}
        )
    print(json.dumps({{
        "installed": status["installed"],
        "artifact": status["metrics_artifact"],
        "files": sorted(path.name for path in metrics_dir.glob("*.json")),
        "counts": [
            json.loads(path.read_text())["rejected_prediction_calls"]
            for path in sorted(metrics_dir.glob("*.json"))
        ],
    }}))
"""
        completed = subprocess.run(
            [sys.executable, "-c", code],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout.splitlines()[-1])
        self.assertTrue(payload["installed"])
        self.assertEqual(
            payload["files"],
            [
                "game-a-01234567.json",
                "game-b-89abcdef.json",
            ],
        )
        self.assertEqual(payload["counts"], [1, 1])

    def test_install_bridges_queue_policy_into_sandbox(self) -> None:
        code = f"""
import json
import os
import sys
sys.path.insert(0, {str(VENDOR)!r})
sys.path.insert(0, {str(ROOT)!r})
from inference.agent import python_tool_sandbox as sandbox
from src.arc3_prediction_gate import install, run_self_test
os.environ["ARC3_PREDICTION_GATE"] = "1"
os.environ["ARC3_QUEUE_BARRIER_POLICY"] = "any"
status = install()
environment = sandbox._sandbox_env()
print(json.dumps({{
    "status": status,
    "bridge": environment.get("ARC3_QUEUE_BARRIER_POLICY"),
    "self_test": run_self_test(),
}}))
"""
        completed = subprocess.run(
            [sys.executable, "-c", code],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout.splitlines()[-1])
        self.assertTrue(payload["status"]["installed"])
        self.assertEqual(payload["bridge"], "any")
        self.assertTrue(payload["self_test"]["ok"])

    def test_install_preserves_gate_payload_and_writes_metrics(self) -> None:
        from inference.agent import tool_agent

        original = tool_agent.ToolAgent._compact_action_result
        original_run = tool_agent.ToolAgent._run_python_tool
        tool_agent.ToolAgent._run_python_tool = lambda *_args, **_kwargs: (
            SimpleNamespace(content="prediction required")
        )
        previous = os.environ.get("ARC3_PREDICTION_GATE")
        previous_policy = os.environ.get("ARC3_QUEUE_BARRIER_POLICY")
        os.environ["ARC3_PREDICTION_GATE"] = "1"
        os.environ["ARC3_QUEUE_BARRIER_POLICY"] = "hud_only"
        try:
            with tempfile.TemporaryDirectory() as directory:
                status_path = Path(directory) / "status.json"
                metrics_path = Path(directory) / "metrics.json"
                status = install(
                    status_path=status_path,
                    metrics_path=metrics_path,
                )
                self.assertTrue(status["installed"])
                from inference.agent import prompts

                prompt_field = (
                    "PYTHON_ADDENDUM_TAIL"
                    if hasattr(prompts, "PYTHON_ADDENDUM_TAIL")
                    else "PYTHON_ADDENDUM"
                )
                prompt_before = str(getattr(prompts, prompt_field))
                install(
                    status_path=status_path,
                    metrics_path=metrics_path,
                )
                self.assertEqual(
                    str(getattr(prompts, prompt_field)).count(
                        "Prediction-checked action queues"
                    ),
                    prompt_before.count(
                        "Prediction-checked action queues"
                    ),
                )
                self.assertTrue(run_self_test()["ok"])
                compact = tool_agent.ToolAgent._compact_action_result(
                    object(),
                    {
                        "executed": True,
                        "prediction_gate": {
                            "ok": True,
                            "grades": [{"ok": True}],
                        },
                        "prediction_gate_summary": {
                            "requested_count": 1,
                            "executed_count": 1,
                            "all_ok": True,
                        },
                    },
                )
                self.assertTrue(compact["prediction_gate"]["ok"])
                tool_agent.ToolAgent._run_python_tool(
                    object(),
                    Path("."),
                    {},
                )
                metrics = json.loads(metrics_path.read_text())
                self.assertEqual(metrics["action_steps"], 1)
                self.assertEqual(metrics["matched_steps"], 1)
                self.assertEqual(metrics["rejected_prediction_calls"], 1)
                self.assertEqual(metrics["queue_barrier_stops"], 0)
                self.assertEqual(metrics["queue_barrier_policy"], "hud_only")
                self.assertEqual(metrics["executed_coverage"], 1.0)
                self.assertEqual(metrics["overall_coverage"], 0.5)
        finally:
            tool_agent.ToolAgent._compact_action_result = original
            tool_agent.ToolAgent._run_python_tool = original_run
            if previous is None:
                os.environ.pop("ARC3_PREDICTION_GATE", None)
            else:
                os.environ["ARC3_PREDICTION_GATE"] = previous
            if previous_policy is None:
                os.environ.pop("ARC3_QUEUE_BARRIER_POLICY", None)
            else:
                os.environ["ARC3_QUEUE_BARRIER_POLICY"] = previous_policy


if __name__ == "__main__":
    unittest.main()
