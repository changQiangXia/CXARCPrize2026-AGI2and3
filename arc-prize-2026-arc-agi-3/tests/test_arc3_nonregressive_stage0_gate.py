"""Tests for the ARC3 nonregressive matched Stage-0 gate."""

from __future__ import annotations

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from src.arc3_lab.experiments import RunRecord
from src.arc3_lab.panels import PanelRegistry
from src.arc3_nonregressive_stage0_gate import (
    build_from_dirs,
    evaluate_stage0,
    model_activity_checks,
    profile_checks,
    server_health_checks,
    startup_preflight_checks,
    staged_retry_telemetry,
)


def _write_profile(
    root: Path,
    profile: str,
    settings: dict[str, str],
    *,
    triggered: bool = False,
) -> None:
    (root / "composite_profile_status.json").write_text(
        json.dumps(
            {
                "profile": profile,
                "settings": settings,
            }
        )
    )
    (root / "composite_circuit_breaker_status.json").write_text(
        json.dumps(
            {
                "installed": True,
                "triggered": triggered,
                "fallback_count": int(triggered),
            }
        )
    )


def _records(
    panel,
    *,
    levels: int = 1,
    actions: int = 20,
    tokens: int = 0,
) -> list[RunRecord]:
    return [
        RunRecord(
            game_id=game,
            pass_id="p0",
            score=float(levels),
            levels_completed=levels,
            number_of_levels=5,
            actions=actions,
            completion_tokens=tokens,
            wallclock_seconds=10.0,
            state="WIN" if levels else "LOSE",
        )
        for game in panel.games
    ]


def _write_benchmark(
    root: Path,
    panel,
    *,
    level1_actions: int = 20,
    total_actions: int = 20,
    generated_tokens_per_action: int = 0,
) -> None:
    game_runs = []
    for game in panel.games:
        game_runs.append(
            {
                "game_id": f"{game}-fixture",
                "number_of_levels": 3,
                "base_actions_per_level": [20, 20, 20],
                "actions_per_level": [level1_actions],
                "levels_completed": 1,
                "final_score": 100.0,
                "state": "WIN",
                "history": [
                    {
                        "action": {"id": "ACTION1", "data": {}},
                        "generated_tokens": generated_tokens_per_action,
                        "wallclock_seconds": 1.0,
                    }
                    for _ in range(total_actions)
                ],
            }
        )
    (root / "benchmark.json").write_text(
        json.dumps(
            {
                "label": "stage0-fixture",
                "n_passes": 1,
                "game_runs": game_runs,
            }
        )
    )


def _write_server_health(root: Path, *, ready: bool = True) -> None:
    (root / "server_health.json").write_text(
        json.dumps(
            {
                "ready": ready,
                "phase": "ready" if ready else "startup_timeout",
                "elapsed_seconds": 900.0 if ready else 3300.0,
                "last_error": "" if ready else "timeout",
            }
        )
    )


def _write_startup_preflight(
    root: Path,
    *,
    status: str = "ready",
    gpu_rows: list[str] | None = None,
    target_fingerprint: str = "target-fixture",
    draft_fingerprint: str = "draft-fixture",
) -> None:
    rows = gpu_rows or [
        "NVIDIA RTX PRO 6000 Blackwell Server Edition, 97887 MiB, 580.0"
    ]
    (root / "startup_preflight.json").write_text(
        json.dumps(
            {
                "status": status,
                "ready": status == "ready",
                "gpu": {
                    "expected_count": 1,
                    "rows": rows,
                },
                "target_model": {
                    "asset_fingerprint": target_fingerprint,
                    "shard_count": 2,
                    "shard_bytes": 32,
                    "shards": [
                        {"path": "a.safetensors", "bytes": 16},
                        {"path": "b.safetensors", "bytes": 16},
                    ],
                },
                "draft_model": {
                    "asset_fingerprint": draft_fingerprint,
                    "shard_count": 1,
                    "shard_bytes": 16,
                    "shards": [
                        {"path": "draft.safetensors", "bytes": 16}
                    ],
                },
                "wheelhouse": {
                    "requirements": {"bytes": 10},
                    "sglang_wheel": {"bytes": 10},
                    "uv_wheel": {"bytes": 10},
                },
                "source_bundle": {"bytes": 10},
            }
        )
    )


def _write_request_logs(root: Path, panel) -> None:
    messages = [
        {
            "role": "tool",
            "content": (
                "{'executed': True, 'action_display': 'UP', "
                "'stop_reason': 'gameplay_changed'}"
            ),
        }
    ]
    for game in panel.games:
        (root / f"{game}-fixture_p0_requests.jsonl").write_text(
            json.dumps({"messages": messages}) + "\n"
        )


