"""Fail-closed Stage-0 gate for the ARC3 nonregressive matched pair."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.arc3_lab.experiments import (
    RunRecord,
    clean_terminal_state,
    records_from_run_dirs,
)
from src.arc3_lab.panels import Panel, PanelRegistry
from src.arc3_minimal_arm_gate import evaluate_comparison
from src.audit_arc3_noop_guard_outputs import audit_run


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_NONREGRESSIVE_STAGE0_REPORT.json"
PROFILE_FILE = "composite_profile_status.json"
CIRCUIT_FILE = "composite_circuit_breaker_status.json"
STARTUP_PREFLIGHT_FILE = "startup_preflight.json"
SERVER_HEALTH_FILE = "server_health.json"


def _find_unique(run_dir: Path, filename: str) -> Path | None:
    direct = run_dir / filename
    artifacts = run_dir / "artifacts" / filename
    if direct.is_file():
        return direct
    if artifacts.is_file():
        return artifacts
    matches = sorted(
        path for path in run_dir.rglob(filename) if path.is_file()
    )
    return matches[0] if len(matches) == 1 else None


def _load_json(path: Path | None) -> dict[str, Any] | None:
    if path is None:
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return payload if isinstance(payload, dict) else None


def profile_checks(
    run_dir: Path,
    *,
    expected_profile: str,
    expected_noop_repeat_guard: str | None = None,
) -> dict[str, Any]:
    profile_path = _find_unique(run_dir, PROFILE_FILE)
    circuit_path = _find_unique(run_dir, CIRCUIT_FILE)
    profile = _load_json(profile_path)
    circuit = _load_json(circuit_path)
    settings = (profile or {}).get("settings") or {}
    profile_name = str((profile or {}).get("profile") or "")
    expected_settings: dict[str, str] = {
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
    if expected_profile in {"safe", "safe_evidence"}:
        expected_settings = {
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
        if expected_profile == "safe_evidence":
            expected_settings.update(
                {
                    "ARC3_EPISODIC_MEMORY": "1",
                    "ARC3_EVIDENCE_LOOP": "1",
                    "ARC3_EPISODIC_MAX_PROMPT_CHARS": "900",
                    "ARC3_EPISODIC_MAX_VERIFIED": "6",
                    "ARC3_EPISODIC_MAX_ASSUMED": "2",
                    "ARC3_EPISODIC_FACT_CHARS": "140",
                    "ARC3_EVIDENCE_LOOP_RECENT_TURNS": "20",
                }
            )
    elif expected_profile in {"agi_control", "agi_cache"}:
        expected_settings = {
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
        if expected_profile == "agi_cache":
            expected_settings.update(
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
                    "ARC3_NOOP_REPEAT_GUARD": "0",
                    "ARC3_REPEAT_STATE_GUARD": "0",
                    "ARC3_DEATH_LEDGER": "0",
                    "ARC3_DEATH_REPEAT_GUARD": "0",
                }
            )
            if expected_noop_repeat_guard is not None:
                expected_settings["ARC3_NOOP_REPEAT_GUARD"] = str(
                    expected_noop_repeat_guard
                )
    elif expected_profile == "merged":
        expected_settings = {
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
    settings_ok = all(
        str(settings.get(key)) == value
        for key, value in expected_settings.items()
    )
    circuit_ok = bool(
        circuit
        and circuit.get("installed") is True
        and circuit.get("triggered") is False
        and int(circuit.get("fallback_count") or 0) == 0
    )
    return {
        "profile_file_found": profile_path is not None,
        "profile_file": str(profile_path) if profile_path else None,
        "profile_name": profile_name,
        "expected_profile": expected_profile,
        "profile_name_matches": profile_name == expected_profile,
        "expected_settings_matches": settings_ok,
        "circuit_file_found": circuit_path is not None,
        "circuit_file": str(circuit_path) if circuit_path else None,
        "circuit_installed": bool(circuit and circuit.get("installed")),
        "circuit_not_triggered": circuit_ok,
        "ok": (
            profile_path is not None
            and profile_name == expected_profile
            and settings_ok
            and circuit_ok
        ),
    }


def startup_preflight_checks(run_dir: Path) -> dict[str, Any]:
    """Require the shared fail-fast GPU and attachment preflight."""

    path = _find_unique(run_dir, STARTUP_PREFLIGHT_FILE)
    payload = _load_json(path) or {}
    gpu = payload.get("gpu") or {}
    target = payload.get("target_model") or {}
    draft = payload.get("draft_model") or {}
    wheelhouse = payload.get("wheelhouse") or {}
    source_bundle = payload.get("source_bundle") or {}
    gpu_rows = [str(row) for row in gpu.get("rows") or []]
    try:
        expected_count = int(gpu.get("expected_count") or 0)
    except (TypeError, ValueError):
        expected_count = 0
    target_shards = [
        row for row in target.get("shards") or [] if isinstance(row, dict)
    ]
    draft_shards = [
        row for row in draft.get("shards") or [] if isinstance(row, dict)
    ]
    checks = {
        "file_found": path is not None,
        "ready": (
            payload.get("status") == "ready"
            and payload.get("ready") is True
        ),
        "gpu_count_matches": (
            expected_count == 1 and len(gpu_rows) == expected_count
        ),
        "gpu_type_matches": bool(gpu_rows)
        and all("rtx pro 6000" in row.lower() for row in gpu_rows),
        "target_index_valid": (
            int(target.get("shard_count") or 0) == len(target_shards)
            and len(target_shards) > 0
            and int(target.get("shard_bytes") or 0) > 0
            and all(int(row.get("bytes") or 0) >= 8 for row in target_shards)
            and bool(target.get("asset_fingerprint"))
        ),
        "draft_index_valid": (
            int(draft.get("shard_count") or 0) == len(draft_shards)
            and len(draft_shards) > 0
            and int(draft.get("shard_bytes") or 0) > 0
            and all(int(row.get("bytes") or 0) >= 8 for row in draft_shards)
            and bool(draft.get("asset_fingerprint"))
        ),
        "wheelhouse_valid": (
            int((wheelhouse.get("requirements") or {}).get("bytes") or 0) > 0
            and int((wheelhouse.get("sglang_wheel") or {}).get("bytes") or 0) > 0
            and int((wheelhouse.get("uv_wheel") or {}).get("bytes") or 0) > 0
        ),
        "source_bundle_valid": (
            int(source_bundle.get("bytes") or 0) > 0
        ),
    }
    return {
        "required": True,
        "file": str(path) if path else None,
        "checks": checks,
        "gpu_rows": gpu_rows,
        "target_shards": len(target_shards),
        "draft_shards": len(draft_shards),
        "asset_fingerprints": {
            "target": target.get("asset_fingerprint"),
            "draft": draft.get("asset_fingerprint"),
        },
        "ok": all(checks.values()),
    }


def server_health_checks(run_dir: Path) -> dict[str, Any]:
    """Require the model server to finish loading, not merely launch."""

    path = _find_unique(run_dir, SERVER_HEALTH_FILE)
    payload = _load_json(path) or {}
    try:
        elapsed = float(payload.get("elapsed_seconds") or 0)
    except (TypeError, ValueError):
        elapsed = 0.0
    checks = {
        "file_found": path is not None,
        "ready": payload.get("ready") is True,
        "phase_ready": payload.get("phase") == "ready",
        "elapsed_recorded": elapsed > 0,
    }
    return {
        "required": True,
        "file": str(path) if path else None,
        "phase": payload.get("phase"),
        "elapsed_seconds": elapsed,
        "last_error": payload.get("last_error"),
        "checks": checks,
        "ok": all(checks.values()),
    }


def model_activity_checks(
    control: list[RunRecord],
    treatment: list[RunRecord],
) -> dict[str, Any]:
    """Reject a nominally complete run that never generated or acted."""

    records = control + treatment
    action_total = sum(int(record.actions or 0) for record in records)
    generated_tokens = sum(
        int(record.completion_tokens or 0) for record in records
    )
    checks = {
        "generated_tokens_positive": generated_tokens > 0,
        "model_actions_exceed_warmup": action_total > len(records),
    }
    return {
        "records": len(records),
        "action_total": action_total,
        "generated_tokens": generated_tokens,
        "checks": checks,
        "ok": all(checks.values()),
    }


def staged_retry_telemetry(run_dir: Path) -> dict[str, Any]:
    metric_paths = sorted(
        path
        for path in run_dir.rglob("*.json")
        if path.parent.name == "hypothesis_probe_metrics"
    )
    required_keys = {
        "level1_retry_stage_checks",
        "level1_retry_stage_early_triggers",
        "level1_retry_stage_fallbacks",
        "level1_retry_stage_insufficient_history",
        "level1_retry_stage_last_rate",
    }
    totals = {key: 0.0 for key in required_keys}
    schema_present = 0
    parsed = 0
    for path in metric_paths:
        payload = _load_json(path)
        if payload is None:
            continue
        parsed += 1
        metrics = payload.get("metrics") or {}
        if required_keys <= set(metrics):
            schema_present += 1
        for key in required_keys:
            value = metrics.get(key)
            if isinstance(value, (int, float)):
                totals[key] += float(value)
    return {
        "metric_files_found": len(metric_paths),
        "metric_files_parsed": parsed,
        "schema_files_present": schema_present,
        "totals": totals,
        "ok": (
            parsed > 0
            and schema_present == parsed
        ),
        "execution_observed": (
            totals["level1_retry_stage_checks"] > 0
        ),
    }


def staged_retry_eligibility(run_dir: Path) -> dict[str, Any]:
    """Require retry telemetry only when level 1 reaches the stage timeout."""

    profile = _load_json(_find_unique(run_dir, PROFILE_FILE)) or {}
    settings = profile.get("settings") or {}
    try:
        early_actions = int(
            settings.get("ARC3_HP_LEVEL1_RETRY_EARLY_ACTIONS", 120)
        )
    except (TypeError, ValueError):
        early_actions = 120
    benchmark = _load_json(_find_unique(run_dir, "benchmark.json")) or {}
    eligible_games: list[str] = []
    level1_actions: dict[str, int] = {}
    for run in benchmark.get("game_runs") or []:
        if not isinstance(run, dict):
            continue
        game_id = str(run.get("game_id") or "")
        actions = run.get("actions_per_level") or []
        try:
            actions_on_level1 = int(actions[0] if actions else 0)
        except (TypeError, ValueError):
            actions_on_level1 = 0
        level1_actions[game_id] = actions_on_level1
        if actions_on_level1 >= early_actions:
            eligible_games.append(game_id)
    return {
        "early_actions": early_actions,
        "eligible_games": eligible_games,
        "level1_actions": level1_actions,
        "required": bool(eligible_games),
    }


def per_game_telemetry_checks(
    run_dir: Path,
    *,
    expected_profile: str,
    expected_games: list[str] | None = None,
) -> dict[str, Any]:
    """Verify enabled controls preserve one telemetry file per game."""

    profile = _load_json(_find_unique(run_dir, PROFILE_FILE)) or {}
    if str(profile.get("profile") or "") != expected_profile:
        return {
            "ok": False,
            "reason": "profile_missing_or_mismatched",
            "components": {},
        }
    settings = profile.get("settings") or {}
    expected_games = list(expected_games or [])
    if not expected_games:
        benchmark = _load_json(
            _find_unique(run_dir, "benchmark.json")
        ) or {}
        expected_games = [
            str(run.get("game_id") or "")
            for run in benchmark.get("game_runs") or []
            if isinstance(run, dict) and run.get("game_id")
        ]
    specs = (
        (
            "hypothesis_probe",
            "hypothesis_probe_metrics",
            "ARC3_HYPOTHESIS_PROBE",
        ),
        (
            "episodic",
            "episodic_metrics",
            "ARC3_EPISODIC_MEMORY",
        ),
        (
            "prediction_gate",
            "prediction_gate_metrics",
            "ARC3_PREDICTION_GATE",
        ),
        (
            "evidence_loop",
            "evidence_loop_metrics",
            "ARC3_EVIDENCE_LOOP",
        ),
    )
    components: dict[str, Any] = {}
    for name, directory, flag in specs:
        enabled = str(settings.get(flag, "0")) == "1"
        if not enabled:
            components[name] = {
                "enabled": False,
                "ok": True,
                "missing_games": [],
                "files": [],
            }
            continue
        root = run_dir / directory
        files = sorted(
            path for path in root.glob("*.json") if path.is_file()
        )
        stems = [path.stem for path in files]
        missing = []
        for game_id in expected_games:
            short_id = game_id.split("-", 1)[0]
            if not any(
                stem == game_id
                or stem.startswith(game_id + "-")
                or stem.split("-", 1)[0] == short_id
                for stem in stems
            ):
                missing.append(game_id)
        components[name] = {
            "enabled": True,
            "ok": (
                bool(expected_games)
                and not missing
                and len(files) >= len(expected_games)
            ),
            "expected_count": len(expected_games),
            "file_count": len(files),
            "missing_games": missing,
            "files": [str(path) for path in files],
        }
    return {
        "ok": all(item["ok"] for item in components.values()),
        "reason": None,
        "components": components,
    }


def evidence_adoption_checks(
    run_dir: Path,
    *,
    expected_profile: str,
    expected_games: list[str] | None = None,
) -> dict[str, Any]:
    """Require evidence retrieval to be active, not merely installed."""

    if expected_profile not in {"safe_evidence", "agi_cache"}:
        return {
            "required": False,
            "ok": True,
            "reason": "evidence_loop_not_expected",
        }
    files = sorted(
        path
        for path in (run_dir / "evidence_loop_metrics").glob("*.json")
        if path.is_file()
    )
    expected_games = list(expected_games or [])
    parsed: list[dict[str, Any]] = []
    invalid_files: list[str] = []
    for path in files:
        payload = _load_json(path)
        if payload is None or not isinstance(payload.get("metrics"), dict):
            invalid_files.append(str(path))
            continue
        parsed.append(payload)
    games_present = {
        path.stem.split("-p", 1)[0].split("-", 1)[0]
        for path in files
    }
    expected_short = {
        game.split("-", 1)[0] for game in expected_games
    }
    missing_games = sorted(expected_short - games_present)
    totals = {
        "turns": 0,
        "retrieval_turns": 0,
        "helper_call_sites": 0,
        "context_trims": 0,
        "playbook_updates": 0,
        "playbook_active_delta_facts": 0,
        "playbook_fact_ranking_candidates": 0,
        "playbook_durable_fact_selections": 0,
        "playbook_fact_ranking_rescues": 0,
        "playbook_effect_digest_renders": 0,
        "playbook_effect_digest_events": 0,
        "playbook_effect_digest_chars": 0,
        "playbook_fact_prompt_lines_rendered": 0,
        "playbook_fact_prompt_lines_dropped": 0,
        "playbook_fact_prompt_evidence_refs_omitted": 0,
        "playbook_plan_demotions": 0,
        "playbook_plan_clear_notices": 0,
        "playbook_load_recoveries": 0,
        "playbook_load_dropped_facts": 0,
        "playbook_load_downgraded_facts": 0,
        "playbook_load_repair_blocked": 0,
        "playbook_save_suppressed": 0,
        "playbook_save_errors": 0,
        "events_file_recoveries": 0,
        "events_file_discarded_lines": 0,
        "events_file_append_blocked": 0,
        "fact_usage_entries": 0,
        "fact_usage_citations": 0,
        "fact_utility_shadow_entries": 0,
        "fact_utility_shadow_eligible": 0,
        "playbook_state_effect_hint_renders": 0,
        "playbook_state_effect_hint_success_actions": 0,
        "playbook_state_effect_hint_noop_actions": 0,
        "playbook_state_effect_hint_conflicts_skipped": 0,
    }
    ranking_fields = (
        "playbook_fact_ranking_candidates",
        "playbook_durable_fact_selections",
        "playbook_fact_ranking_rescues",
    )
    ranking_schema_present = bool(parsed) and all(
        all(
            field in (payload.get("metrics") or {})
            for field in ranking_fields
        )
        for payload in parsed
    )
    digest_fields = (
        "playbook_effect_digest_renders",
        "playbook_effect_digest_events",
        "playbook_effect_digest_chars",
    )
    digest_schema_present = bool(parsed) and all(
        all(
            field in (payload.get("metrics") or {})
            for field in digest_fields
        )
        for payload in parsed
    )
    prompt_fields = (
        "playbook_fact_prompt_lines_rendered",
        "playbook_fact_prompt_lines_dropped",
        "playbook_fact_prompt_evidence_refs_omitted",
    )
    prompt_schema_present = bool(parsed) and all(
        all(
            field in (payload.get("metrics") or {})
            for field in prompt_fields
        )
        for payload in parsed
    )
    plan_fields = (
        "playbook_plan_demotions",
        "playbook_plan_clear_notices",
    )
    plan_schema_present = bool(parsed) and all(
        all(
            field in (payload.get("metrics") or {})
            for field in plan_fields
        )
        for payload in parsed
    )
    load_fields = (
        "playbook_load_recoveries",
        "playbook_load_dropped_facts",
        "playbook_load_downgraded_facts",
        "playbook_load_repair_blocked",
        "playbook_save_suppressed",
        "playbook_save_errors",
    )
    load_schema_present = bool(parsed) and all(
        all(
            field in (payload.get("metrics") or {})
            for field in load_fields
        )
        for payload in parsed
    )
    event_recovery_fields = (
        "events_file_recoveries",
        "events_file_discarded_lines",
        "events_file_append_blocked",
    )
    event_recovery_schema_present = bool(parsed) and all(
        all(
            field in (payload.get("metrics") or {})
            for field in event_recovery_fields
        )
        for payload in parsed
    )
    fact_usage_schema_present = bool(parsed) and all(
        isinstance((payload.get("metrics") or {}).get("fact_usage"), dict)
        for payload in parsed
    )
    fact_shadow_schema_present = bool(parsed) and all(
        "unknown_fact_refs" in (payload.get("metrics") or {})
        and isinstance(
            (payload.get("metrics") or {}).get("fact_utility_shadow"),
            dict,
        )
        and all(
            isinstance(value, dict)
            and value.get("behavior_change_applied") is False
            for value in (
                (payload.get("metrics") or {}).get(
                    "fact_utility_shadow"
                )
                or {}
            ).values()
        )
        for payload in parsed
    )
    state_effect_fields = (
        "playbook_state_effect_hint_renders",
        "playbook_state_effect_hint_success_actions",
        "playbook_state_effect_hint_noop_actions",
        "playbook_state_effect_hint_conflicts_skipped",
    )
    state_effect_schema_present = bool(parsed) and all(
        all(
            field in (payload.get("metrics") or {})
            for field in state_effect_fields
        )
        for payload in parsed
    )
    for payload in parsed:
        metrics = payload.get("metrics") or {}
        totals["turns"] += int(metrics.get("turns") or 0)
        totals["retrieval_turns"] += int(
            metrics.get("retrieval_turns") or 0
        )
        helper_counts = metrics.get("helper_call_sites") or {}
        if isinstance(helper_counts, dict):
            totals["helper_call_sites"] += sum(
                int(value or 0)
                for value in helper_counts.values()
            )
        totals["context_trims"] += int(
            metrics.get("context_trims") or 0
        )
        totals["playbook_updates"] += int(
            metrics.get("playbook_updates") or 0
        )
        totals["playbook_active_delta_facts"] += int(
            metrics.get("playbook_active_delta_facts") or 0
        )
        for field in ranking_fields:
            totals[field] += int(metrics.get(field) or 0)
        for field in digest_fields:
            totals[field] += int(metrics.get(field) or 0)
        for field in prompt_fields:
            totals[field] += int(metrics.get(field) or 0)
        for field in plan_fields:
            totals[field] += int(metrics.get(field) or 0)
        for field in load_fields:
            totals[field] += int(metrics.get(field) or 0)
        for field in event_recovery_fields:
            totals[field] += int(metrics.get(field) or 0)
        fact_usage = metrics.get("fact_usage")
        if isinstance(fact_usage, dict):
            totals["fact_usage_entries"] += len(fact_usage)
            totals["fact_usage_citations"] += sum(
                int(value.get("citations") or 0)
                for value in fact_usage.values()
                if isinstance(value, dict)
            )
        shadow = metrics.get("fact_utility_shadow")
        if isinstance(shadow, dict):
            totals["fact_utility_shadow_entries"] += len(shadow)
            totals["fact_utility_shadow_eligible"] += sum(
                int(
                    bool(
                        value.get("eligible_for_future_ranking")
                    )
                )
                for value in shadow.values()
                if isinstance(value, dict)
            )
        for field in state_effect_fields:
            totals[field] += int(metrics.get(field) or 0)
    active_retrieval = (
        totals["retrieval_turns"] > 0
        or totals["helper_call_sites"] > 0
    )
    return {
        "required": True,
        "files_found": len(files),
        "files_parsed": len(parsed),
        "invalid_files": invalid_files,
        "expected_games": sorted(expected_short),
        "missing_games": missing_games,
        "totals": totals,
        "active_retrieval": active_retrieval,
        "ranking_schema_present": ranking_schema_present,
        "digest_schema_present": digest_schema_present,
        "prompt_schema_present": prompt_schema_present,
        "plan_schema_present": plan_schema_present,
        "load_schema_present": load_schema_present,
        "event_recovery_schema_present": (
            event_recovery_schema_present
        ),
        "fact_usage_schema_present": fact_usage_schema_present,
        "fact_shadow_schema_present": fact_shadow_schema_present,
        "state_effect_schema_present": state_effect_schema_present,
        "fact_retention_non_inert": (
            totals["playbook_fact_ranking_rescues"] > 0
            or totals["playbook_durable_fact_selections"] > 0
        ),
        "ok": (
            bool(parsed)
            and not invalid_files
            and not missing_games
            and totals["turns"] > 0
            and active_retrieval
            and ranking_schema_present
            and digest_schema_present
            and prompt_schema_present
            and plan_schema_present
            and load_schema_present
            and event_recovery_schema_present
            and fact_usage_schema_present
            and fact_shadow_schema_present
            and state_effect_schema_present
        ),
    }


def _stage0_checks(
    control: list[RunRecord],
    treatment: list[RunRecord],
    panel: Panel,
    *,
    control_dir: Path,
    treatment_dir: Path,
    telemetry_required: bool,
    expected_control_profile: str | None,
    expected_treatment_profile: str,
    expected_noop_repeat_guard: str | None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    comparison = evaluate_comparison(
        control,
        treatment,
        panel,
        minimum_passes=1,
        bootstrap_iterations=1000,
        seed=20261025,
    )
    safety = comparison["safety"]
    control_expected = expected_control_profile or (
        "agi_control"
        if expected_treatment_profile == "agi_cache"
        else "v3"
    )
    control_profile = profile_checks(
        control_dir,
        expected_profile=control_expected,
    )
    treatment_profile = profile_checks(
        treatment_dir,
        expected_profile=expected_treatment_profile,
        expected_noop_repeat_guard=expected_noop_repeat_guard,
    )
    startup_required = expected_treatment_profile == "agi_cache"
    control_startup = startup_preflight_checks(control_dir)
    treatment_startup = startup_preflight_checks(treatment_dir)
    matched_assets = (
        control_startup.get("asset_fingerprints")
        == treatment_startup.get("asset_fingerprints")
        and all(
            (control_startup.get("asset_fingerprints") or {}).values()
        )
    )
    control_server = server_health_checks(control_dir)
    treatment_server = server_health_checks(treatment_dir)
    model_activity = model_activity_checks(control, treatment)
    noop_audit_required = (
        telemetry_required
        and expected_treatment_profile == "agi_cache"
    )
    expected_games = [record.game_id for record in treatment]
    control_noop_audit = audit_run(
        control_dir,
        expected_noop_repeat_guard="0",
        expected_games=expected_games,
    )
    treatment_noop_audit = audit_run(
        treatment_dir,
        expected_noop_repeat_guard=(
            expected_noop_repeat_guard or "0"
        ),
        expected_games=expected_games,
    )
    retry_telemetry = staged_retry_telemetry(treatment_dir)
    retry_eligibility = staged_retry_eligibility(treatment_dir)
    per_game_telemetry = per_game_telemetry_checks(
        treatment_dir,
        expected_profile=expected_treatment_profile,
        expected_games=[record.game_id for record in treatment],
    )
    evidence_adoption = evidence_adoption_checks(
        treatment_dir,
        expected_profile=expected_treatment_profile,
        expected_games=[record.game_id for record in treatment],
    )
    stage_execution_required = retry_eligibility["required"]
    checks = {
        "panel_complete": bool(safety["panel_complete"]),
        "records_valid": (
            int(safety["invalid_control_records"]) == 0
            and int(safety["invalid_treatment_records"]) == 0
        ),
        "all_game_states_clean": all(
            clean_terminal_state(record.state)
            for record in control + treatment
        ),
        "level1_coverage_not_regressed": (
            int(safety["level1_game_regressions"]) == 0
            and float(safety["level1_coverage_delta"]) >= 0
        ),
        "no_game_lost_two_levels": not bool(
            safety["any_game_lost_two_levels"]
        ),
        "control_profile_matches_expected": control_profile["ok"],
        "treatment_profile_matches_expected": treatment_profile["ok"],
        "startup_preflight_valid": (
            control_startup["ok"] and treatment_startup["ok"]
            if startup_required
            else True
        ),
        "matched_arm_assets_identical": (
            matched_assets if startup_required else True
        ),
        "model_server_ready_and_active": (
            control_server["ok"]
            and treatment_server["ok"]
            and model_activity["ok"]
            if startup_required
            else True
        ),
        "noop_guard_output_valid": (
            control_noop_audit["ok"] and treatment_noop_audit["ok"]
            if noop_audit_required
            else True
        ),
        "per_game_telemetry_complete": per_game_telemetry["ok"],
        "evidence_retrieval_non_inert": evidence_adoption["ok"],
        "staged_retry_telemetry_valid": (
            (
                str((treatment_profile.get("profile_name") or ""))
                in {"agi_control", "agi_cache"}
                or (
                retry_telemetry["ok"]
                and (
                    not stage_execution_required
                    or retry_telemetry["execution_observed"]
                )
                )
            )
            if telemetry_required
            else True
        ),
    }
    evidence = {
        "control_profile": control_profile,
        "treatment_profile": treatment_profile,
        "control_startup_preflight": control_startup,
        "treatment_startup_preflight": treatment_startup,
        "control_server_health": control_server,
        "treatment_server_health": treatment_server,
        "model_activity": model_activity,
        "startup_preflight_required": startup_required,
        "control_noop_guard_output": control_noop_audit,
        "treatment_noop_guard_output": treatment_noop_audit,
        "noop_guard_output_required": noop_audit_required,
        "staged_retry_telemetry": retry_telemetry,
        "staged_retry_eligibility": retry_eligibility,
        "per_game_telemetry": per_game_telemetry,
        "evidence_adoption": evidence_adoption,
        "stage_execution_required": stage_execution_required,
        "comparison": comparison,
    }
    return checks, evidence


def evaluate_stage0(
    control: list[RunRecord],
    treatment: list[RunRecord],
    panel: Panel,
    *,
    control_dir: Path,
    treatment_dir: Path,
    telemetry_required: bool = True,
    expected_control_profile: str | None = None,
    expected_treatment_profile: str = "safe",
    expected_noop_repeat_guard: str | None = None,
) -> dict[str, Any]:
    checks, evidence = _stage0_checks(
        control,
        treatment,
        panel,
        control_dir=control_dir,
        treatment_dir=treatment_dir,
        telemetry_required=telemetry_required,
        expected_control_profile=expected_control_profile,
        expected_treatment_profile=expected_treatment_profile,
        expected_noop_repeat_guard=expected_noop_repeat_guard,
    )
    failed = [name for name, ok in checks.items() if not ok]
    comparison = evidence["comparison"]
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "stage": "paired_stage0",
        "panel": panel.name,
        "passes_per_arm": 1,
        "checks": checks,
        "failed": failed,
        "stage0_passed": not failed,
        "advance_to_full_gate_candidate": not failed,
        "observed_delta_rhae": comparison["delta_rhae"],
        "observed_delta_ci95": comparison["delta_ci95"],
        "observed_delta_levels": comparison["delta_levels"],
        "safety": comparison["safety"],
        "telemetry": {
            "control_profile": evidence["control_profile"],
            "treatment_profile": evidence["treatment_profile"],
            "control_startup_preflight": evidence[
                "control_startup_preflight"
            ],
            "treatment_startup_preflight": evidence[
                "treatment_startup_preflight"
            ],
            "control_server_health": evidence["control_server_health"],
            "treatment_server_health": evidence[
                "treatment_server_health"
            ],
            "model_activity": evidence["model_activity"],
            "startup_preflight_required": evidence[
                "startup_preflight_required"
            ],
            "control_noop_guard_output": evidence[
                "control_noop_guard_output"
            ],
            "treatment_noop_guard_output": evidence[
                "treatment_noop_guard_output"
            ],
            "noop_guard_output_required": evidence[
                "noop_guard_output_required"
            ],
            "staged_retry": evidence["staged_retry_telemetry"],
            "staged_retry_eligibility": evidence[
                "staged_retry_eligibility"
            ],
            "per_game_telemetry": evidence["per_game_telemetry"],
            "evidence_adoption": evidence["evidence_adoption"],
            "stage_execution_required": evidence[
                "stage_execution_required"
            ],
        },
        "noninferiority_evaluated": False,
        "noninferiority_passed": None,
        "claim_boundary": (
            "One-pass Stage-0 safety only. The observed RHAE delta is not a "
            "score non-inferiority decision."
        ),
    }


def build_from_dirs(
    control_dir: Path,
    treatment_dir: Path,
    *,
    panel_name: str = "stable_screen",
    telemetry_required: bool = True,
    expected_control_profile: str | None = None,
    expected_treatment_profile: str = "safe",
    expected_noop_repeat_guard: str | None = None,
) -> dict[str, Any]:
    panel = PanelRegistry.load().get(panel_name)
    control = records_from_run_dirs([control_dir])
    treatment = records_from_run_dirs([treatment_dir])
    return evaluate_stage0(
        control,
        treatment,
        panel,
        control_dir=control_dir,
        treatment_dir=treatment_dir,
        telemetry_required=telemetry_required,
        expected_control_profile=expected_control_profile,
        expected_treatment_profile=expected_treatment_profile,
        expected_noop_repeat_guard=expected_noop_repeat_guard,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--control-run", type=Path, required=True)
    parser.add_argument("--treatment-run", type=Path, required=True)
    parser.add_argument("--panel", default="stable_screen")
    parser.add_argument("--allow-missing-telemetry", action="store_true")
    parser.add_argument(
        "--control-profile",
        choices=("v3", "agi_control", "agi_cache"),
        default=None,
        help=(
            "Expected control profile; defaults to the historical "
            "agi_control-for-agi_cache comparison."
        ),
    )
    parser.add_argument(
        "--treatment-profile",
        choices=("safe", "merged", "safe_evidence", "agi_cache"),
        default="safe",
    )
    parser.add_argument(
        "--treatment-noop-repeat-guard",
        choices=("0", "1"),
        default=None,
        help="Expected ARC3_NOOP_REPEAT_GUARD value for an agi_cache arm.",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = build_from_dirs(
        args.control_run.resolve(),
        args.treatment_run.resolve(),
        panel_name=args.panel,
        telemetry_required=not args.allow_missing_telemetry,
        expected_control_profile=args.control_profile,
        expected_treatment_profile=args.treatment_profile,
        expected_noop_repeat_guard=args.treatment_noop_repeat_guard,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "stage0_passed": report["stage0_passed"],
                "failed": report["failed"],
                "observed_delta_rhae": report["observed_delta_rhae"],
                "noninferiority_passed": report[
                    "noninferiority_passed"
                ],
            },
            indent=2,
        )
    )
    raise SystemExit(0 if report["stage0_passed"] else 1)


if __name__ == "__main__":
    main()
