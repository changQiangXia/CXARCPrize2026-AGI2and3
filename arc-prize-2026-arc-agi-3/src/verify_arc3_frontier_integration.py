"""Integration self-test for the complete local frontier controller stack."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "research" / "work" / "dprime-base" / "ARC3-Inference"
if str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _frame(grid: list[list[int]], step: int) -> SimpleNamespace:
    return SimpleNamespace(grid=tuple(tuple(row) for row in grid), step=step, level=1)


def main() -> None:
    os.environ["ARC3_PREDICTION_GATE"] = "1"
    os.environ["ARC3_EPISODIC_MEMORY"] = "1"
    os.environ["ARC3_RUNTIME_POSTPROCESS"] = "1"
    from src import (
        arc3_episodic_controller,
        arc3_prediction_gate,
        arc3_runtime_postprocess,
    )

    class FakeAgent:
        def __init__(self) -> None:
            self._history_messages: list[dict] = []
            self._last_step_summary = None
            self._current_valid_actions = ["UP"]
            self._step_env_callback = self._step
            self._prompt = ""
            self._fallback_step_calls = 0
            self._system_prompt = "BASE SYSTEM PROMPT"

        def _ensure_session(self, _state_path: Path) -> None:
            return

        def _build_user_prompt(self, *_args, **_kwargs) -> str:
            return "BASE PROMPT"

        def _note_history_evicted(self) -> None:
            return

        def _normalize_python_actions(self, value):
            if isinstance(value, str):
                return [{"action": value}]
            if isinstance(value, dict):
                return [value]
            return list(value)

        def _compact_action_result(self, raw):
            return {
                "executed": bool(raw.get("executed")),
                "executed_actions": ["UP"],
                "gameplay_changed": bool(raw.get("gameplay_changed")),
                "board_changed": bool(raw.get("board_changed")),
                "level": 1,
                "action_num": 1,
            }

        def _action_guard_hook(
            self,
            grid,
            action_name,
            action_data,
            level=None,
            remaining=None,
        ):
            return None

        def _step(self, payload):
            self._fallback_step_calls += 1
            return {
                "executed": True,
                "gameplay_changed": True,
                "board_changed": True,
                "valid_actions": ["ACTION1"],
            }

        def analyze(
            self,
            state_path,
            action_num,
            valid_actions=None,
            **_kwargs,
        ):
            self._prompt = self._build_user_prompt(
                action_num,
                valid_actions=valid_actions,
            )
            self._history_messages.append(
                {
                    "role": "assistant",
                    "content": (
                        "PLAYBOOK VERIFIED: UP changes the gameplay board | "
                        "evidence=T000001 | scope=level"
                    ),
                }
            )
            time.sleep(0.02)
            return {"ok": True}

    history = [
        SimpleNamespace(
            action="UP",
            frame=_frame([[0, 1], [0, 0]], 1),
            result={"gameplay_changed": True},
        )
    ]

    def load_state(_path):
        return _frame([[0, 1], [0, 0]], 1), history

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        state_path = root / "game" / "tool_runtime_state.json"
        state_path.parent.mkdir(parents=True)
        state_path.write_text("{}", encoding="utf-8")
        prediction = arc3_prediction_gate.install(
            status_path=root / "prediction.json",
            metrics_path=root / "prediction_metrics.json",
        )
        prediction_test = arc3_prediction_gate.run_self_test()
        episodic = arc3_episodic_controller.install(
            FakeAgent,
            load_state,
            strict=True,
            config=arc3_episodic_controller.EpisodicConfig(
                store_root=str(root / "episodic"),
                metrics_root=str(root / "episodic_metrics"),
            ),
        )
        runtime = arc3_runtime_postprocess.install(
            FakeAgent,
            strict=True,
            config=arc3_runtime_postprocess.RuntimeConfig(
                first_action_deadline_seconds=1800.0,
                max_no_action_turns=2,
                first_action_guard=True,
            ),
            status_path=root / "runtime.json",
        )
        agent = FakeAgent()
        result = agent.analyze(
            state_path,
            0,
            valid_actions=["ACTION1"],
        )
        agent._history_messages.clear()
        agent._note_history_evicted()
        second_result = agent.analyze(
            state_path,
            0,
            valid_actions=["ACTION1"],
        )
        controller = agent._episodic_controller
        playbook_path = controller.store.playbook_path
        playbook = json.loads(playbook_path.read_text(encoding="utf-8"))
        metrics = json.loads((root / "runtime.json").read_text(encoding="utf-8"))
        checks = {
            "prediction_gate_installed": bool(prediction.get("installed")),
            "prediction_self_test": bool(prediction_test.get("ok")),
            "episodic_installed": bool(episodic.get("installed")),
            "frontier_graph_installed": (
                "frontier_graph"
                in str(episodic.get("sandbox_search") or "")
            ),
            "runtime_installed": bool(runtime.get("installed")),
            "sandbox_process_cleanup": bool(
                runtime.get("sandbox_process_cleanup", {}).get("installed")
            ),
            "analysis_result_preserved": result == {"ok": True},
            "second_analysis_result_preserved": (
                second_result == {"ok": True}
            ),
            "playbook_prompt_injected": (
                "EVIDENCE-LINKED PLAYBOOK" in agent._system_prompt
            ),
            "playbook_not_duplicated_per_user_turn": (
                "EVIDENCE-LINKED PLAYBOOK" not in agent._prompt
            ),
            "verified_fact_persisted": any(
                fact.get("claim") == "UP changes the gameplay board"
                and fact.get("evidence") == ["T000001"]
                for fact in playbook.get("facts", [])
            ),
            "verified_fact_survives_context_eviction": (
                "UP changes the gameplay board"
                in agent._system_prompt
            ),
            "episodic_event_ledger": (
                len(controller.store.load_events()) == 1
                and controller.store.load_events()[0]["evidence_id"] == "T000001"
            ),
            "first_action_fallback": (
                metrics.get("metrics", {}).get("first_action_fallbacks") == 1
                and agent._fallback_step_calls == 1
            ),
            "no_action_turn_breaker": (
                metrics.get("metrics", {}).get("no_action_turns") == 0
            ),
        }
        report = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "schema_version": 1,
            "checks": checks,
            "ok": all(checks.values()),
            "prediction": prediction,
            "prediction_self_test": prediction_test,
            "episodic": episodic,
            "runtime": runtime,
        }
        output = ROOT / "research" / "ARC3_FRONTIER_INTEGRATION.json"
        output.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(report, indent=2, sort_keys=True))
        if not report["ok"]:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