def _write_telemetry(
    root: Path,
    panel,
    settings: dict[str, str],
    *,
    stage_checks: int = 1,
) -> None:
    specs = (
        (
            "hypothesis_probe_metrics",
            "ARC3_HYPOTHESIS_PROBE",
            {
                "level1_retry_stage_checks": stage_checks,
                "level1_retry_stage_early_triggers": int(
                    stage_checks > 0
                ),
                "level1_retry_stage_fallbacks": 0,
                "level1_retry_stage_insufficient_history": 0,
                "level1_retry_stage_last_rate": 0.3,
            },
        ),
        (
            "episodic_metrics",
            "ARC3_EPISODIC_MEMORY",
            {"sync_count": 1},
        ),
        (
            "prediction_gate_metrics",
            "ARC3_PREDICTION_GATE",
            {"action_steps": 1, "matched_steps": 1},
        ),
        (
            "evidence_loop_metrics",
            "ARC3_EVIDENCE_LOOP",
            {
                "turns": 1,
                "retrieval_turns": 1,
                "retrieval_turn_with_transition": 1,
                "playbook_fact_ranking_candidates": 1,
                "playbook_durable_fact_selections": 1,
                "playbook_fact_ranking_rescues": 0,
                "playbook_effect_digest_renders": 1,
                "playbook_effect_digest_events": 2,
                "playbook_effect_digest_chars": 100,
                "playbook_fact_prompt_lines_rendered": 2,
                "playbook_fact_prompt_lines_dropped": 0,
                "playbook_fact_prompt_evidence_refs_omitted": 0,
                "playbook_plan_demotions": 1,
                "playbook_plan_clear_notices": 1,
                "playbook_load_recoveries": 0,
                "playbook_load_dropped_facts": 0,
                "playbook_load_downgraded_facts": 0,
                "playbook_load_repair_blocked": 0,
                "playbook_save_suppressed": 0,
                "playbook_save_errors": 0,
                "events_file_recoveries": 0,
                "events_file_discarded_lines": 0,
                "events_file_append_blocked": 0,
                "fact_usage": {
                    "PB0001": {
                        "citations": 1,
                        "action_turns": 1,
                        "transition_turns": 1,
                        "gameplay_change_turns": 1,
                        "level_completion_turns": 0,
                        "positive_turns": 1,
                        "noop_or_hud_turns": 0,
                        "last_cited_at": "2026-10-26T00:00:00Z",
                    }
                },
                "unknown_fact_refs": 0,
                "fact_utility_shadow": {
                    "PB0001": {
                        "smoothed_success_rate": 0.6666666667,
                        "observed_effect_turns": 1,
                        "eligible_for_future_ranking": False,
                        "behavior_change_applied": False,
                    }
                },
                "playbook_state_effect_hint_renders": 1,
                "playbook_state_effect_hint_success_actions": 1,
                "playbook_state_effect_hint_noop_actions": 1,
                "playbook_state_effect_hint_conflicts_skipped": 0,
            },
        ),
    )
    for directory, flag, metrics in specs:
        if str(settings.get(flag, "0")) != "1":
            continue
        target = root / directory
        target.mkdir(parents=True, exist_ok=True)
        for game in panel.games:
            (target / f"{game}-fixture.json").write_text(
                json.dumps({"metrics": metrics})
            )


def _merged_settings() -> dict[str, str]:
    return {
        "ARC3_SOLVED_LEVEL_MEMORY": "1",
        "ARC3_SLM_ACTION_PRIOR": "1",
        "ARC3_SLM_ACTION_PRIOR_RANKER": "bayesian_ucb",
        "ARC3_SLM_ACTION_PRIOR_MIN_TOP3_MASS": "0.8",
        "ARC3_HYPOTHESIS_PROBE": "1",
        "ARC3_HP_EARLY_FORK": "1",
        "ARC3_HP_LEVEL1_RETRY": "1",
        "ARC3_HP_LEVEL1_RETRY_ACTIONS": "170",
        "ARC3_HP_LEVEL1_RETRY_STAGED": "1",
        "ARC3_HP_LEVEL1_RETRY_EARLY_ACTIONS": "120",
        "ARC3_HP_LEVEL1_RETRY_STAGNATION_THRESHOLD": "0.25",
        "ARC3_HP_LEVEL1_RETRY_STAGNATION_WINDOW": "20",
        "ARC3_PREDICTION_GATE": "1",
        "ARC3_EPISODIC_MEMORY": "1",
        "ARC3_RUNTIME_POSTPROCESS": "1",
        "ARC3_PHASE_FAILURE_GUARD": "1",
        "ARC3_EPISTEMIC_CONTROLLER": "1",
        "ARC3_GOAL_PREDICATE_VERIFIER": "1",
        "ARC3_TOOL_RISK_CONTROL": "1",
        "ARC3_EPISTEMIC_EFFECT_MODEL": "0",
        "ARC3_EPISTEMIC_CLICK_MODEL": "0",
    }


