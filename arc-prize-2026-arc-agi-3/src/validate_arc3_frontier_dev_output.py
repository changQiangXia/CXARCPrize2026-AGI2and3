"""Validate downloaded ARC3 frontier-controller dev artifacts."""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


FATAL_PATTERNS = (
    re.compile(r"\bTraceback \(most recent call last\)", re.IGNORECASE),
    re.compile(r"\bCUDA out of memory\b", re.IGNORECASE),
    re.compile(r"\bNo space left on device\b", re.IGNORECASE),
    re.compile(r"\bunhandled exception\b", re.IGNORECASE),
    re.compile(r"\[FATAL\]", re.IGNORECASE),
)


def _read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"expected JSON object: {path}")
    return payload


def _event_ids(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    result = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if isinstance(item, dict) and item.get("evidence_id"):
            result.add(str(item["evidence_id"]))
    return result


def _log_failures(run_dir: Path) -> list[dict[str, str]]:
    failures = []
    for path in sorted(run_dir.rglob("*.log")):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for pattern in FATAL_PATTERNS:
            match = pattern.search(text)
            if match:
                failures.append(
                    {
                        "path": str(path),
                        "pattern": pattern.pattern,
                        "context": text[
                            max(0, match.start() - 120) :
                            min(len(text), match.end() + 240)
                        ],
                    }
                )
                break
    return failures


def _action_count(run_dir: Path) -> int:
    total = 0
    for path in run_dir.rglob("*_events.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            if (
                isinstance(item, dict)
                and str(item.get("type") or "").lower() == "action"
            ):
                total += 1
    return total


def validate(
    run_dir: Path,
    *,
    expected_games: int = 1,
    minimum_actions: int = 1,
    expect_epistemic: bool = False,
    expect_learned_priors: bool = True,
    expect_phase_failure: bool = False,
) -> dict[str, Any]:
    run_dir = run_dir.resolve()
    required = {
        "frontier_install": run_dir / "frontier_controller_install.json",
        "prediction_status": run_dir / "prediction_gate_status.json",
        "prediction_metrics": run_dir / "prediction_gate_metrics.json",
        "episodic_status": run_dir / "episodic_install_status.json",
        "runtime_status": run_dir / "runtime_postprocess_status.json",
        "hypothesis_status": run_dir
        / "hypothesis_probe_install_status.json",
    }
    if expect_epistemic:
        required["epistemic_install"] = (
            run_dir / "epistemic_controller_install.json"
        )
        required["epistemic_status"] = (
            run_dir / "epistemic_controller_status.json"
        )
    missing = [
        str(path) for path in required.values() if not path.is_file()
    ]
    if missing:
        return {
            "ok": False,
            "run_dir": str(run_dir),
            "missing": missing,
            "checks": {},
        }
    payloads = {
        name: _read_json(path)
        for name, path in required.items()
    }
    frontier = payloads["frontier_install"]
    prediction = payloads["prediction_status"]
    prediction_metrics = payloads["prediction_metrics"]
    episodic = payloads["episodic_status"]
    runtime = payloads["runtime_status"]
    hypothesis = payloads["hypothesis_status"]

    store_root = run_dir / "episodic_store"
    metric_root = run_dir / "episodic_metrics"
    stores = []
    playbook_errors = []
    total_transitions = 0
    for event_path in sorted(store_root.glob("*/events.jsonl")):
        session = event_path.parent
        manifest_path = session / "manifest.json"
        playbook_path = session / "playbook.json"
        if not manifest_path.is_file():
            playbook_errors.append(
                {
                    "session": session.name,
                    "error": "missing manifest",
                }
            )
            continue
        manifest = _read_json(manifest_path)
        transitions = int(manifest.get("transition_count") or 0)
        total_transitions += transitions
        evidence = _event_ids(event_path)
        facts = 0
        if playbook_path.is_file():
            playbook = _read_json(playbook_path)
            facts = len(playbook.get("facts") or [])
            for fact in playbook.get("facts") or []:
                if fact.get("status") != "verified":
                    continue
                missing_ids = [
                    value
                    for value in fact.get("evidence") or []
                    if str(value) not in evidence
                ]
                if missing_ids:
                    playbook_errors.append(
                        {
                            "session": session.name,
                            "fact_id": fact.get("fact_id"),
                            "missing_evidence": missing_ids,
                        }
                    )
        stores.append(
            {
                "session": session.name,
                "transitions": transitions,
                "facts": facts,
                "metric": (metric_root / f"{session.name}.json").is_file(),
            }
        )

    action_count = _action_count(run_dir)
    log_failures = _log_failures(run_dir)
    prediction_policy = str(
        prediction_metrics.get("queue_barrier_policy")
        or prediction.get("queue_barrier_policy")
        or ""
    )
    checks = {
        "frontier_install_ok": all(
            bool(frontier.get(key, {}).get("installed"))
            for key in (
                "prediction_gate",
                "episodic_controller",
                "runtime_postprocess",
            )
        ),
        "prediction_self_test_ok": bool(
            frontier.get("prediction_self_test", {}).get("ok")
        ),
        "prediction_status_installed": bool(prediction.get("installed")),
        "episodic_status_installed": bool(episodic.get("installed")),
        "runtime_status_installed": bool(runtime.get("installed")),
        "hypothesis_status_installed": bool(hypothesis.get("installed")),
        "queue_barrier_hud_only": prediction_policy == "hud_only",
        "prediction_steps_positive": int(
            prediction_metrics.get("action_steps") or 0
        )
        > 0,
        "real_action_count": action_count >= minimum_actions,
        "expected_game_count": len(stores) >= expected_games,
        "all_game_stores_nonempty": bool(stores)
        and all(item["transitions"] > 0 for item in stores),
        "all_game_metric_files": bool(stores)
        and all(item["metric"] for item in stores),
        "playbook_evidence_integrity": not playbook_errors,
        "no_fatal_logs": not log_failures,
        "transition_count_positive": total_transitions > 0,
    }
    if expect_phase_failure:
        runtime_config = runtime.get("config") or {}
        runtime_metrics = runtime.get("metrics") or {}
        runtime_state = runtime.get("state") or {}
        metric_names = {
            "phase_failure_records",
            "phase_failure_blocks",
            "phase_failure_overrides",
            "phase_failure_invalidations",
            "phase_failure_successful_overrides",
            "phase_failure_witness_hints",
            "phase_failure_fallback_hints",
            "phase_failure_evictions",
        }
        max_keys = int(
            runtime_config.get("phase_failure_max_keys") or 0
        )
        current_keys = int(
            runtime_state.get("phase_failure_keys") or 0
        )
        checks.update(
            {
                "phase_failure_guard_enabled": bool(
                    runtime_config.get("phase_failure_guard")
                ),
                "phase_failure_hints_disabled": not bool(
                    runtime_config.get("phase_failure_hints")
                ),
                "phase_failure_history_is_three": (
                    int(runtime_config.get("phase_failure_history") or 0)
                    == 3
                ),
                "phase_failure_hint_limit_is_two": (
                    int(
                        runtime_config.get("phase_failure_hint_limit") or 0
                    )
                    == 2
                ),
                "phase_failure_keys_bounded": (
                    max_keys == 128
                    and 0 <= current_keys <= max_keys
                    and 0
                    <= int(runtime_state.get("phase_success_keys") or 0)
                    <= max_keys
                ),
                "phase_failure_metrics_complete": metric_names.issubset(
                    runtime_metrics
                ),
                "phase_failure_override_count_valid": (
                    int(
                        runtime_metrics.get(
                            "phase_failure_successful_overrides"
                        )
                        or 0
                    )
                    <= int(
                        runtime_metrics.get("phase_failure_overrides")
                        or 0
                    )
                ),
            }
        )
    epistemic_status_path = run_dir / "epistemic_controller_status.json"
    epistemic_status: dict[str, Any] = {}
    if expect_epistemic:
        epistemic_status = _read_json(required["epistemic_install"])
        reported_status = _read_json(epistemic_status_path)
        deterministic_tools = {
            "object_roles",
            "goal_hypotheses",
            "hierarchical_lookup",
            "route_table",
            "retrieve_similar_objects",
            "forecast_effect",
            "supervisor_status",
            "candidate_actions",
            "validate_world_model",
        }
        learned_tools = {
            "counterfactual_effect_scores",
            "counterfactual_click_scores",
        }
        expected_tools = (
            deterministic_tools | learned_tools
            if expect_learned_priors
            else deterministic_tools
        )
        actual_tools = set(epistemic_status.get("tools") or [])
        checks.update(
            {
                "epistemic_status_present": epistemic_status_path.is_file(),
                "epistemic_status_matches_install": (
                    reported_status.get("installed")
                    == epistemic_status.get("installed")
                ),
                "epistemic_install_ok": bool(
                    epistemic_status.get("installed")
                ),
                "epistemic_tools_complete": expected_tools.issubset(
                    actual_tools
                ),
                "learned_prior_switch_matches": (
                    learned_tools.issubset(actual_tools)
                    if expect_learned_priors
                    else not (learned_tools & actual_tools)
                ),
                "epistemic_no_autonomous_action_claim": (
                    "no autonomous action"
                    in str(epistemic_status.get("claim_boundary") or "").lower()
                ),
            }
        )
    failed = [name for name, passed in checks.items() if not passed]
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "schema_version": 1,
        "run_dir": str(run_dir),
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "action_count": action_count,
        "transition_count": total_transitions,
        "stores": stores,
        "playbook_errors": playbook_errors,
        "log_failures": log_failures,
        "prediction_metrics": prediction_metrics,
        "epistemic_status": epistemic_status,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--expected-games", type=int, default=1)
    parser.add_argument("--minimum-actions", type=int, default=1)
    parser.add_argument("--expect-epistemic", action="store_true")
    parser.add_argument(
        "--lean-epistemic",
        action="store_true",
        help="Expect epistemic tools but no learned effect/click priors.",
    )
    parser.add_argument(
        "--phase-failure-memory",
        action="store_true",
        help="Require the bounded phase-aware failure-memory status contract.",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = validate(
        args.run_dir,
        expected_games=max(1, int(args.expected_games)),
        minimum_actions=max(1, int(args.minimum_actions)),
        expect_epistemic=bool(
            args.expect_epistemic or args.lean_epistemic
        ),
        expect_learned_priors=not bool(args.lean_epistemic),
        expect_phase_failure=bool(args.phase_failure_memory),
    )
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
