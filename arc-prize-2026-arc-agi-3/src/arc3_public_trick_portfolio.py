"""Registry and activation report for public high-score ARC3 mechanisms.

The notebook embeds the mechanisms; this module makes their provenance,
runtime mode, and risk tier explicit. Risky switches can remain ported but
shadowed or off without becoming accidental policy changes.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class PublicTrick:
    id: str
    source: str
    mechanism: str
    env_flags: tuple[str, ...]
    default_mode: str
    adaptive_mode: str
    risk: str
    guard: str


PUBLIC_TRICKS: tuple[PublicTrick, ...] = (
    PublicTrick(
        "cache_safe_solved_memory",
        "lalalia solved-level memory; M85",
        "Pin compact solved-level rules at the end of the prompt and refresh only on trim.",
        ("ARC3_SOLVED_LEVEL_MEMORY",),
        "on",
        "on",
        "medium",
        "bounded length, fail-open installation, trim-only prefix refresh",
    ),
    PublicTrick(
        "top3_action_prior",
        "AGI Boys / public action-prior forks",
        "Expose controls supported by the game's solved-level action history.",
        ("ARC3_SLM_ACTION_PRIOR",),
        "off",
        "guarded",
        "medium",
        "posterior top3-mass gate and Bayesian success UCB",
    ),
    PublicTrick(
        "staged_level1_retry",
        "D-prime and public retry candidates",
        "Allow one staged retry after evidence of level-1 stagnation.",
        (
            "ARC3_HYPOTHESIS_PROBE",
            "ARC3_HP_LEVEL1_RETRY",
            "ARC3_HP_LEVEL1_RETRY_STAGED",
        ),
        "off",
        "guarded",
        "high",
        "one-shot only, evidence-gated early threshold, 170-action fallback",
    ),
    PublicTrick(
        "noop_repeat_guard",
        "AGI Boys and Duck Lab",
        "Block a bit-identical state/action known to have produced no gameplay change.",
        ("ARC3_NOOP_REPEAT_GUARD",),
        "off",
        "guarded",
        "medium",
        "one immediate override; guards start at level 2",
    ),
    PublicTrick(
        "death_repeat_guard",
        "AGI Boys",
        "Warn on or block a known fatal state/action pair.",
        ("ARC3_DEATH_REPEAT_GUARD",),
        "off",
        "shadow",
        "high",
        "advisory by default; one reissue override",
    ),
    PublicTrick(
        "batch_noop_stop",
        "AGI Boys",
        "Stop a multi-action batch after the first HUD-only action.",
        ("ARC3_BATCH_NOOP_BLOCK",),
        "on",
        "on",
        "low",
        "only batches; single probes remain available",
    ),
    PublicTrick(
        "stale_state_stop",
        "AGI Boys",
        "Stop a batch when the board state is stale.",
        ("ARC3_STALE_STATE_BLOCK",),
        "on",
        "on",
        "low",
        "terminal action latch and fresh-state requirement",
    ),
    PublicTrick(
        "priority_scheduler",
        "AGI Boys and Franzen lineage",
        "Reprice games at cache-invalidating trim boundaries.",
        (
            "ARC3_PRIORITY_REFRESH_QUEUE",
            "ARC3_PRIORITY_TAIL_LOOKUP",
            "ARC3_PRIORITY_SCORE_NORMALIZATION",
        ),
        "on",
        "on",
        "medium",
        "ten active streams and a finite soft deadline",
    ),
    PublicTrick(
        "reset_exposure",
        "AGI Boys",
        "Expose RESET with snippet-position safeguards.",
        ("EXPOSE_RESET",),
        "on",
        "on",
        "low",
        "RESET only as the first action of a snippet",
    ),
    PublicTrick(
        "undo_exposure",
        "AGI Boys and milestone winners",
        "Expose ACTION7 as a meaningful UNDO control.",
        ("EXPOSE_UNDO",),
        "on",
        "on",
        "medium",
        "UNDO remains optional; paths do not depend on it",
    ),
    PublicTrick(
        "current_grid_vision",
        "Tufa and all public high-score forks",
        "Render the current board as an upscaled image.",
        ("MULTIMODAL_CONTEXT",),
        "on",
        "on",
        "low",
        "adaptive image scale bounded to 4-10",
    ),
    PublicTrick(
        "segmentation_object_tools",
        "Tufa Duck and milestone winners",
        "Expose connected components, adjacency and lightweight object geometry.",
        (),
        "on",
        "on",
        "low",
        "object metadata only; raw numeric grids remain unavailable",
    ),
    PublicTrick(
        "dynamic_image_scale",
        "Tufa 4x guidance; popular 8x/10x forks",
        "Trade image fidelity against context pressure and throughput.",
        ("ARC3_ADAPTIVE_CONTEXT_BUDGET",),
        "off",
        "on",
        "medium",
        "bounded per-agent scale, no global environment mutation",
    ),
    PublicTrick(
        "diff_image",
        "AGI Boys",
        "Add current-vs-previous visual differences.",
        ("ARC3_DIFF_IMAGE",),
        "on",
        "on",
        "low",
        "only one current diff image and no raw-grid history",
    ),
    PublicTrick(
        "gameover_diff",
        "AGI Boys",
        "Add a game-over visual difference.",
        ("ARC3_GAMEOVER_DIFF_IMAGE",),
        "on",
        "on",
        "low",
        "bounded to the death transition",
    ),
    PublicTrick(
        "animation_timeline",
        "AGI Boys and animation forks",
        "Compress animation frames into a short textual timeline.",
        ("ARC3_ANIMATION",),
        "on",
        "on",
        "medium",
        "cell budget and compact changed-region summary",
    ),
    PublicTrick(
        "animation_image",
        "AGI Boys",
        "Render a compact animation peak/composite image.",
        ("ARC3_ANIMATION_IMAGE",),
        "off",
        "shadow",
        "high",
        "opt-in only after textual animation proves insufficient",
    ),
    PublicTrick(
        "persistent_functions",
        "AGI Boys",
        "Keep safe helper functions for analysis and planning.",
        ("ARC3_PERSISTENT_FUNCTIONS",),
        "on",
        "on",
        "medium",
        "AST/bytecode safety checks and game-scoped lifetime",
    ),
    PublicTrick(
        "persistent_imports",
        "AGI Boys",
        "Restore explicitly allowed imports with retained helpers.",
        ("ARC3_PERSISTENT_FUNCTIONS_IMPORTS",),
        "on",
        "on",
        "low",
        "allow-list imports only",
    ),
    PublicTrick(
        "persistent_tested_modules",
        "Lordhansolo and public persistent-code forks",
        "Persist named helper modules only when concrete transition tests pass.",
        (),
        "ported_not_active",
        "shadow",
        "high",
        (
            "requires a larger sandbox contract; retained functions remain the "
            "default safe subset"
        ),
    ),
    PublicTrick(
        "context_drain_hysteresis",
        "Tufa and AGI Boys",
        "Drop a large history block once instead of trimming one message per turn.",
        ("ARC3_CONTEXT_DRAIN_TOKENS",),
        "on",
        "on",
        "low",
        "adaptive budget bounds and per-agent telemetry",
    ),
    PublicTrick(
        "middle_truncation",
        "AGI Boys and Franzen forks",
        "Keep the beginning and end of large tool outputs while dropping the middle.",
        ("ARC3_MIDDLE_TRUNCATION",),
        "on",
        "on",
        "low",
        "bounded tool-output token budget",
    ),
    PublicTrick(
        "action_echo",
        "AGI Boys",
        "Echo which actions actually executed inside each Python snippet.",
        ("ARC3_ACTION_ECHO",),
        "on",
        "on",
        "low",
        "compact action result and terminal-state stop",
    ),
    PublicTrick(
        "history_turn_coalescing",
        "Tufa and AGI Boys",
        "Coalesce token and assistant-turn evictions into one cache invalidation.",
        ("ARC3_HISTORY_ASSISTANT_TURNS", "ARC3_HISTORY_TURN_DRAIN"),
        "on",
        "on",
        "low",
        "coalescing only when token trim already invalidated the prefix",
    ),
    PublicTrick(
        "calibrated_token_estimator",
        "Tufa and milestone serving variants",
        "Calibrate text and image token estimates from served usage.",
        ("ARC3_CALIBRATE_TEXT_TOKENS", "ARC3_IMAGE_TOKEN_ESTIMATE"),
        "on",
        "on",
        "low",
        "clamp calibrated values and retain a conservative fallback",
    ),
    PublicTrick(
        "moving_image_window",
        "Duck Lab and public context experiments",
        "Keep only recent images while preserving textual history.",
        ("ARC3_HISTORY_IMAGE_KEEP",),
        "off",
        "shadow",
        "medium",
        "image scale budget preferred before history image deletion",
    ),
    PublicTrick(
        "world_model_sections",
        "Tufa",
        "Carry compact world-model and plan sections between turns.",
        ("ARC3_MEMORY_SECTIONS",),
        "off",
        "shadow",
        "medium",
        "disabled in the 30.23 base; retained solved-memory is authoritative",
    ),
    PublicTrick(
        "level_transfer_prompt",
        "Franzen and AGI Boys",
        "Reuse supported mechanics at a new level while probing for changed rules.",
        ("ARC3_LEVEL_TRANSFER_GUIDANCE",),
        "on",
        "on",
        "medium",
        "solved-memory rules are demoted on level change",
    ),
    PublicTrick(
        "reasoning_history",
        "Milestone serving variants",
        "Preserve model reasoning alongside assistant/tool history.",
        ("ARC3_REASONING_HISTORY_KEY",),
        "on",
        "on",
        "low",
        "subject to normal token and turn eviction",
    ),
    PublicTrick(
        "active_evidence_delta",
        "Our cache-safe playbook extension",
        "Inject only newly changed evidence as a bounded user-prompt delta.",
        ("ARC3_EPISODIC_MEMORY",),
        "off",
        "shadow",
        "high",
        "not promoted without activation and level-direction evidence",
    ),
    PublicTrick(
        "prediction_gate",
        "CPU paper, arc-skill and public prediction forks",
        "Require a predicted effect for actions or multi-action plans.",
        ("ARC3_PREDICTION_GATE",),
        "off",
        "shadow",
        "high",
        "no refusals until calibrated; batch mismatch can stop a plan",
    ),
    PublicTrick(
        "runtime_postprocess",
        "Public runtime guard forks",
        "Apply deterministic action sanitization and terminal-state reconciliation.",
        ("ARC3_RUNTIME_POSTPROCESS",),
        "off",
        "guarded",
        "medium",
        "reversible and limited to authoritative action/result paths",
    ),
    PublicTrick(
        "phase_failure_guard",
        "Public phase/counterfactual forks",
        "Guard repeated failures keyed by recent action/effect transitions.",
        ("ARC3_PHASE_FAILURE_GUARD",),
        "off",
        "guarded",
        "high",
        "Beta posterior requires two failures and allows an immediate override",
    ),
    PublicTrick(
        "epistemic_tools",
        "Public epistemic-search candidates",
        "Expose deterministic object-role, goal, routing and candidate-plan tools.",
        ("ARC3_EPISTEMIC_CONTROLLER",),
        "off",
        "shadow",
        "high",
        "advisory tools only; prediction/action authority remains unchanged",
    ),
    PublicTrick(
        "goal_predicate_verifier",
        "Public deterministic goal-check candidates",
        "Evaluate machine-checkable game goals without executing actions.",
        ("ARC3_GOAL_PREDICATE_VERIFIER",),
        "off",
        "shadow",
        "high",
        "read-only and cannot call the environment action callback",
    ),
    PublicTrick(
        "tool_risk_control",
        "Public tool-calibration experiments",
        "Abstain from optional helper tools after calibrated latency or failure drift.",
        ("ARC3_TOOL_RISK_CONTROL",),
        "off",
        "guarded",
        "medium",
        "Wilson failure budget, minimum sample, bounded cooldown",
    ),
    PublicTrick(
        "winner_path_replay",
        "Public replay/graft notebooks",
        "Replay a deterministic successful path with zero model calls.",
        (),
        "ported_not_active",
        "shadow",
        "very_high",
        "not integrated: competition scorecard rejects repeated game IDs",
    ),
    PublicTrick(
        "warmup_action_keepalive",
        "Public startup-fix notebooks and accepted lifecycle wrapper",
        "Issue a warmup RESET and keep the scorecard active while the server loads.",
        (
            "ARC3_WARMUP_ACTION_GAMES",
            "ARC3_WARMUP_RESET_ATTEMPTS",
            "ARC3_KEEPALIVE_SECONDS",
        ),
        "on",
        "on",
        "low",
        "bounded retries, health-aware shutdown, and explicit startup telemetry",
    ),
    PublicTrick(
        "multi_pass_ensemble",
        "Public offline multi-pass demos",
        "Use multiple independent passes to estimate or select a policy.",
        (),
        "off",
        "off",
        "very_high",
        "unavailable in one competition scorecard and too costly for dev",
    ),
)


def _is_on(environ: dict[str, str], flag: str) -> bool:
    value = environ.get(flag)
    if value is None:
        return False
    return str(value).strip().lower() not in {
        "",
        "0",
        "false",
        "off",
        "no",
        "none",
    }


def resolve_mode(
    trick: PublicTrick,
    *,
    profile: str,
    environ: dict[str, str] | None = None,
) -> str:
    env = os.environ if environ is None else environ
    if str(env.get("ARC3_PUBLIC_TRICKS_DISABLE_ALL", "0")).lower() in {
        "1",
        "true",
        "yes",
        "on",
    }:
        return "disabled_all"
    shadow_flag = f"ARC3_TRICK_SHADOW_{trick.id.upper()}"
    if _is_on(env, shadow_flag):
        return "shadow"
    if trick.default_mode == "ported_not_active":
        return trick.default_mode
    if not trick.env_flags:
        return trick.default_mode
    enabled = any(
        _is_on(env, flag)
        for flag in trick.env_flags
        if flag not in {
            "MULTIMODAL_CONTEXT",
            "ARC3_CONTEXT_DRAIN_TOKENS",
            "ARC3_HISTORY_ASSISTANT_TURNS",
        }
    )
    if trick.id == "current_grid_vision":
        enabled = str(env.get("MULTIMODAL_CONTEXT", "")).strip().lower() in {
            "current_grid",
            "grid",
            "true",
            "on",
        }
    if trick.id == "context_drain_hysteresis":
        try:
            enabled = int(env.get("ARC3_CONTEXT_DRAIN_TOKENS", "0")) > 0
        except ValueError:
            enabled = False
    if trick.id == "history_turn_coalescing":
        try:
            enabled = int(
                env.get("ARC3_HISTORY_ASSISTANT_TURNS", "0")
            ) > 0
        except ValueError:
            enabled = False
    if enabled:
        return "on"
    if trick.adaptive_mode == "shadow" and profile in {
        "adaptive",
        "adaptive_public",
        "full",
        "merged",
    }:
        return "shadow"
    return "off"


def build_status(
    *,
    profile: str,
    environ: dict[str, str] | None = None,
) -> dict[str, Any]:
    env = os.environ if environ is None else environ
    records = []
    for trick in PUBLIC_TRICKS:
        records.append(
            {
                **asdict(trick),
                "mode": resolve_mode(
                    trick,
                    profile=profile,
                    environ=env,
                ),
            }
        )
    return {
        "schema_version": 1,
        "profile": profile,
        "base_scored_reference": 30.23,
        "rollback_target": "exact memory-v3 method set",
        "degradation_policy": {
            "exception_breaker": True,
            "adaptive_budget_bounded": True,
            "hard_action_stop": False,
            "hard_token_stop": False,
            "all_flags_individually_disableable": True,
        },
        "modes": {
            "on": "mechanism can change behavior",
            "guarded": "mechanism is evidence/confidence gated",
            "shadow": "telemetry or dormant switch only",
            "off": "ported but inactive",
            "ported_not_active": "code/contract documented but not integrated",
        },
        "tricks": records,
    }


def install(
    *,
    profile: str,
    status_path: Path,
    environ: dict[str, str] | None = None,
) -> dict[str, Any]:
    status = build_status(profile=profile, environ=environ)
    try:
        status_path.parent.mkdir(parents=True, exist_ok=True)
        status_path.write_text(
            json.dumps(status, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    except Exception as exc:
        status["status_write_error"] = repr(exc)
    return status