def _agi_settings(
    *,
    cache: bool,
    noop_repeat_guard: str = "0",
) -> dict[str, str]:
    settings = {
        "ARC3_SOLVED_LEVEL_MEMORY": "0",
        "ARC3_SLM_ACTION_PRIOR": "0",
        "ARC3_HYPOTHESIS_PROBE": "0",
        "ARC3_HP_CONTEXT_DRAIN": "0",
        "ARC3_HP_EARLY_FORK": "0",
        "ARC3_HP_NO_PROGRESS_ACTIONS": "1000000000",
        "ARC3_HP_REPEAT_ACTIONS": "0",
        "ARC3_HP_LEVEL1_RETRY": "0",
        "ARC3_HP_LEVEL1_RETRY_STAGED": "0",
        "EXPOSE_RESET": "0",
        "ARC3_PREDICTION_GATE": "0",
        "ARC3_EPISODIC_MEMORY": "0",
        "ARC3_EVIDENCE_LOOP": "0",
        "ARC3_RUNTIME_POSTPROCESS": "0",
        "ARC3_PHASE_FAILURE_GUARD": "0",
        "ARC3_TOOL_RISK_CONTROL": "0",
        "ARC3_EPISTEMIC_CONTROLLER": "0",
        "ARC3_GOAL_PREDICATE_VERIFIER": "0",
        "ARC3_EPISTEMIC_EFFECT_MODEL": "0",
        "ARC3_EPISTEMIC_CLICK_MODEL": "0",
    }
    if cache:
        settings.update(
            {
                "ARC3_EPISODIC_MEMORY": "1",
                "ARC3_EVIDENCE_LOOP": "1",
                "ARC3_EPISODIC_MAX_PROMPT_CHARS": "1220",
                "ARC3_EPISODIC_MAX_VERIFIED": "6",
                "ARC3_EPISODIC_MAX_ASSUMED": "2",
                "ARC3_EPISODIC_FACT_CHARS": "140",
                "ARC3_EVIDENCE_LOOP_RECENT_TURNS": "20",
                "ARC3_EVIDENCE_LOOP_ACTIVE_DELTA": "1",
                "ARC3_EVIDENCE_LOOP_ACTIVE_DELTA_CHARS": "420",
                "ARC3_EPISODIC_EFFECT_DIGEST": "1",
                "ARC3_EPISODIC_EFFECT_DIGEST_EVENTS": "8",
                "ARC3_EPISODIC_EFFECT_DIGEST_CHARS": "320",
                "ARC3_EPISODIC_STATE_EFFECT_HINT": "1",
                "ARC3_EPISODIC_STATE_EFFECT_HINT_ACTIONS": "3",
                "ARC3_EPISODIC_STATE_EFFECT_HINT_CHARS": "320",
                "ARC3_NOOP_REPEAT_GUARD": noop_repeat_guard,
                "ARC3_REPEAT_STATE_GUARD": "0",
                "ARC3_DEATH_LEDGER": "0",
                "ARC3_DEATH_REPEAT_GUARD": "0",
            }
        )
    return settings


