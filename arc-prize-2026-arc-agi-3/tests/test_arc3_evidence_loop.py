"""Tests for evidence-loop retrieval adoption telemetry."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from src.arc3_evidence_loop import (
    CacheSafeEvidencePlaybook,
    EvidenceLoopConfig,
    install,
    run_self_test,
    summarize_retrieval_text,
)
from src.arc3_episodic_controller import EpisodicConfig, EpisodicStore


class EvidenceLoopTests(unittest.TestCase):
    def test_summarizes_helpers_evidence_facts_and_actions(self) -> None:
        report = summarize_retrieval_text(
            "history_search(action='UP')\n"
            "inspect_frame('T000123')\n"
            "PB0002 says T000124 changed\n"
            "action([{'action': 'UP'}])"
        )
        self.assertEqual(report["helper_counts"]["history_search"], 1)
        self.assertEqual(report["helper_counts"]["inspect_frame"], 1)
        self.assertEqual(
            report["evidence_refs"],
            ["T000123", "T000124"],
        )
        self.assertEqual(report["fact_refs"], ["PB0002"])
        self.assertTrue(report["action_call_present"])
        self.assertTrue(report["retrieval_present"])

    def test_self_test_passes(self) -> None:
        self.assertTrue(run_self_test()["ok"])

    def test_install_tracks_retrieval_turn_and_effect(self) -> None:
        class Store:
            def __init__(self) -> None:
                self.session_name = "game-a"
                self.events: list[dict] = []

            def load_events(self):
                return list(self.events)

        class Playbook:
            def __init__(self) -> None:
                self.force_renders = 0
                self.data = {
                    "facts": [
                        {"fact_id": "PB0001"},
                    ]
                }
                self.notices = [
                    {"level": 2, "reason": "level_changed"}
                ]

            def active_facts(self):
                return [{"fact_id": "PB0001"}]

            def consume_transition_notice_detail(self):
                return self.notices.pop(0) if self.notices else None

            def force_render(self, _config):
                self.force_renders += 1
                self.last_render_config = _config

            def stats_snapshot(self):
                return {
                    "updates": 2,
                    "accepted": 1,
                    "reinforced": 1,
                    "rejected": 1,
                    "forced_refreshes": self.force_renders,
                }

        class Controller(SimpleNamespace):
            def refresh_system_prompt(self, _agent):
                self.prompt_refreshes += 1

        store = Store()
        store.events_recovery = {"discarded_lines": 2}
        controller = Controller(
            store=store,
            playbook=Playbook(),
            config=EpisodicConfig(),
            prompt_refreshes=2,
            prompt_fallbacks=1,
        )

        class ToolAgent:
            _history_messages: list[dict] = []
            evicted = 0

            def __init__(self) -> None:
                self._episodic_controller = controller
                self._history_messages = []

            def analyze(self, state_path=None):
                self._history_messages.append(
                    {
                        "role": "assistant",
                        "content": (
                            "history_search(action='UP')\n"
                            "inspect_frame('T000001')\n"
                            "PB0001 PB9999 action([{'action':'UP'}])"
                        ),
                    }
                )
                store.events.append(
                    {
                        "action": "UP",
                        "effect": "gameplay_change",
                        "gameplay_changed": True,
                    }
                )
                return "ok"

            def _build_user_prompt(self):
                return "base user prompt"

            def _note_history_evicted(self):
                type(self).evicted += 1

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = EvidenceLoopConfig(metrics_root=str(root / "metrics"))
            status_path = root / "status.json"
            with patch(
                "src.arc3_evidence_loop.episodic.install",
                return_value={
                    "installed": True,
                    "enabled": True,
                    "reason": "patched",
                },
            ) as episodic_install:
                status = install(
                    ToolAgent,
                    lambda _: (None, []),
                    status_path=status_path,
                    config=config,
                )
            self.assertTrue(status["evidence_loop"]["installed"])
            factory = episodic_install.call_args.kwargs["playbook_factory"]
            self.assertIs(factory, CacheSafeEvidencePlaybook)
            agent = ToolAgent()
            prompt = agent._build_user_prompt()
            self.assertIn("CACHE-SAFE PLAYBOOK TRANSITION", prompt)
            self.assertIn("entered level 2", prompt)
            self.assertNotIn(
                "CACHE-SAFE PLAYBOOK TRANSITION",
                agent._build_user_prompt(),
            )
            agent.analyze(root / "game-a_tool_runtime_state.json")
            metrics_path = root / "metrics" / "game-a.json"
            payload = json.loads(metrics_path.read_text(encoding="utf-8"))
            metrics = payload["metrics"]
            self.assertEqual(metrics["turns"], 1)
            self.assertEqual(metrics["retrieval_turns"], 1)
            self.assertEqual(
                metrics["retrieval_turn_with_action_call"],
                1,
            )
            self.assertEqual(
                metrics["retrieval_turn_with_gameplay_change"],
                1,
            )
            self.assertEqual(metrics["active_fact_count"], 1)
            self.assertEqual(metrics["playbook_updates"], 2)
            self.assertEqual(metrics["playbook_reinforced"], 1)
            self.assertEqual(metrics["events_file_recoveries"], 1)
            self.assertEqual(metrics["events_file_discarded_lines"], 2)
            self.assertEqual(metrics["unknown_fact_refs"], 1)
            usage = metrics["fact_usage"]["PB0001"]
            self.assertEqual(usage["citations"], 1)
            self.assertEqual(usage["action_turns"], 1)
            self.assertEqual(usage["transition_turns"], 1)
            self.assertEqual(usage["gameplay_change_turns"], 1)
            self.assertEqual(usage["level_completion_turns"], 0)
            self.assertEqual(usage["positive_turns"], 1)
            self.assertEqual(usage["noop_or_hud_turns"], 0)
            shadow = metrics["fact_utility_shadow"]["PB0001"]
            self.assertEqual(shadow["observed_effect_turns"], 1)
            self.assertFalse(shadow["eligible_for_future_ranking"])
            self.assertFalse(shadow["behavior_change_applied"])
            agent.analyze(root / "game-a_tool_runtime_state.json")
            agent.analyze(root / "game-a_tool_runtime_state.json")
            payload = json.loads(metrics_path.read_text(encoding="utf-8"))
            shadow = payload["metrics"]["fact_utility_shadow"]["PB0001"]
            self.assertEqual(shadow["observed_effect_turns"], 3)
            self.assertTrue(shadow["eligible_for_future_ranking"])
            self.assertFalse(shadow["behavior_change_applied"])
            agent._note_history_evicted()
            payload = json.loads(metrics_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["metrics"]["context_trims"], 1)
            self.assertEqual(
                payload["metrics"]["playbook_forced_refreshes"],
                1,
            )
            self.assertEqual(controller.playbook.force_renders, 1)
            self.assertIsInstance(
                controller.playbook.last_render_config,
                EpisodicConfig,
            )
            self.assertEqual(controller.prompt_refreshes, 3)
            self.assertEqual(ToolAgent.evicted, 1)

    def test_disabled_loop_does_not_touch_tool_agent(self) -> None:
        class ToolAgent:
            pass

        status = install(
            ToolAgent,
            lambda _: (None, []),
            config=EvidenceLoopConfig(enabled=False),
        )
        self.assertFalse(status["installed"])
        self.assertFalse(hasattr(ToolAgent, "_evidence_loop_installed"))


class CacheSafeEvidencePlaybookTests(unittest.TestCase):
    @staticmethod
    def _store(directory: str, transitions: int = 2) -> EpisodicStore:
        store = EpisodicStore(Path(directory), "gtest")
        history = []
        for index in range(1, transitions + 1):
            grid = [[0, 0], [0, 0]]
            grid[index % 2][index % 2] = 1
            transition = SimpleNamespace(
                action="UP" if index % 2 else "DOWN",
                frame=SimpleNamespace(grid=grid, step=index, level=1),
                result={"gameplay_changed": True},
            )
            history.append(transition)
            store.sync(transition.frame, history)
        return store

    def test_prompt_block_changes_only_after_forced_render(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = self._store(directory)
            playbook = CacheSafeEvidencePlaybook(store)
            config = EpisodicConfig(max_verified_facts=6, max_assumed_facts=2)
            playbook.apply_updates(
                "PLAYBOOK VERIFIED: verified rule | "
                "evidence=T000001 | scope=level"
            )
            committed = playbook.render(config)
            playbook.apply_updates(
                "PLAYBOOK ASSUMED: later hypothesis | scope=level"
            )
            self.assertEqual(playbook.render(config), committed)
            refreshed = playbook.force_render(config)
            self.assertNotEqual(refreshed, committed)
            self.assertIn("later hypothesis", refreshed)
            self.assertEqual(
                playbook.stats_snapshot()["forced_refreshes"],
                1,
            )

    def test_trim_time_effect_digest_is_bounded_and_cached(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = self._store(directory)
            playbook = CacheSafeEvidencePlaybook(store)
            config = EpisodicConfig(max_prompt_chars=2_000)
            environment = {
                "ARC3_EPISODIC_EFFECT_DIGEST": "1",
                "ARC3_EPISODIC_EFFECT_DIGEST_EVENTS": "8",
                "ARC3_EPISODIC_EFFECT_DIGEST_CHARS": "320",
            }
            with patch.dict("os.environ", environment, clear=False):
                committed = playbook.render(config)
                self.assertEqual(playbook.render(config), committed)
                playbook.note_level(2)
                next_level = playbook.force_render(config)
            self.assertIn("Recent action effects at trim", committed)
            self.assertIn("T000002", committed)
            self.assertIn("DOWN -> hud_only", committed)
            self.assertNotIn("Recent action effects at trim", next_level)
            self.assertLessEqual(len(committed), config.max_prompt_chars)
            stats = playbook.stats_snapshot()
            self.assertEqual(stats["effect_digest_renders"], 1)
            self.assertEqual(stats["effect_digest_events"], 1)
            self.assertGreater(stats["effect_digest_chars"], 0)

    def test_effect_digest_can_be_disabled(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = self._store(directory)
            playbook = CacheSafeEvidencePlaybook(store)
            with patch.dict(
                "os.environ",
                {"ARC3_EPISODIC_EFFECT_DIGEST": "0"},
                clear=False,
            ):
                rendered = playbook.force_render(
                    EpisodicConfig(max_prompt_chars=2_000)
                )
            self.assertNotIn("Recent action effects at trim", rendered)
            self.assertEqual(
                playbook.stats_snapshot()["effect_digest_renders"],
                0,
            )

    def test_state_effect_hint_is_advisory_bounded_and_one_shot(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = EpisodicStore(Path(directory), "hint")
            rows = [
                {
                    "evidence_id": "T000001",
                    "index": 0,
                    "action": "UP",
                    "level_before": 1,
                    "level_after": 1,
                    "before_frame_hash": "state-s",
                    "after_frame_hash": "state-a",
                    "effect": "gameplay_change",
                },
                {
                    "evidence_id": "T000002",
                    "index": 1,
                    "action": "DOWN",
                    "level_before": 1,
                    "level_after": 1,
                    "before_frame_hash": "state-a",
                    "after_frame_hash": "state-s",
                    "effect": "noop",
                },
                {
                    "evidence_id": "T000003",
                    "index": 2,
                    "action": "LEFT",
                    "level_before": 1,
                    "level_after": 1,
                    "before_frame_hash": "state-s",
                    "after_frame_hash": "state-s",
                    "effect": "noop",
                },
            ]
            store.events_path.write_text(
                "".join(json.dumps(row) + "\n" for row in rows),
                encoding="utf-8",
            )
            playbook = CacheSafeEvidencePlaybook(store)
            config = EvidenceLoopConfig(
                state_effect_hint=True,
                state_effect_hint_actions=3,
                state_effect_hint_chars=320,
            )
            hint = playbook.consume_state_effect_hint(config)
            self.assertIn("CURRENT-STATE ACTION EFFECT MEMORY", hint)
            self.assertIn("UP -> progress", hint)
            self.assertIn("LEFT -> known noop", hint)
            self.assertIn("Advisory only", hint)
            self.assertLessEqual(len(hint), 320)
            self.assertEqual(
                playbook.consume_state_effect_hint(config),
                "",
            )
            stats = playbook.stats_snapshot()
            self.assertEqual(stats["state_effect_hint_renders"], 1)
            self.assertEqual(
                stats["state_effect_hint_success_actions"],
                1,
            )
            self.assertEqual(
                stats["state_effect_hint_noop_actions"],
                1,
            )

    def test_reload_invalidates_plan_from_another_level(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = self._store(directory)
            playbook = CacheSafeEvidencePlaybook(store)
            playbook.apply_updates(
                "PLAYBOOK PLAN: level-one continuation"
            )
            self.assertEqual(playbook.data["plan_level"], 1)

            store.current_level = 2
            reloaded = CacheSafeEvidencePlaybook(store)
            self.assertNotIn("plan", reloaded.data)
            self.assertEqual(
                reloaded.data["previous_plan_reason"],
                "loaded_stale_plan",
            )
            delta = reloaded.consume_delta(EvidenceLoopConfig())
            self.assertIn(
                "previous plan was cleared (loaded_stale_plan)",
                delta,
            )
            self.assertEqual(
                reloaded.stats_snapshot()["plan_demotions"],
                1,
            )

    def test_malformed_playbook_fails_open_with_backup(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = EpisodicStore(Path(directory), "corrupt")
            store.playbook_path.write_text("{not-json", encoding="utf-8")
            playbook = CacheSafeEvidencePlaybook(store)
            self.assertEqual(playbook.data["facts"], [])
            self.assertEqual(
                playbook.data["_load_sanitization"]["status"],
                "recovered_corrupt_json",
            )
            self.assertTrue(
                list(store.playbook_path.parent.glob("*.corrupt.*.bak"))
            )
            self.assertEqual(
                playbook.stats_snapshot()["load_recoveries"],
                1,
            )

        with tempfile.TemporaryDirectory() as directory:
            store = EpisodicStore(Path(directory), "sanitize")
            store.playbook_path.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "facts": [
                            "bad",
                            {
                                "fact_id": "PB0002",
                                "claim": "Recovered   fact",
                                "status": "verified",
                                "scope": "level",
                                "evidence": [],
                                "created_level": "bad",
                                "support_count": 0,
                                "active": True,
                            },
                            {
                                "fact_id": "PB0002",
                                "claim": "duplicate id",
                                "status": "assumed",
                                "scope": "level",
                                "active": True,
                            },
                        ],
                        "next_id": 0,
                        "plan": "   ",
                    }
                ),
                encoding="utf-8",
            )
            playbook = CacheSafeEvidencePlaybook(store)
            self.assertEqual(len(playbook.data["facts"]), 1)
            fact = playbook.data["facts"][0]
            self.assertEqual(fact["claim"], "Recovered fact")
            self.assertEqual(fact["status"], "assumed")
            self.assertEqual(fact["created_level"], 0)
            self.assertEqual(fact["support_count"], 1)
            self.assertEqual(playbook.data["next_id"], 3)
            stats = playbook.stats_snapshot()
            self.assertEqual(stats["load_recoveries"], 1)
            self.assertEqual(stats["load_dropped_facts"], 2)
            self.assertEqual(stats["load_downgraded_facts"], 1)
            self.assertTrue(
                list(store.playbook_path.parent.glob("*.sanitized.*.bak"))
            )
            self.assertEqual(playbook.active_facts(), [])
            backup_count = len(
                list(store.playbook_path.parent.glob("*.sanitized.*.bak"))
            )
            reloaded = CacheSafeEvidencePlaybook(store)
            self.assertNotIn("_load_sanitization", reloaded.data)
            self.assertEqual(
                len(
                    list(
                        store.playbook_path.parent.glob(
                            "*.sanitized.*.bak"
                        )
                    )
                ),
                backup_count,
            )

    def test_playbook_repair_does_not_overwrite_without_backup(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = EpisodicStore(Path(directory), "no-backup")
            original = '{"facts": ['
            store.playbook_path.write_text(original, encoding="utf-8")
            with patch(
                "src.arc3_episodic_controller.shutil.copy2",
                side_effect=OSError("disk unavailable"),
            ):
                playbook = CacheSafeEvidencePlaybook(store)
                playbook.apply_updates(
                    "PLAYBOOK ASSUMED: cannot persist safely | scope=level"
                )
            self.assertEqual(
                store.playbook_path.read_text(encoding="utf-8"),
                original,
            )
            stats = playbook.stats_snapshot()
            self.assertEqual(stats["load_repair_blocked"], 1)
            self.assertGreaterEqual(stats["save_suppressed"], 1)

    def test_playbook_save_error_is_nonfatal_and_retryable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = self._store(directory)
            playbook = CacheSafeEvidencePlaybook(store)
            with patch(
                "src.arc3_evidence_loop.episodic.save_playbook",
                side_effect=OSError("disk unavailable"),
            ):
                result = playbook.apply_updates(
                    "PLAYBOOK ASSUMED: retained in memory | scope=level"
                )
            self.assertEqual(result["accepted"], 1)
            self.assertEqual(
                playbook.stats_snapshot()["save_errors"],
                1,
            )
            self.assertFalse(store.playbook_path.exists())

            playbook.apply_updates(
                "PLAYBOOK ASSUMED: persisted after retry | scope=level"
            )
            persisted = json.loads(
                store.playbook_path.read_text(encoding="utf-8")
            )
            self.assertEqual(len(persisted["facts"]), 2)
            self.assertEqual(
                playbook.stats_snapshot()["save_errors"],
                1,
            )

    def test_level_transition_demotes_once_and_queues_one_notice(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = self._store(directory)
            playbook = CacheSafeEvidencePlaybook(store)
            config = EpisodicConfig()
            playbook.apply_updates(
                "PLAYBOOK VERIFIED: level rule | "
                "evidence=T000001 | scope=level\n"
                "PLAYBOOK ASSUMED: game rule | scope=game\n"
                "PLAYBOOK PLAN: level-one route"
            )
            committed = playbook.render(config)
            playbook.note_level(2)
            facts = {
                fact["claim"]: fact for fact in playbook.active_facts()
            }
            self.assertEqual(facts["level rule"]["status"], "assumed")
            self.assertEqual(
                facts["level rule"]["previous_status"],
                "verified",
            )
            self.assertEqual(
                facts["level rule"]["demoted_reason"],
                "level_changed",
            )
            self.assertEqual(facts["game rule"]["status"], "assumed")
            self.assertNotIn("plan", playbook.data)
            self.assertEqual(
                playbook.data["previous_plan_reason"],
                "level_changed",
            )
            self.assertEqual(playbook.render(config), committed)
            detail = playbook.consume_transition_notice_detail()
            self.assertEqual(
                detail,
                {
                    "level": 2,
                    "reason": "level_changed",
                    "plan_cleared": True,
                },
            )
            self.assertIsNone(
                playbook.consume_transition_notice_detail()
            )
            refreshed = playbook.force_render(config)
            self.assertIn("level rule (level_changed)", refreshed)
            self.assertNotIn("level rule (evidence", refreshed)
            self.assertIn(
                "previous plan was cleared (level_changed)",
                refreshed,
            )
            self.assertEqual(
                playbook.stats_snapshot()["plan_demotions"],
                1,
            )

    def test_reinforcement_refutation_and_plan_are_auditable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = self._store(directory)
            playbook = CacheSafeEvidencePlaybook(store)
            config = EpisodicConfig()
            playbook.apply_updates(
                "PLAYBOOK VERIFIED: stable rule | "
                "evidence=T000001 | scope=level"
            )
            reinforced = playbook.apply_updates(
                "PLAYBOOK VERIFIED: STABLE   RULE | "
                "evidence=T000001,T000001,T000002 | scope=level"
            )
            self.assertEqual(reinforced["reinforced"], 1)
            self.assertEqual(reinforced["accepted"], 1)
            self.assertEqual(len(playbook.data["facts"]), 1)
            fact = playbook.data["facts"][0]
            self.assertEqual(fact["support_count"], 2)
            self.assertEqual(
                fact["evidence"],
                ["T000001", "T000002"],
            )
            rejected = playbook.apply_updates(
                "PLAYBOOK VERIFIED: unsupported | "
                "evidence=T999999 | scope=level"
            )
            self.assertEqual(rejected["rejected"], 1)
            plan = playbook.apply_updates(
                "PLAYBOOK PLAN: test the retained control twice"
            )
            self.assertEqual(plan["plan_updates"], 1)
            retracted = playbook.apply_updates(
                "PLAYBOOK RETRACT: PB0001"
            )
            self.assertEqual(retracted["accepted"], 1)
            repeated_retract = playbook.apply_updates(
                "PLAYBOOK RETRACT: PB0001"
            )
            self.assertEqual(repeated_retract["accepted"], 0)
            self.assertEqual(repeated_retract["redundant"], 1)
            refreshed = playbook.force_render(config)
            self.assertIn("Refuted:", refreshed)
            self.assertIn("Plan: test the retained control twice", refreshed)
            stats = playbook.stats_snapshot()
            self.assertEqual(stats["reinforced"], 1)
            self.assertEqual(stats["rejected"], 1)
            self.assertEqual(stats["plan_updates"], 1)
            self.assertEqual(stats["redundant"], 1)

    def test_prompt_budget_preserves_plan_and_caps_evidence_refs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = self._store(directory, transitions=5)
            playbook = CacheSafeEvidencePlaybook(store)
            evidence = "T000001,T000002,T000003,T000004,T000005"
            updates = [
                f"PLAYBOOK VERIFIED: fact {index} {'X' * 120} | "
                f"evidence={evidence} | scope=level"
                for index in range(1, 7)
            ]
            updates.append("PLAYBOOK PLAN: preserve this critical plan")
            playbook.apply_updates("\n".join(updates))

            rendered = playbook.force_render(
                EpisodicConfig(
                    max_verified_facts=6,
                    max_assumed_facts=0,
                    max_prompt_chars=900,
                    fact_chars=140,
                )
            )
            self.assertIn("Plan: preserve this critical plan", rendered)
            self.assertIn("T000003,T000004,T000005", rendered)
            self.assertNotIn("evidence T000001", rendered)
            self.assertNotIn("T000001,T000002", rendered)
            self.assertTrue(
                rendered.endswith("=== END EVIDENCE-LINKED PLAYBOOK ===")
            )
            self.assertLessEqual(len(rendered), 900)
            stats = playbook.stats_snapshot()
            self.assertGreater(stats["fact_prompt_lines_rendered"], 0)
            self.assertGreater(stats["fact_prompt_lines_dropped"], 0)
            self.assertGreater(
                stats["fact_prompt_evidence_refs_omitted"],
                0,
            )

    def test_bounded_prompt_retains_durable_and_supported_facts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = self._store(directory)
            playbook = CacheSafeEvidencePlaybook(store)
            updates = [
                "PLAYBOOK VERIFIED: durable game rule | "
                "evidence=T000001 | scope=game",
                "PLAYBOOK VERIFIED: reinforced level rule | "
                "evidence=T000001 | scope=level",
            ]
            updates.extend(
                f"PLAYBOOK VERIFIED: recent level rule {index} | "
                "evidence=T000002 | scope=level"
                for index in range(1, 6)
            )
            playbook.apply_updates("\n".join(updates))
            playbook.apply_updates(
                "PLAYBOOK VERIFIED: reinforced level rule | "
                "evidence=T000001,T000002 | scope=level"
            )

            rendered = playbook.force_render(
                EpisodicConfig(
                    max_verified_facts=3,
                    max_assumed_facts=0,
                    max_prompt_chars=2_000,
                )
            )
            self.assertIn("PB0001", rendered)
            self.assertIn("PB0002", rendered)
            self.assertIn("recent level rule 5", rendered)
            self.assertNotIn("PB0003", rendered)
            self.assertNotIn("PB0004", rendered)
            stats = playbook.stats_snapshot()
            self.assertEqual(stats["fact_ranking_candidates"], 7)
            self.assertEqual(stats["durable_fact_selections"], 1)
            self.assertEqual(stats["fact_ranking_rescues"], 2)

    def test_reset_demotes_level_fact_but_preserves_refutation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = self._store(directory)
            playbook = CacheSafeEvidencePlaybook(store)
            playbook.apply_updates(
                "PLAYBOOK VERIFIED: keep hypothesis | "
                "evidence=T000001 | scope=level\n"
                "PLAYBOOK VERIFIED: known bad | "
                "evidence=T000002 | scope=level\n"
                "PLAYBOOK PLAN: reset-sensitive plan"
            )
            playbook.apply_updates("PLAYBOOK RETRACT: PB0002")
            self.assertEqual(playbook.note_reset("T000002"), 1)
            facts = {
                fact["claim"]: fact for fact in playbook.data["facts"]
            }
            self.assertEqual(facts["keep hypothesis"]["status"], "assumed")
            self.assertEqual(
                facts["keep hypothesis"]["previous_status"],
                "verified",
            )
            self.assertFalse(facts["known bad"]["active"])
            self.assertEqual(facts["known bad"]["status"], "refuted")
            self.assertNotIn("plan", playbook.data)
            self.assertEqual(
                playbook.data["previous_plan_reason"],
                "reset_experiment_boundary",
            )
            detail = playbook.consume_transition_notice_detail()
            self.assertEqual(
                detail,
                {
                    "level": 1,
                    "reason": "reset_experiment_boundary",
                    "plan_cleared": True,
                },
            )
            playbook.apply_updates(
                "PLAYBOOK PLAN: fresh plan after reset"
            )
            self.assertEqual(
                playbook.data["plan"],
                "fresh plan after reset",
            )
            self.assertEqual(playbook.data["plan_status"], "current")

    def test_active_delta_is_immediate_bounded_and_one_shot(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = self._store(directory)
            playbook = CacheSafeEvidencePlaybook(store)
            config = EvidenceLoopConfig(active_delta_chars=320)
            playbook.apply_updates(
                "PLAYBOOK VERIFIED: movement rule | "
                "evidence=T000001 | scope=level"
            )
            first = playbook.consume_delta(config)
            self.assertIn("ACTIVE EVIDENCE DELTA", first)
            self.assertIn("PB0001", first)
            self.assertIn("VERIFIED", first)
            self.assertLessEqual(len(first), 320)
            self.assertEqual(playbook.consume_delta(config), "")

            playbook.apply_updates(
                "PLAYBOOK VERIFIED: movement rule | "
                "evidence=T000001,T000002 | scope=level\n"
                "PLAYBOOK PLAN: test the retained transition"
            )
            second = playbook.consume_delta(config)
            self.assertEqual(second.count("PB0001"), 1)
            self.assertIn(
                "Plan: test the retained transition",
                second,
            )
            stats = playbook.stats_snapshot()
            self.assertEqual(stats["active_delta_emissions"], 2)
            self.assertEqual(stats["active_delta_facts"], 2)

            playbook.apply_updates(
                "PLAYBOOK ASSUMED: disabled update | scope=level"
            )
            self.assertEqual(
                playbook.consume_delta(
                    EvidenceLoopConfig(active_delta=False)
                ),
                "",
            )


if __name__ == "__main__":
    unittest.main()