class NonregressiveStage0Tests(unittest.TestCase):
    def test_agi_cache_and_control_profiles_are_supported(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_profile(
                root,
                "agi_control",
                _agi_settings(cache=False),
            )
            control = profile_checks(
                root,
                expected_profile="agi_control",
            )
            self.assertTrue(control["ok"], control)
            _write_profile(
                root,
                "agi_cache",
                _agi_settings(cache=True),
            )
            cache = profile_checks(
                root,
                expected_profile="agi_cache",
            )
            self.assertTrue(cache["ok"], cache)

    def test_startup_preflight_rejects_wrong_gpu_and_missing_shards(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_startup_preflight(root)
            report = startup_preflight_checks(root)
            self.assertTrue(report["ok"], report)
            self.assertEqual(
                report["asset_fingerprints"],
                {
                    "target": "target-fixture",
                    "draft": "draft-fixture",
                },
            )

            _write_startup_preflight(
                root,
                gpu_rows=["Tesla T4, 15360 MiB, 580.0"],
            )
            wrong_gpu = startup_preflight_checks(root)
            self.assertFalse(wrong_gpu["checks"]["gpu_type_matches"])
            self.assertFalse(wrong_gpu["ok"])

            _write_startup_preflight(root, status="failed")
            failed = startup_preflight_checks(root)
            self.assertFalse(failed["checks"]["ready"])
            self.assertFalse(failed["ok"])

    def test_server_health_and_model_activity_fail_closed(self) -> None:
        panel = PanelRegistry.load().get("stable_screen")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_server_health(root)
            ready = server_health_checks(root)
            self.assertTrue(ready["ok"], ready)

            _write_server_health(root, ready=False)
            failed = server_health_checks(root)
            self.assertFalse(failed["ok"])
            self.assertFalse(failed["checks"]["phase_ready"])

        warmup_only = model_activity_checks(
            _records(panel, actions=0, tokens=0),
            _records(panel, actions=0, tokens=0),
        )
        self.assertFalse(warmup_only["ok"])
        active = model_activity_checks(
            _records(panel, actions=20, tokens=100),
            _records(panel, actions=20, tokens=100),
        )
        self.assertTrue(active["ok"], active)

    def test_agi_cache_stage0_supports_noop_guard_override(self) -> None:
        panel = PanelRegistry.load().get("stable_screen")
        for guard in ("0", "1"):
            with self.subTest(guard=guard), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                control_dir = root / "control"
                treatment_dir = root / "treatment"
                control_dir.mkdir()
                treatment_dir.mkdir()
                control_settings = _agi_settings(cache=False)
                treatment_settings = _agi_settings(
                    cache=True,
                    noop_repeat_guard=guard,
                )
                _write_profile(
                    control_dir,
                    "agi_control",
                    control_settings,
                )
                _write_profile(
                    treatment_dir,
                    "agi_cache",
                    treatment_settings,
                )
                _write_benchmark(
                    control_dir,
                    panel,
                    generated_tokens_per_action=10,
                )
                _write_benchmark(
                    treatment_dir,
                    panel,
                    generated_tokens_per_action=10,
                )
                _write_telemetry(
                    treatment_dir,
                    panel,
                    treatment_settings,
                )
                _write_startup_preflight(control_dir)
                _write_startup_preflight(treatment_dir)
                _write_server_health(control_dir)
                _write_server_health(treatment_dir)
                _write_request_logs(control_dir, panel)
                _write_request_logs(treatment_dir, panel)
                report = build_from_dirs(
                    control_dir,
                    treatment_dir,
                    expected_treatment_profile="agi_cache",
                    expected_noop_repeat_guard=guard,
                )
                self.assertTrue(report["stage0_passed"], report["failed"])

                _write_startup_preflight(
                    treatment_dir,
                    target_fingerprint="different-target",
                )
                mismatch = build_from_dirs(
                    control_dir,
                    treatment_dir,
                    expected_treatment_profile="agi_cache",
                    expected_noop_repeat_guard=guard,
                )
                self.assertFalse(mismatch["stage0_passed"])
                self.assertIn(
                    "matched_arm_assets_identical",
                    mismatch["failed"],
                )
                _write_startup_preflight(treatment_dir)

                (treatment_dir / "startup_preflight.json").unlink()
                failed = build_from_dirs(
                    control_dir,
                    treatment_dir,
                    expected_treatment_profile="agi_cache",
                    expected_noop_repeat_guard=guard,
                )
                self.assertFalse(failed["stage0_passed"])
                self.assertIn("startup_preflight_valid", failed["failed"])

    def test_safe_evidence_profile_settings_are_supported(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            safe = {
                "ARC3_SOLVED_LEVEL_MEMORY": "1",
                "ARC3_SLM_ACTION_PRIOR": "1",
                "ARC3_SLM_ACTION_PRIOR_RANKER": "bayesian_ucb",
                "ARC3_SLM_ACTION_PRIOR_MIN_TOP3_MASS": "0.8",
                "ARC3_SLM_MAX_ACTIONS": "0",
                "ARC3_SLM_REASONING_CHARS": "0",
                "ARC3_HYPOTHESIS_PROBE": "1",
                "ARC3_HP_CONTEXT_DRAIN": "0",
                "ARC3_HP_EARLY_FORK": "0",
                "ARC3_HP_NO_PROGRESS_ACTIONS": "1000000000",
                "ARC3_HP_REPEAT_ACTIONS": "0",
                "ARC3_HP_LEVEL1_RETRY": "1",
                "ARC3_HP_LEVEL1_RETRY_ACTIONS": "170",
                "ARC3_HP_LEVEL1_RETRY_STAGED": "1",
                "ARC3_HP_LEVEL1_RETRY_EARLY_ACTIONS": "120",
                "ARC3_HP_LEVEL1_RETRY_STAGNATION_THRESHOLD": "0.25",
                "ARC3_HP_LEVEL1_RETRY_STAGNATION_WINDOW": "20",
                "ARC3_PREDICTION_GATE": "0",
                "ARC3_EPISODIC_MEMORY": "1",
                "ARC3_EVIDENCE_LOOP": "1",
                "ARC3_EPISODIC_MAX_PROMPT_CHARS": "900",
                "ARC3_EPISODIC_MAX_VERIFIED": "6",
                "ARC3_EPISODIC_MAX_ASSUMED": "2",
                "ARC3_EPISODIC_FACT_CHARS": "140",
                "ARC3_EVIDENCE_LOOP_RECENT_TURNS": "20",
                "ARC3_RUNTIME_POSTPROCESS": "1",
                "ARC3_PHASE_FAILURE_GUARD": "1",
                "ARC3_EPISTEMIC_CONTROLLER": "0",
                "ARC3_GOAL_PREDICATE_VERIFIER": "0",
                "ARC3_TOOL_RISK_CONTROL": "1",
            }
            _write_profile(root, "safe_evidence", safe)
            report = profile_checks(
                root,
                expected_profile="safe_evidence",
            )
            self.assertTrue(report["ok"], report)

    def test_merged_profile_settings_are_supported(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_profile(
                root,
                "merged",
                _merged_settings(),
            )
            report = profile_checks(root, expected_profile="merged")
            self.assertTrue(report["ok"], report)

    def test_build_from_dirs_parses_merged_run_layout(self) -> None:
        panel = PanelRegistry.load().get("stable_screen")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            control_dir = root / "control"
            treatment_dir = root / "treatment"
            control_dir.mkdir()
            treatment_dir.mkdir()
            _write_benchmark(control_dir, panel)
            _write_benchmark(treatment_dir, panel)
            v3 = {
                "ARC3_SOLVED_LEVEL_MEMORY": "1",
                "ARC3_SLM_ACTION_PRIOR": "0",
                "ARC3_HYPOTHESIS_PROBE": "0",
                "ARC3_PREDICTION_GATE": "0",
                "ARC3_EPISODIC_MEMORY": "0",
                "ARC3_RUNTIME_POSTPROCESS": "0",
                "ARC3_PHASE_FAILURE_GUARD": "0",
                "ARC3_EPISTEMIC_CONTROLLER": "0",
                "ARC3_GOAL_PREDICATE_VERIFIER": "0",
                "ARC3_TOOL_RISK_CONTROL": "0",
            }
            _write_profile(control_dir, "v3", v3)
            _write_profile(
                treatment_dir,
                "merged",
                _merged_settings(),
            )
            _write_telemetry(
                treatment_dir,
                panel,
                _merged_settings(),
            )
            report = build_from_dirs(
                control_dir,
                treatment_dir,
                expected_treatment_profile="merged",
            )
            self.assertTrue(report["stage0_passed"], report["failed"])

    def test_profile_checks_fail_closed_on_circuit_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            settings = {
                "ARC3_SOLVED_LEVEL_MEMORY": "1",
                "ARC3_SLM_ACTION_PRIOR": "0",
                "ARC3_HYPOTHESIS_PROBE": "0",
                "ARC3_PREDICTION_GATE": "0",
                "ARC3_EPISODIC_MEMORY": "0",
                "ARC3_RUNTIME_POSTPROCESS": "0",
                "ARC3_PHASE_FAILURE_GUARD": "0",
                "ARC3_EPISTEMIC_CONTROLLER": "0",
                "ARC3_GOAL_PREDICATE_VERIFIER": "0",
                "ARC3_TOOL_RISK_CONTROL": "0",
            }
            _write_profile(root, "v3", settings, triggered=True)
            report = profile_checks(root, expected_profile="v3")
            self.assertFalse(report["circuit_not_triggered"])
            self.assertFalse(report["ok"])

    def test_staged_retry_telemetry_requires_schema(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            metrics_dir = root / "hypothesis_probe_metrics"
            metrics_dir.mkdir()
            (metrics_dir / "game.json").write_text(
                json.dumps(
                    {
                        "metrics": {
                            "level1_retry_stage_checks": 1,
                            "level1_retry_stage_early_triggers": 1,
                            "level1_retry_stage_fallbacks": 0,
                            "level1_retry_stage_insufficient_history": 0,
                            "level1_retry_stage_last_rate": 0.3,
                        }
                    }
                )
            )
            report = staged_retry_telemetry(root)
            self.assertTrue(report["ok"])
            self.assertTrue(report["execution_observed"])

    def test_stage0_passes_safe_same_panel_pair(self) -> None:
        panel = PanelRegistry.load().get("stable_screen")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            control_dir = root / "control"
            treatment_dir = root / "treatment"
            control_dir.mkdir()
            treatment_dir.mkdir()
            v3 = {
                "ARC3_SOLVED_LEVEL_MEMORY": "1",
                "ARC3_SLM_ACTION_PRIOR": "0",
                "ARC3_HYPOTHESIS_PROBE": "0",
                "ARC3_PREDICTION_GATE": "0",
                "ARC3_EPISODIC_MEMORY": "0",
                "ARC3_RUNTIME_POSTPROCESS": "0",
                "ARC3_PHASE_FAILURE_GUARD": "0",
                "ARC3_EPISTEMIC_CONTROLLER": "0",
                "ARC3_GOAL_PREDICATE_VERIFIER": "0",
                "ARC3_TOOL_RISK_CONTROL": "0",
            }
            safe = {
                "ARC3_SOLVED_LEVEL_MEMORY": "1",
                "ARC3_SLM_ACTION_PRIOR": "1",
                "ARC3_SLM_ACTION_PRIOR_RANKER": "bayesian_ucb",
                "ARC3_SLM_ACTION_PRIOR_MIN_TOP3_MASS": "0.8",
                "ARC3_SLM_MAX_ACTIONS": "0",
                "ARC3_SLM_REASONING_CHARS": "0",
                "ARC3_HYPOTHESIS_PROBE": "1",
                "ARC3_HP_CONTEXT_DRAIN": "0",
                "ARC3_HP_EARLY_FORK": "0",
                "ARC3_HP_NO_PROGRESS_ACTIONS": "1000000000",
                "ARC3_HP_REPEAT_ACTIONS": "0",
                "ARC3_HP_LEVEL1_RETRY": "1",
                "ARC3_HP_LEVEL1_RETRY_ACTIONS": "170",
                "ARC3_HP_LEVEL1_RETRY_STAGED": "1",
                "ARC3_HP_LEVEL1_RETRY_EARLY_ACTIONS": "120",
                "ARC3_HP_LEVEL1_RETRY_STAGNATION_THRESHOLD": "0.25",
                "ARC3_HP_LEVEL1_RETRY_STAGNATION_WINDOW": "20",
                "ARC3_PREDICTION_GATE": "0",
                "ARC3_EPISODIC_MEMORY": "0",
                "ARC3_RUNTIME_POSTPROCESS": "1",
                "ARC3_PHASE_FAILURE_GUARD": "1",
                "ARC3_EPISTEMIC_CONTROLLER": "0",
                "ARC3_GOAL_PREDICATE_VERIFIER": "0",
                "ARC3_TOOL_RISK_CONTROL": "1",
            }
            _write_profile(control_dir, "v3", v3)
            _write_profile(treatment_dir, "safe", safe)
            _write_telemetry(treatment_dir, panel, safe)
            report = evaluate_stage0(
                _records(panel),
                _records(panel),
                panel,
                control_dir=control_dir,
                treatment_dir=treatment_dir,
            )
            self.assertTrue(report["stage0_passed"], report["failed"])
            self.assertIsNone(report["noninferiority_passed"])
            loss = evaluate_stage0(
                _records(panel, levels=3),
                _records(panel, levels=1),
                panel,
                control_dir=control_dir,
                treatment_dir=treatment_dir,
            )
            self.assertFalse(loss["stage0_passed"])
            self.assertIn(
                "no_game_lost_two_levels",
                loss["failed"],
            )
            _write_telemetry(
                treatment_dir,
                panel,
                safe,
                stage_checks=0,
            )
            total_only = evaluate_stage0(
                _records(panel),
                _records(panel, actions=130),
                panel,
                control_dir=control_dir,
                treatment_dir=treatment_dir,
            )
            self.assertTrue(total_only["stage0_passed"], total_only["failed"])
            self.assertFalse(total_only["telemetry"]["stage_execution_required"])
            _write_benchmark(
                treatment_dir,
                panel,
                level1_actions=130,
                total_actions=130,
            )
            missing_execution = evaluate_stage0(
                _records(panel),
                _records(panel, actions=130),
                panel,
                control_dir=control_dir,
                treatment_dir=treatment_dir,
            )
            self.assertFalse(missing_execution["stage0_passed"])
            self.assertIn(
                "staged_retry_telemetry_valid",
                missing_execution["failed"],
            )
            crashed_records = _records(panel)
            crashed_records[0] = replace(
                crashed_records[0],
                state="crashed",
                valid=False,
            )
            crashed = evaluate_stage0(
                _records(panel),
                crashed_records,
                panel,
                control_dir=control_dir,
                treatment_dir=treatment_dir,
            )
            self.assertFalse(crashed["stage0_passed"])
            self.assertIn("all_game_states_clean", crashed["failed"])

    def test_build_from_dirs_parses_real_run_layout(self) -> None:
        panel = PanelRegistry.load().get("stable_screen")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            control_dir = root / "control"
            treatment_dir = root / "treatment"
            control_dir.mkdir()
            treatment_dir.mkdir()
            _write_benchmark(control_dir, panel)
            _write_benchmark(treatment_dir, panel)
            v3 = {
                "ARC3_SOLVED_LEVEL_MEMORY": "1",
                "ARC3_SLM_ACTION_PRIOR": "0",
                "ARC3_HYPOTHESIS_PROBE": "0",
                "ARC3_PREDICTION_GATE": "0",
                "ARC3_EPISODIC_MEMORY": "0",
                "ARC3_RUNTIME_POSTPROCESS": "0",
                "ARC3_PHASE_FAILURE_GUARD": "0",
                "ARC3_EPISTEMIC_CONTROLLER": "0",
                "ARC3_GOAL_PREDICATE_VERIFIER": "0",
                "ARC3_TOOL_RISK_CONTROL": "0",
            }
            safe = {
                "ARC3_SOLVED_LEVEL_MEMORY": "1",
                "ARC3_SLM_ACTION_PRIOR": "1",
                "ARC3_SLM_ACTION_PRIOR_RANKER": "bayesian_ucb",
                "ARC3_SLM_ACTION_PRIOR_MIN_TOP3_MASS": "0.8",
                "ARC3_SLM_MAX_ACTIONS": "0",
                "ARC3_SLM_REASONING_CHARS": "0",
                "ARC3_HYPOTHESIS_PROBE": "1",
                "ARC3_HP_CONTEXT_DRAIN": "0",
                "ARC3_HP_EARLY_FORK": "0",
                "ARC3_HP_NO_PROGRESS_ACTIONS": "1000000000",
                "ARC3_HP_REPEAT_ACTIONS": "0",
                "ARC3_HP_LEVEL1_RETRY": "1",
                "ARC3_HP_LEVEL1_RETRY_ACTIONS": "170",
                "ARC3_HP_LEVEL1_RETRY_STAGED": "1",
                "ARC3_HP_LEVEL1_RETRY_EARLY_ACTIONS": "120",
                "ARC3_HP_LEVEL1_RETRY_STAGNATION_THRESHOLD": "0.25",
                "ARC3_HP_LEVEL1_RETRY_STAGNATION_WINDOW": "20",
                "ARC3_PREDICTION_GATE": "0",
                "ARC3_EPISODIC_MEMORY": "0",
                "ARC3_RUNTIME_POSTPROCESS": "1",
                "ARC3_PHASE_FAILURE_GUARD": "1",
                "ARC3_EPISTEMIC_CONTROLLER": "0",
                "ARC3_GOAL_PREDICATE_VERIFIER": "0",
                "ARC3_TOOL_RISK_CONTROL": "1",
            }
            _write_profile(control_dir, "v3", v3)
            _write_profile(treatment_dir, "safe", safe)
            _write_telemetry(treatment_dir, panel, safe)
            report = build_from_dirs(control_dir, treatment_dir)
            self.assertTrue(report["stage0_passed"], report["failed"])

    def test_safe_evidence_requires_per_game_adoption_metrics(self) -> None:
        panel = PanelRegistry.load().get("stable_screen")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            control_dir = root / "control"
            treatment_dir = root / "treatment"
            control_dir.mkdir()
            treatment_dir.mkdir()
            _write_benchmark(control_dir, panel)
            _write_benchmark(treatment_dir, panel)
            v3 = {
                "ARC3_SOLVED_LEVEL_MEMORY": "1",
                "ARC3_SLM_ACTION_PRIOR": "0",
                "ARC3_HYPOTHESIS_PROBE": "0",
                "ARC3_PREDICTION_GATE": "0",
                "ARC3_EPISODIC_MEMORY": "0",
                "ARC3_RUNTIME_POSTPROCESS": "0",
                "ARC3_PHASE_FAILURE_GUARD": "0",
                "ARC3_EPISTEMIC_CONTROLLER": "0",
                "ARC3_GOAL_PREDICATE_VERIFIER": "0",
                "ARC3_TOOL_RISK_CONTROL": "0",
            }
            safe_evidence = {
                "ARC3_SOLVED_LEVEL_MEMORY": "1",
                "ARC3_SLM_ACTION_PRIOR": "1",
                "ARC3_SLM_ACTION_PRIOR_RANKER": "bayesian_ucb",
                "ARC3_SLM_ACTION_PRIOR_MIN_TOP3_MASS": "0.8",
                "ARC3_SLM_MAX_ACTIONS": "0",
                "ARC3_SLM_REASONING_CHARS": "0",
                "ARC3_HYPOTHESIS_PROBE": "1",
                "ARC3_HP_CONTEXT_DRAIN": "0",
                "ARC3_HP_EARLY_FORK": "0",
                "ARC3_HP_NO_PROGRESS_ACTIONS": "1000000000",
                "ARC3_HP_REPEAT_ACTIONS": "0",
                "ARC3_HP_LEVEL1_RETRY": "1",
                "ARC3_HP_LEVEL1_RETRY_ACTIONS": "170",
                "ARC3_HP_LEVEL1_RETRY_STAGED": "1",
                "ARC3_HP_LEVEL1_RETRY_EARLY_ACTIONS": "120",
                "ARC3_HP_LEVEL1_RETRY_STAGNATION_THRESHOLD": "0.25",
                "ARC3_HP_LEVEL1_RETRY_STAGNATION_WINDOW": "20",
                "ARC3_PREDICTION_GATE": "0",
                "ARC3_EPISODIC_MEMORY": "1",
                "ARC3_EVIDENCE_LOOP": "1",
                "ARC3_EPISODIC_MAX_PROMPT_CHARS": "900",
                "ARC3_EPISODIC_MAX_VERIFIED": "6",
                "ARC3_EPISODIC_MAX_ASSUMED": "2",
                "ARC3_EPISODIC_FACT_CHARS": "140",
                "ARC3_EVIDENCE_LOOP_RECENT_TURNS": "20",
                "ARC3_RUNTIME_POSTPROCESS": "1",
                "ARC3_PHASE_FAILURE_GUARD": "1",
                "ARC3_EPISTEMIC_CONTROLLER": "0",
                "ARC3_GOAL_PREDICATE_VERIFIER": "0",
                "ARC3_TOOL_RISK_CONTROL": "1",
            }
            _write_profile(control_dir, "v3", v3)
            _write_profile(
                treatment_dir,
                "safe_evidence",
                safe_evidence,
            )
            _write_telemetry(treatment_dir, panel, safe_evidence)
            report = build_from_dirs(
                control_dir,
                treatment_dir,
                expected_treatment_profile="safe_evidence",
            )
            self.assertTrue(report["stage0_passed"], report["failed"])
            metric_files = sorted(
                (treatment_dir / "evidence_loop_metrics").glob("*.json")
            )
            original = metric_files[0].read_text(encoding="utf-8")
            payload = json.loads(original)
            payload["metrics"].pop(
                "playbook_fact_ranking_rescues",
                None,
            )
            metric_files[0].write_text(
                json.dumps(payload),
                encoding="utf-8",
            )
            report = build_from_dirs(
                control_dir,
                treatment_dir,
                expected_treatment_profile="safe_evidence",
            )
            self.assertFalse(report["stage0_passed"])
            self.assertIn(
                "evidence_retrieval_non_inert",
                report["failed"],
            )
            metric_files[0].write_text(original, encoding="utf-8")
            missing = metric_files[0]
            missing.unlink()
            report = build_from_dirs(
                control_dir,
                treatment_dir,
                expected_treatment_profile="safe_evidence",
            )
            self.assertFalse(report["stage0_passed"])
            self.assertIn(
                "per_game_telemetry_complete",
                report["failed"],
            )


if __name__ == "__main__":
    unittest.main()
