"""Adoption telemetry for the evidence-linked episodic controller.

The underlying episodic controller already provides an append-only evidence
store, bounded retrieval helpers, an evidence-linked playbook, and deterministic
invalidation. This module closes the instrumentation loop by measuring whether
the model actually references retrieval tools, evidence IDs, and playbook facts,
and whether those references coincide with environment actions or effects.

It does not alter action selection.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from . import arc3_episodic_controller as episodic
except ImportError:  # Embedded top-level modules under /kaggle.
    import arc3_episodic_controller as episodic


HELPER_NAMES = (
    "history_search",
    "inspect_frame",
    "read_pixels",
    "state_action_lookup",
    "scene_profile",
    "frontier_graph",
)
HELPER_RE = re.compile(
    r"\b(" + "|".join(re.escape(name) for name in HELPER_NAMES) + r")\s*\("
)
EVIDENCE_RE = re.compile(r"\bT\d{6,}\b", re.IGNORECASE)
FACT_RE = re.compile(r"\bPB\d{4,}\b", re.IGNORECASE)
ACTION_CALL_RE = re.compile(r"\baction\s*\(")
PLAN_RE = re.compile(
    r"^\s*PLAYBOOK\s+PLAN\s*:\s*(?P<body>.+?)\s*$",
    re.IGNORECASE | re.MULTILINE,
)


def _rank_facts_for_prompt(
    facts: list[dict[str, Any]],
    limit: int,
) -> list[dict[str, Any]]:
    """Keep durable and repeatedly supported facts under a bounded prompt."""

    try:
        limit = int(limit)
    except (TypeError, ValueError):
        limit = 0
    if limit <= 0:
        return []
    indexed = list(enumerate(facts))

    def key(item: tuple[int, dict[str, Any]]) -> tuple[int, int, int, int]:
        index, fact = item
        try:
            support = max(1, int(fact.get("support_count") or 1))
        except (TypeError, ValueError):
            support = 1
        try:
            created_level = int(fact.get("created_level") or 0)
        except (TypeError, ValueError):
            created_level = 0
        return (
            int(fact.get("scope") == "game"),
            support,
            created_level,
            index,
        )

    ranked = sorted(indexed, key=key)
    return [fact for _, fact in reversed(ranked[-limit:])]


def _recent_effect_digest(
    store: Any,
    current_level: int,
    *,
    events_limit: int,
    max_chars: int,
    enabled: bool,
) -> tuple[str, int]:
    """Render recent exact action effects for the next trim-time prompt."""

    if not enabled:
        return "", 0
    try:
        events = store.load_events()
    except Exception:
        return "", 0
    eligible = []
    for event in events:
        if not isinstance(event, dict):
            continue
        action = " ".join(str(event.get("action") or "").split())
        effect = " ".join(str(event.get("effect") or "").split())
        evidence_id = str(event.get("evidence_id") or "").strip()
        if not action or not effect or effect == "unknown" or not evidence_id:
            continue
        try:
            event_level = int(
                event.get("level_after")
                or event.get("level_before")
                or 0
            )
        except (TypeError, ValueError):
            event_level = 0
        if event_level != int(current_level):
            continue
        eligible.append((action[:36], effect[:24], evidence_id))
    if not eligible:
        return "", 0

    header = "Recent action effects at trim (automatic; evidence is queryable):"
    footer = "=== END RECENT ACTION EFFECTS ==="
    lines = [header]
    included = 0
    budget = max(120, int(max_chars))
    for action, effect, evidence_id in eligible[-max(1, int(events_limit)) :]:
        line = f"- {evidence_id} {action} -> {effect}"
        candidate = "\n".join([*lines, line, footer])
        if len(candidate) > budget:
            break
        lines.append(line)
        included += 1
    if included <= 0:
        return "", 0
    lines.append(footer)
    return "\n".join(lines)[:budget], included


def _latest_evidence_ids(values: list[Any], limit: int) -> list[str]:
    """Return the newest evidence IDs without changing any fact's stored set."""

    unique = {
        str(value).strip().upper()
        for value in values
        if str(value).strip()
    }

    def key(value: str) -> tuple[int, str]:
        match = re.fullmatch(r"T(\d+)", value)
        return (int(match.group(1)) if match else -1, value)

    return sorted(unique, key=key)[-max(1, int(limit)) :]


def _as_bool(value: Any, default: bool) -> bool:
    if value is None:
        return default
    return str(value).strip().lower() not in {"0", "false", "off", "no"}


def _as_int(value: Any, default: int, minimum: int) -> int:
    try:
        return max(minimum, int(value))
    except (TypeError, ValueError):
        return max(minimum, int(default))


@dataclass(frozen=True)
class EvidenceLoopConfig:
    enabled: bool = True
    metrics_root: str = "/kaggle/working/evidence_loop_metrics"
    recent_turn_limit: int = 20
    active_delta: bool = True
    active_delta_chars: int = 420
    effect_digest: bool = False
    effect_digest_events: int = 8
    effect_digest_chars: int = 320
    state_effect_hint: bool = False
    state_effect_hint_actions: int = 3
    state_effect_hint_chars: int = 320

    @classmethod
    def from_env(
        cls,
        environ: dict[str, str] | None = None,
    ) -> "EvidenceLoopConfig":
        env = os.environ if environ is None else environ
        return cls(
            enabled=_as_bool(env.get("ARC3_EVIDENCE_LOOP"), True),
            metrics_root=env.get(
                "ARC3_EVIDENCE_LOOP_METRICS_ROOT",
                "/kaggle/working/evidence_loop_metrics",
            ),
            recent_turn_limit=_as_int(
                env.get("ARC3_EVIDENCE_LOOP_RECENT_TURNS"),
                20,
                1,
            ),
            active_delta=_as_bool(
                env.get("ARC3_EVIDENCE_LOOP_ACTIVE_DELTA"),
                True,
            ),
            active_delta_chars=_as_int(
                env.get("ARC3_EVIDENCE_LOOP_ACTIVE_DELTA_CHARS"),
                420,
                160,
            ),
            effect_digest=_as_bool(
                env.get("ARC3_EPISODIC_EFFECT_DIGEST"),
                False,
            ),
            effect_digest_events=_as_int(
                env.get("ARC3_EPISODIC_EFFECT_DIGEST_EVENTS"),
                8,
                1,
            ),
            effect_digest_chars=_as_int(
                env.get("ARC3_EPISODIC_EFFECT_DIGEST_CHARS"),
                320,
                120,
            ),
            state_effect_hint=_as_bool(
                env.get("ARC3_EPISODIC_STATE_EFFECT_HINT"),
                False,
            ),
            state_effect_hint_actions=_as_int(
                env.get("ARC3_EPISODIC_STATE_EFFECT_HINT_ACTIONS"),
                3,
                1,
            ),
            state_effect_hint_chars=_as_int(
                env.get("ARC3_EPISODIC_STATE_EFFECT_HINT_CHARS"),
                320,
                160,
            ),
        )


class CacheSafeEvidencePlaybook(episodic.EvidencePlaybook):
    """Evidence playbook whose system-prompt view changes only at a context trim."""

    def __init__(self, store: Any) -> None:
        super().__init__(store)
        self._cache_safe_committed_block: str | None = None
        self._cache_safe_force_refresh = False
        self._cache_safe_transition_notice: int | None = None
        self._cache_safe_transition_reason: str | None = None
        self._cache_safe_transition_plan_cleared = False
        self._cache_safe_delta_fact_ids: dict[str, None] = {}
        self._cache_safe_delta_plan = False
        self._cache_safe_delta_plan_cleared = False
        self._cache_safe_state_effect_seen: set[str] = set()
        self._cache_safe_stats = {
            "updates": 0,
            "accepted": 0,
            "reinforced": 0,
            "redundant": 0,
            "rejected": 0,
            "plan_updates": 0,
            "level_transitions": 0,
            "reset_boundaries": 0,
            "level_fact_demotions": 0,
            "plan_demotions": 0,
            "plan_clear_notices": 0,
            "transition_notices": 0,
            "transition_notices_consumed": 0,
            "forced_refreshes": 0,
            "active_delta_emissions": 0,
            "active_delta_facts": 0,
            "fact_ranking_candidates": 0,
            "durable_fact_selections": 0,
            "fact_ranking_rescues": 0,
            "effect_digest_renders": 0,
            "effect_digest_events": 0,
            "effect_digest_chars": 0,
            "fact_prompt_lines_rendered": 0,
            "fact_prompt_lines_dropped": 0,
            "fact_prompt_evidence_refs_omitted": 0,
            "load_recoveries": 0,
            "load_dropped_facts": 0,
            "load_downgraded_facts": 0,
            "load_repair_blocked": 0,
            "save_suppressed": 0,
            "save_errors": 0,
            "state_effect_hint_renders": 0,
            "state_effect_hint_success_actions": 0,
            "state_effect_hint_noop_actions": 0,
            "state_effect_hint_conflicts_skipped": 0,
        }
        load_sanitization = self.data.get("_load_sanitization")
        self._cache_safe_save_blocked_reason: str | None = None
        if isinstance(load_sanitization, dict):
            self._cache_safe_stats["load_recoveries"] = 1
            for source, destination in (
                ("dropped_facts", "load_dropped_facts"),
                ("downgraded_facts", "load_downgraded_facts"),
            ):
                try:
                    value = max(
                        0,
                        int(load_sanitization.get(source) or 0),
                    )
                except (TypeError, ValueError):
                    value = 0
                self._cache_safe_stats[destination] = value
            backup = str(load_sanitization.get("backup") or "")
            if backup and Path(backup).is_file():
                pass
            else:
                self._cache_safe_save_blocked_reason = (
                    "pre_repair_backup_unavailable"
                )
                self._cache_safe_stats["load_repair_blocked"] = 1
        needs_save = bool(load_sanitization)
        if self.data.get("plan"):
            try:
                loaded_plan_level = int(
                    self.data.get("plan_level") or self.current_level
                )
            except (TypeError, ValueError):
                loaded_plan_level = -1
            if loaded_plan_level != self.current_level:
                self._demote_active_plan(
                    "loaded_stale_plan",
                    self.current_level,
                )
                needs_save = True
        if needs_save:
            self._save()

    def _save(self) -> bool:
        if self._cache_safe_save_blocked_reason:
            self._cache_safe_stats["save_suppressed"] += 1
            return False
        try:
            episodic.save_playbook(self.store.playbook_path, self.data)
            return True
        except Exception as exc:
            self._cache_safe_stats["save_errors"] += 1
            print(
                f"EVIDENCE_LOOP playbook save failed: {exc!r}",
                flush=True,
            )
            return False

    def _set_transition_notice(self, reason: str) -> None:
        self._cache_safe_transition_notice = self.current_level
        self._cache_safe_transition_reason = reason
        self._cache_safe_stats["transition_notices"] += 1

    def _demote_active_plan(self, reason: str, level: int) -> int:
        plan = str(self.data.get("plan") or "").strip()
        if not plan:
            return 0
        try:
            plan_level = int(
                self.data.get("plan_level") or self.current_level
            )
        except (TypeError, ValueError):
            plan_level = self.current_level
        self.data["previous_plan"] = plan
        self.data["previous_plan_level"] = plan_level
        self.data["previous_plan_reason"] = reason
        self.data.pop("plan", None)
        self.data["plan_status"] = "cleared"
        self._cache_safe_delta_plan = True
        self._cache_safe_delta_plan_cleared = True
        self._cache_safe_transition_plan_cleared = True
        self._cache_safe_stats["plan_demotions"] += 1
        self._cache_safe_stats["plan_clear_notices"] += 1
        return 1

    def _demote_active_level_facts(self, reason: str, level: int) -> int:
        changed = 0
        for fact in self.data.get("facts", []):
            if not bool(fact.get("active")):
                continue
            if fact.get("scope") != "level":
                continue
            fact["previous_status"] = fact.get("status", "assumed")
            fact["status"] = "assumed"
            fact["created_level"] = int(level)
            fact["demoted_reason"] = reason
            fact["active"] = True
            self._mark_delta(str(fact.get("fact_id") or ""))
            changed += 1
        return changed

    def _mark_delta(self, fact_id: str) -> None:
        fact_id = str(fact_id or "")
        if fact_id:
            self._cache_safe_delta_fact_ids[fact_id] = None

    def note_level(self, level: int) -> None:
        level = max(1, int(level))
        if level == self.current_level:
            return
        self.current_level = level
        self._cache_safe_transition_plan_cleared = False
        self._cache_safe_stats["level_transitions"] += 1
        changed = self._demote_active_level_facts("level_changed", level)
        cleared_plan = self._demote_active_plan("level_changed", level)
        self._cache_safe_stats["level_fact_demotions"] += changed
        if changed or cleared_plan:
            self._set_transition_notice("level_changed")
        self._save()

    def note_reset(self, reset_evidence_id: str) -> int:
        reset_evidence_id = str(reset_evidence_id or "").upper()
        if not reset_evidence_id:
            return 0
        if self.data.get("last_reset_evidence_id") == reset_evidence_id:
            return 0
        self._cache_safe_transition_plan_cleared = False
        self._cache_safe_stats["reset_boundaries"] += 1
        changed = self._demote_active_level_facts(
            "reset_experiment_boundary",
            self.current_level,
        )
        cleared_plan = self._demote_active_plan(
            "reset_experiment_boundary",
            self.current_level,
        )
        self._cache_safe_stats["level_fact_demotions"] += changed
        self.data["last_reset_evidence_id"] = reset_evidence_id
        if changed or cleared_plan:
            self._set_transition_notice("reset_experiment_boundary")
        self._save()
        return changed

    def apply_updates(self, text: str) -> dict[str, Any]:
        updates = episodic.parse_playbook_updates(text)
        valid_evidence = self.store.evidence_refs()
        accepted = 0
        reinforced = 0
        rejected = 0
        redundant = 0
        for update in updates:
            kind = str(update.get("kind") or "").upper()
            if kind == "RETRACT":
                matched = []
                changed = False
                for fact in self.data.get("facts", []):
                    if str(fact.get("fact_id")) == update["fact_id"]:
                        matched.append(fact)
                        if bool(fact.get("active")):
                            fact["active"] = False
                            fact["status"] = "refuted"
                            fact["inactive_reason"] = "retracted"
                            changed = True
                            self._mark_delta(
                                str(fact.get("fact_id") or "")
                            )
                accepted += int(changed)
                redundant += int(bool(matched) and not changed)
                rejected += int(not matched)
                continue
            evidence_list = sorted(
                {
                    str(item).strip().upper()
                    for item in (update.get("evidence") or [])
                    if str(item).strip()
                }
            )
            if kind == "VERIFIED" and (
                not evidence_list
                or any(item not in valid_evidence for item in evidence_list)
            ):
                rejected += 1
                continue
            claim = " ".join(str(update.get("claim") or "").split())
            if not claim:
                rejected += 1
                continue
            scope = str(update.get("scope") or "level")
            claim_key = claim.casefold()
            duplicate = next(
                (
                    item
                    for item in self.data.get("facts", [])
                    if bool(item.get("active"))
                    and " ".join(
                        str(item.get("claim") or "").split()
                    ).casefold()
                    == claim_key
                    and item.get("scope") == scope
                ),
                None,
            )
            if duplicate is not None:
                if kind == "VERIFIED":
                    duplicate["status"] = "verified"
                    duplicate["evidence"] = sorted(
                        set(duplicate.get("evidence") or [])
                        | set(evidence_list)
                    )
                    duplicate["created_level"] = self.current_level
                    duplicate["support_count"] = int(
                        duplicate.get("support_count") or 1
                    ) + 1
                    duplicate.pop("demoted_reason", None)
                    duplicate.pop("previous_status", None)
                    self._mark_delta(str(duplicate.get("fact_id") or ""))
                    accepted += 1
                    reinforced += 1
                else:
                    redundant += 1
                continue
            fact_id = f"PB{int(self.data.get('next_id', 1)):04d}"
            self.data["next_id"] = int(self.data.get("next_id", 1)) + 1
            self.data.setdefault("facts", []).append(
                {
                    "fact_id": fact_id,
                    "claim": claim,
                    "status": "verified" if kind == "VERIFIED" else "assumed",
                    "scope": scope if scope in {"level", "game"} else "level",
                    "evidence": evidence_list,
                    "created_level": self.current_level,
                    "support_count": 1,
                    "active": True,
                }
            )
            self._mark_delta(fact_id)
            accepted += 1
        plan_match = list(PLAN_RE.finditer(str(text or "")))
        if plan_match:
            plan = " ".join(plan_match[-1].group("body").split())[:600]
            if plan:
                self.data["plan"] = plan
                self.data["plan_level"] = self.current_level
                self.data["plan_status"] = "current"
                self._cache_safe_delta_plan = True
                self._cache_safe_delta_plan_cleared = False
        self._cache_safe_stats["updates"] += len(updates) + len(plan_match)
        self._cache_safe_stats["accepted"] += accepted + int(bool(plan_match))
        self._cache_safe_stats["reinforced"] += reinforced
        self._cache_safe_stats["redundant"] += redundant
        self._cache_safe_stats["rejected"] += rejected
        self._cache_safe_stats["plan_updates"] += len(plan_match)
        if updates or plan_match:
            self._save()
        return {
            "updates": len(updates) + len(plan_match),
            "accepted": accepted + int(bool(plan_match)),
            "reinforced": reinforced,
            "redundant": redundant,
            "rejected": rejected,
            "plan_updates": len(plan_match),
        }

    def _render_current(self, config: episodic.EpisodicConfig) -> str:
        active = self.active_facts()
        verified_candidates = [
            fact
            for fact in active
            if fact.get("status") == "verified"
        ]
        assumed_candidates = [
            fact
            for fact in active
            if fact.get("status") == "assumed"
        ]
        verified = _rank_facts_for_prompt(
            verified_candidates,
            config.max_verified_facts,
        )
        assumed = _rank_facts_for_prompt(
            assumed_candidates,
            config.max_assumed_facts,
        )
        for candidates, selected, limit in (
            (
                verified_candidates,
                verified,
                config.max_verified_facts,
            ),
            (
                assumed_candidates,
                assumed,
                config.max_assumed_facts,
            ),
        ):
            self._cache_safe_stats["fact_ranking_candidates"] += len(
                candidates
            )
            self._cache_safe_stats["durable_fact_selections"] += sum(
                fact.get("scope") == "game" for fact in selected
            )
            try:
                retained_naively = {
                    id(fact)
                    for fact in candidates[-max(0, int(limit)) :]
                }
            except (TypeError, ValueError):
                retained_naively = set()
            self._cache_safe_stats["fact_ranking_rescues"] += sum(
                id(fact) not in retained_naively for fact in selected
            )
        refuted = [
            fact
            for fact in self.data.get("facts", [])
            if not bool(fact.get("active"))
            and fact.get("status") == "refuted"
        ][-3:][::-1]
        lines = [
            episodic.PROMPT_HEADER,
            "Use `history_search`, `inspect_frame`, `state_action_lookup`, "
            "`scene_profile`, or `frontier_graph` to recover evidence.",
            "Write `PLAYBOOK VERIFIED: <claim> | evidence=T000001 | "
            "scope=level|game`, `PLAYBOOK ASSUMED: <claim> | scope=level`, "
            "`PLAYBOOK RETRACT: PB0001`, or `PLAYBOOK PLAN: <next test>`.",
            "Verified facts require real transition IDs. A new level demotes "
            "old level facts to assumptions until revalidated.",
        ]
        footer = episodic.PROMPT_FOOTER
        max_chars = max(300, int(config.max_prompt_chars))

        def fits(extra: list[str]) -> bool:
            return (
                len("\n".join([*lines, *extra, footer])) <= max_chars
            )

        if self.data.get("plan"):
            plan_line = (
                f"Plan: {str(self.data['plan'])[: config.fact_chars * 3]}"
            )
        elif self.data.get("previous_plan_reason"):
            reason = str(self.data["previous_plan_reason"])
            plan_line = (
                "Plan status: previous plan was cleared "
                f"({reason}); create a new plan from current evidence."
            )
        else:
            plan_line = ""
        if plan_line:
            available = (
                max_chars
                - len("\n".join(lines))
                - len(footer)
                - 1
            )
            if available > len("Plan: "):
                lines.append(plan_line[:available])

        def append_fact_section(
            heading: str,
            facts: list[dict[str, Any]],
            *,
            include_evidence: bool,
            include_demotion_reason: bool = False,
        ) -> None:
            if not facts:
                return
            section = [heading]
            appended = 0
            for fact in facts:
                evidence = list(fact.get("evidence") or []) if include_evidence else []
                shown_evidence = _latest_evidence_ids(evidence, 3)
                omitted_evidence = max(0, len(evidence) - len(shown_evidence))
                evidence_suffix = ""
                if shown_evidence:
                    evidence_suffix = f" (evidence {','.join(shown_evidence)}"
                    if omitted_evidence:
                        evidence_suffix += f",+{omitted_evidence}"
                    evidence_suffix += ")"
                reason = (
                    str(fact.get("demoted_reason") or "").strip()
                    if include_demotion_reason
                    else ""
                )
                reason_suffix = f" ({reason})" if reason else ""
                line = (
                    f"- {fact['fact_id']} [{fact.get('scope')}] "
                    f"{str(fact.get('claim'))[: config.fact_chars]}"
                    f"{reason_suffix}{evidence_suffix}"
                )
                if not fits([*section, line]):
                    self._cache_safe_stats["fact_prompt_lines_dropped"] += 1
                    continue
                section.append(line)
                appended += 1
                self._cache_safe_stats["fact_prompt_lines_rendered"] += 1
                if omitted_evidence:
                    self._cache_safe_stats[
                        "fact_prompt_evidence_refs_omitted"
                    ] += omitted_evidence
            if appended:
                lines.extend(section)

        append_fact_section(
            "Verified:",
            verified,
            include_evidence=True,
        )
        append_fact_section(
            "Assumed:",
            assumed,
            include_evidence=False,
            include_demotion_reason=True,
        )
        append_fact_section(
            "Refuted:",
            refuted,
            include_evidence=False,
        )
        loop_config = EvidenceLoopConfig.from_env()
        digest, digest_events = _recent_effect_digest(
            self.store,
            self.current_level,
            events_limit=loop_config.effect_digest_events,
            max_chars=loop_config.effect_digest_chars,
            enabled=loop_config.effect_digest,
        )
        if digest and fits(["", digest]):
            lines.extend(["", digest])
            self._cache_safe_stats["effect_digest_renders"] += 1
            self._cache_safe_stats["effect_digest_events"] += digest_events
            self._cache_safe_stats["effect_digest_chars"] += len(digest)
        lines.append(footer)
        block = "\n".join(lines)
        if len(block) <= max_chars:
            return block
        return (
            block[: max_chars - len(footer) - 2]
            + "\n"
            + footer
        )

    def render(self, config: episodic.EpisodicConfig) -> str:
        if (
            self._cache_safe_committed_block is None
            or self._cache_safe_force_refresh
        ):
            self._cache_safe_committed_block = self._render_current(config)
        return self._cache_safe_committed_block

    def force_render(self, config: episodic.EpisodicConfig) -> str:
        self._cache_safe_stats["forced_refreshes"] += 1
        self._cache_safe_force_refresh = True
        try:
            return self.render(config)
        finally:
            self._cache_safe_force_refresh = False

    def consume_transition_notice_detail(self) -> dict[str, Any] | None:
        level = self._cache_safe_transition_notice
        reason = self._cache_safe_transition_reason
        plan_cleared = self._cache_safe_transition_plan_cleared
        if level is None:
            return None
        self._cache_safe_transition_notice = None
        self._cache_safe_transition_reason = None
        self._cache_safe_transition_plan_cleared = False
        self._cache_safe_stats["transition_notices_consumed"] += 1
        return {
            "level": int(level),
            "reason": reason or "state_changed",
            "plan_cleared": plan_cleared,
        }

    def consume_delta(self, config: EvidenceLoopConfig) -> str:
        """Return one bounded delta of facts changed since the prior prompt."""

        fact_ids = list(self._cache_safe_delta_fact_ids)
        plan_changed = self._cache_safe_delta_plan
        plan_cleared = self._cache_safe_delta_plan_cleared
        self._cache_safe_delta_fact_ids.clear()
        self._cache_safe_delta_plan = False
        self._cache_safe_delta_plan_cleared = False
        if not config.active_delta or (
            not fact_ids and not plan_changed and not plan_cleared
        ):
            return ""
        facts = {
            str(fact.get("fact_id")): fact
            for fact in self.data.get("facts", [])
            if fact.get("fact_id")
        }
        lines = [
            "=== ACTIVE EVIDENCE DELTA ===",
            "Playbook changes since the previous analyzer turn. Use them as "
            "working memory and check current evidence before relying on them.",
        ]
        included = 0
        for fact_id in fact_ids:
            fact = facts.get(fact_id)
            if fact is None:
                continue
            if bool(fact.get("active")):
                status = str(fact.get("status") or "assumed").upper()
            else:
                status = str(fact.get("status") or "inactive").upper()
            evidence = list(fact.get("evidence") or [])
            evidence_text = (
                f"; evidence={','.join(_latest_evidence_ids(evidence, 2))}"
                if evidence
                else ""
            )
            claim = str(fact.get("claim") or "").strip()
            lines.append(
                f"- {fact_id} [{status}, {fact.get('scope', 'level')}] "
                f"{claim}{evidence_text}"
            )
            included += 1
        if plan_cleared:
            reason = str(
                self.data.get("previous_plan_reason")
                or "state_boundary"
            )
            lines.append(
                "Plan status: previous plan was cleared "
                f"({reason}); create a new plan from current evidence."
            )
        elif plan_changed and self.data.get("plan"):
            lines.append(f"Plan: {str(self.data['plan']).strip()}")
        lines.append("=== END ACTIVE EVIDENCE DELTA ===")
        block = "\n".join(lines)
        if len(block) > config.active_delta_chars:
            suffix = "\n=== END ACTIVE EVIDENCE DELTA ==="
            block = (
                block[: config.active_delta_chars - len(suffix)].rstrip()
                + suffix
            )
        self._cache_safe_stats["active_delta_emissions"] += 1
        self._cache_safe_stats["active_delta_facts"] += included
        return block

    def consume_transition_notice(self) -> int | None:
        detail = self.consume_transition_notice_detail()
        return int(detail["level"]) if detail is not None else None

    def consume_state_effect_hint(
        self,
        config: EvidenceLoopConfig,
    ) -> str:
        if not config.state_effect_hint:
            return ""
        events = self.store.load_events()
        if not events:
            return ""
        current_hash = str(events[-1].get("after_frame_hash") or "")
        if not current_hash or current_hash in self._cache_safe_state_effect_seen:
            return ""
        current_level = int(self.store.current_level)
        by_action: dict[str, dict[str, Any]] = {}
        for event in events:
            if (
                str(event.get("before_frame_hash") or "") != current_hash
                or int(event.get("level_before") or 0) != current_level
            ):
                continue
            action = " ".join(str(event.get("action") or "").split())[:40]
            if not action:
                continue
            effect = str(event.get("effect") or "")
            if effect in {"gameplay_change", "shape_change"}:
                kind = "progress"
            elif effect == "level_completed":
                kind = "level_completed"
            elif effect in {"noop", "hud_only"}:
                kind = "noop"
            else:
                continue
            entry = by_action.setdefault(
                action,
                {"kinds": set(), "evidence": []},
            )
            entry["kinds"].add(kind)
            evidence_id = str(event.get("evidence_id") or "")
            if evidence_id:
                entry["evidence"].append(evidence_id)
        stable: list[tuple[int, str, str, list[str]]] = []
        for action, entry in by_action.items():
            kinds = set(entry["kinds"])
            success = bool(
                kinds & {"progress", "level_completed"}
            )
            noop = "noop" in kinds
            if success and noop:
                self._cache_safe_stats[
                    "state_effect_hint_conflicts_skipped"
                ] += 1
                continue
            if success:
                label = (
                    "level_completed"
                    if "level_completed" in kinds
                    else "progress"
                )
                priority = 0
            elif noop:
                label = "known noop"
                priority = 1
            else:
                continue
            stable.append(
                (
                    priority,
                    action,
                    label,
                    _latest_evidence_ids(entry["evidence"], 2),
                )
            )
        if not stable:
            self._cache_safe_state_effect_seen.add(current_hash)
            return ""
        stable.sort(key=lambda item: item[0])
        stable = stable[: config.state_effect_hint_actions]
        header = "=== CURRENT-STATE ACTION EFFECT MEMORY ==="
        footer = "=== END CURRENT-STATE ACTION EFFECT MEMORY ==="
        lines = [
            header,
            "Advisory only, from earlier actions in this game at the same "
            "observable state. Inspect current evidence and choose freely.",
        ]
        for _, action, label, evidence in stable:
            suffix = (
                f" ({','.join(evidence)})" if evidence else ""
            )
            lines.append(f"- {action} -> {label}{suffix}")
        lines.append(footer)
        block = "\n".join(lines)
        if len(block) > config.state_effect_hint_chars:
            suffix = "\n" + footer
            block = (
                block[
                    : config.state_effect_hint_chars - len(suffix)
                ].rstrip()
                + suffix
            )
        self._cache_safe_state_effect_seen.add(current_hash)
        self._cache_safe_stats["state_effect_hint_renders"] += 1
        self._cache_safe_stats["state_effect_hint_success_actions"] += sum(
            item[0] == 0 for item in stable
        )
        self._cache_safe_stats["state_effect_hint_noop_actions"] += sum(
            item[0] == 1 for item in stable
        )
        return block

    def stats_snapshot(self) -> dict[str, int]:
        return {
            key: int(value)
            for key, value in self._cache_safe_stats.items()
        }


def summarize_retrieval_text(text: str) -> dict[str, Any]:
    """Summarize model-authored retrieval and evidence references."""

    value = str(text or "")
    helper_counts: dict[str, int] = {}
    for match in HELPER_RE.finditer(value):
        name = match.group(1)
        helper_counts[name] = helper_counts.get(name, 0) + 1
    evidence_refs = sorted(
        {item.upper() for item in EVIDENCE_RE.findall(value)}
    )
    fact_refs = sorted(
        {item.upper() for item in FACT_RE.findall(value)}
    )
    return {
        "helper_counts": helper_counts,
        "helper_call_sites": sum(helper_counts.values()),
        "evidence_refs": evidence_refs,
        "fact_refs": fact_refs,
        "action_call_present": bool(ACTION_CALL_RE.search(value)),
        "retrieval_present": bool(
            helper_counts or evidence_refs or fact_refs
        ),
    }


def _transition_notice_text(detail: dict[str, Any]) -> str:
    level = max(1, int(detail.get("level") or 1))
    reason = str(detail.get("reason") or "state_changed")
    if reason == "reset_experiment_boundary":
        boundary = "A RESET created a new experiment boundary."
    else:
        boundary = f"The run entered level {level}."
    return (
        "=== CACHE-SAFE PLAYBOOK TRANSITION ===\n"
        f"{boundary} The cached system playbook may still show "
        "level-local facts under Verified. Treat those facts as Assumed "
        "hypotheses until current-level evidence revalidates them. "
        + (
            "The previous level-scoped plan was cleared; create a new plan "
            "from current evidence. "
            if detail.get("plan_cleared")
            else ""
        )
        +
        "Lossless transition evidence remains queryable.\n"
        "=== END CACHE-SAFE PLAYBOOK TRANSITION ==="
    )


def _new_metrics(
    session_name: str,
    metrics_path: Path,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "session_name": session_name,
        "metrics_path": str(metrics_path),
        "metrics": {
            "turns": 0,
            "retrieval_turns": 0,
            "retrieval_turn_with_action_call": 0,
            "retrieval_turn_with_transition": 0,
            "retrieval_turn_with_gameplay_change": 0,
            "retrieval_turn_with_level_complete": 0,
            "retrieval_turn_with_noop_or_hud": 0,
            "helper_call_sites": {name: 0 for name in HELPER_NAMES},
            "evidence_refs": 0,
            "fact_refs": 0,
            "context_trims": 0,
            "playbook_prompt_refreshes": 0,
            "playbook_prompt_fallbacks": 0,
            "playbook_updates": 0,
            "playbook_accepted": 0,
            "playbook_reinforced": 0,
            "playbook_redundant": 0,
            "playbook_rejected": 0,
            "playbook_plan_updates": 0,
            "playbook_level_transitions": 0,
            "playbook_reset_boundaries": 0,
            "playbook_level_fact_demotions": 0,
            "playbook_plan_demotions": 0,
            "playbook_plan_clear_notices": 0,
            "playbook_transition_notices": 0,
            "playbook_transition_notices_consumed": 0,
            "playbook_forced_refreshes": 0,
            "playbook_active_delta_emissions": 0,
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
            "playbook_load_recoveries": 0,
            "playbook_load_dropped_facts": 0,
            "playbook_load_downgraded_facts": 0,
            "playbook_load_repair_blocked": 0,
            "playbook_save_suppressed": 0,
            "playbook_save_errors": 0,
            "playbook_state_effect_hint_renders": 0,
            "playbook_state_effect_hint_success_actions": 0,
            "playbook_state_effect_hint_noop_actions": 0,
            "playbook_state_effect_hint_conflicts_skipped": 0,
            "events_file_recoveries": 0,
            "events_file_discarded_lines": 0,
            "events_file_append_blocked": 0,
            "unknown_fact_refs": 0,
            "active_fact_count": 0,
            "fact_usage": {},
            "fact_utility_shadow": {},
        },
        "recent_retrieval_turns": [],
        "last_retrieval_at": None,
        "last_context_trim_at": None,
    }


def _persist(agent: Any, state: dict[str, Any]) -> None:
    metrics_path = Path(state["metrics_path"])
    controller = getattr(agent, "_episodic_controller", None)
    if controller is not None:
        try:
            state["metrics"]["active_fact_count"] = len(
                controller.playbook.active_facts()
            )
            state["metrics"]["playbook_prompt_refreshes"] = int(
                getattr(controller, "prompt_refreshes", 0)
            )
            state["metrics"]["playbook_prompt_fallbacks"] = int(
                getattr(controller, "prompt_fallbacks", 0)
            )
            playbook = getattr(controller, "playbook", None)
            snapshot = getattr(playbook, "stats_snapshot", None)
            if callable(snapshot):
                stats = dict(snapshot())
                mapping = {
                    "updates": "playbook_updates",
                    "accepted": "playbook_accepted",
                    "reinforced": "playbook_reinforced",
                    "redundant": "playbook_redundant",
                    "rejected": "playbook_rejected",
                    "plan_updates": "playbook_plan_updates",
                    "level_transitions": "playbook_level_transitions",
                    "reset_boundaries": "playbook_reset_boundaries",
                    "level_fact_demotions": (
                        "playbook_level_fact_demotions"
                    ),
                    "plan_demotions": "playbook_plan_demotions",
                    "plan_clear_notices": (
                        "playbook_plan_clear_notices"
                    ),
                    "transition_notices": (
                        "playbook_transition_notices"
                    ),
                    "transition_notices_consumed": (
                        "playbook_transition_notices_consumed"
                    ),
                    "forced_refreshes": "playbook_forced_refreshes",
                    "active_delta_emissions": (
                        "playbook_active_delta_emissions"
                    ),
                    "active_delta_facts": "playbook_active_delta_facts",
                    "fact_ranking_candidates": (
                        "playbook_fact_ranking_candidates"
                    ),
                    "durable_fact_selections": (
                        "playbook_durable_fact_selections"
                    ),
                    "fact_ranking_rescues": (
                        "playbook_fact_ranking_rescues"
                    ),
                    "effect_digest_renders": (
                        "playbook_effect_digest_renders"
                    ),
                    "effect_digest_events": (
                        "playbook_effect_digest_events"
                    ),
                    "effect_digest_chars": (
                        "playbook_effect_digest_chars"
                    ),
                    "fact_prompt_lines_rendered": (
                        "playbook_fact_prompt_lines_rendered"
                    ),
                    "fact_prompt_lines_dropped": (
                        "playbook_fact_prompt_lines_dropped"
                    ),
                    "fact_prompt_evidence_refs_omitted": (
                        "playbook_fact_prompt_evidence_refs_omitted"
                    ),
                    "load_recoveries": "playbook_load_recoveries",
                    "load_dropped_facts": (
                        "playbook_load_dropped_facts"
                    ),
                    "load_downgraded_facts": (
                        "playbook_load_downgraded_facts"
                    ),
                    "load_repair_blocked": (
                        "playbook_load_repair_blocked"
                    ),
                    "save_suppressed": (
                        "playbook_save_suppressed"
                    ),
                    "save_errors": "playbook_save_errors",
                    "state_effect_hint_renders": (
                        "playbook_state_effect_hint_renders"
                    ),
                    "state_effect_hint_success_actions": (
                        "playbook_state_effect_hint_success_actions"
                    ),
                    "state_effect_hint_noop_actions": (
                        "playbook_state_effect_hint_noop_actions"
                    ),
                    "state_effect_hint_conflicts_skipped": (
                        "playbook_state_effect_hint_conflicts_skipped"
                    ),
                }
                for source, destination in mapping.items():
                    state["metrics"][destination] = int(
                        stats.get(source, 0)
                    )
            recovery = getattr(controller.store, "events_recovery", None)
            if isinstance(recovery, dict):
                state["metrics"]["events_file_recoveries"] = 1
                try:
                    state["metrics"]["events_file_discarded_lines"] = max(
                        0,
                        int(recovery.get("discarded_lines") or 0),
                    )
                except (TypeError, ValueError):
                    state["metrics"]["events_file_discarded_lines"] = 0
            state["metrics"]["events_file_append_blocked"] = int(
                bool(
                    getattr(
                        controller.store,
                        "events_append_blocked",
                        False,
                    )
                )
            )
        except Exception:
            pass
    episodic._atomic_write_text(
        metrics_path,
        json.dumps(state, indent=2, sort_keys=True) + "\n",
    )


def _metrics_for(
    agent: Any,
    state_path: Path,
    config: EvidenceLoopConfig,
) -> dict[str, Any]:
    key = str(Path(state_path).resolve())
    current = getattr(agent, "_evidence_loop_metrics", None)
    if isinstance(current, dict) and current.get("_state_path") == key:
        return current
    session_name = episodic._session_name(Path(state_path))
    metrics_path = Path(config.metrics_root) / f"{session_name}.json"
    state = _new_metrics(session_name, metrics_path)
    state["_state_path"] = key
    agent._evidence_loop_metrics = state
    _persist(agent, state)
    return state


def _event_summary(events: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "gameplay_changes": sum(
            bool(event.get("gameplay_changed")) for event in events
        ),
        "level_completions": sum(
            event.get("effect") == "level_completed" for event in events
        ),
        "noop_or_hud": sum(
            event.get("effect") in {"noop", "hud_only"}
            for event in events
        ),
    }


def install(
    tool_agent_cls: type,
    load_runtime_state: Any,
    *,
    strict: bool = False,
    status_path: Path | None = None,
    config: EvidenceLoopConfig | None = None,
) -> dict[str, Any]:
    """Install episodic memory plus retrieval-adoption telemetry."""

    config = config or EvidenceLoopConfig.from_env()
    if not config.enabled:
        return {
            "installed": False,
            "enabled": False,
            "reason": "disabled_by_config",
        }
    episodic_status = episodic.install(
        tool_agent_cls,
        load_runtime_state,
        playbook_factory=CacheSafeEvidencePlaybook,
        strict=strict,
        status_path=None,
    )
    if not episodic_status.get("installed"):
        result = {
            **episodic_status,
            "evidence_loop": {
                "installed": False,
                "reason": "episodic_controller_unavailable",
            },
        }
        if status_path is not None:
            episodic._atomic_write_text(
                Path(status_path),
                json.dumps(result, indent=2, sort_keys=True) + "\n",
            )
        return result
    if getattr(tool_agent_cls, "_evidence_loop_installed", False):
        return {
            **episodic_status,
            "evidence_loop": {
                "installed": True,
                "reason": "already_installed",
            },
        }

    original_analyze = tool_agent_cls.analyze
    original_prompt = tool_agent_cls._build_user_prompt
    original_note_evicted = getattr(
        tool_agent_cls,
        "_note_history_evicted",
        None,
    )

    def analyze(self: Any, *args: Any, **kwargs: Any):
        state_path = kwargs.get("state_path")
        if state_path is None and args:
            state_path = args[0]
        controller = getattr(self, "_episodic_controller", None)
        before_count = 0
        if controller is not None:
            try:
                before_count = len(controller.store.load_events())
            except Exception:
                pass
        previous_ids = {
            id(message)
            for message in getattr(self, "_history_messages", [])
            if isinstance(message, dict) and message.get("role") == "assistant"
        }

        result = original_analyze(self, *args, **kwargs)

        if state_path is None:
            return result
        try:
            state = _metrics_for(self, Path(state_path), config)
            controller = getattr(self, "_episodic_controller", None)
            if controller is None:
                return result
            events = controller.store.load_events()
            new_events = events[before_count:]
            text = episodic._latest_new_assistant_text(
                getattr(self, "_history_messages", []),
                previous_ids,
            )
            usage = summarize_retrieval_text(text)
            effect = _event_summary(new_events)
            metrics = state["metrics"]
            playbook = getattr(controller, "playbook", None)
            known_fact_ids = {
                str(fact.get("fact_id") or "")
                for fact in getattr(playbook, "data", {}).get("facts", [])
                if isinstance(fact, dict) and fact.get("fact_id")
            }
            known_fact_refs = [
                fact_id
                for fact_id in usage["fact_refs"]
                if fact_id in known_fact_ids
            ]
            metrics["unknown_fact_refs"] += (
                len(usage["fact_refs"]) - len(known_fact_refs)
            )
            metrics["turns"] += 1
            for name in HELPER_NAMES:
                metrics["helper_call_sites"][name] += int(
                    usage["helper_counts"].get(name, 0)
                )
            metrics["evidence_refs"] += len(usage["evidence_refs"])
            metrics["fact_refs"] += len(usage["fact_refs"])
            if usage["retrieval_present"]:
                metrics["retrieval_turns"] += 1
                metrics["retrieval_turn_with_action_call"] += int(
                    usage["action_call_present"]
                )
                metrics["retrieval_turn_with_transition"] += int(
                    bool(new_events)
                )
                metrics["retrieval_turn_with_gameplay_change"] += int(
                    effect["gameplay_changes"] > 0
                )
                metrics["retrieval_turn_with_level_complete"] += int(
                    effect["level_completions"] > 0
                )
                metrics["retrieval_turn_with_noop_or_hud"] += int(
                    effect["noop_or_hud"] > 0
                )
                state["last_retrieval_at"] = datetime.now(
                    timezone.utc
                ).isoformat()
                state["recent_retrieval_turns"].append(
                    {
                        "at": state["last_retrieval_at"],
                        "helper_counts": usage["helper_counts"],
                        "evidence_refs": usage["evidence_refs"][:12],
                        "fact_refs": usage["fact_refs"][:12],
                        "action_call_present": usage["action_call_present"],
                        "transitions_added": len(new_events),
                        **effect,
                    }
                )
                limit = max(1, int(config.recent_turn_limit))
                state["recent_retrieval_turns"] = state[
                    "recent_retrieval_turns"
                ][-limit:]
            for fact_id in known_fact_refs:
                entry = metrics["fact_usage"].setdefault(
                    fact_id,
                    {
                        "citations": 0,
                        "action_turns": 0,
                        "transition_turns": 0,
                        "gameplay_change_turns": 0,
                        "level_completion_turns": 0,
                        "positive_turns": 0,
                        "noop_or_hud_turns": 0,
                        "last_cited_at": None,
                    },
                )
                entry["citations"] += 1
                entry["action_turns"] += int(
                    usage["action_call_present"]
                )
                entry["transition_turns"] += int(bool(new_events))
                entry["gameplay_change_turns"] += int(
                    effect["gameplay_changes"] > 0
                )
                entry["level_completion_turns"] += int(
                    effect["level_completions"] > 0
                )
                entry["positive_turns"] += int(
                    effect["gameplay_changes"] > 0
                    or effect["level_completions"] > 0
                )
                entry["noop_or_hud_turns"] += int(
                    effect["noop_or_hud"] > 0
                )
                entry["last_cited_at"] = datetime.now(
                    timezone.utc
                ).isoformat()
            if len(metrics["fact_usage"]) > 64:
                keep = sorted(
                    metrics["fact_usage"].items(),
                    key=lambda item: str(
                        item[1].get("last_cited_at") or ""
                    ),
                    reverse=True,
                )[:64]
                metrics["fact_usage"] = dict(keep)
            shadow = {}
            for fact_id, entry in metrics["fact_usage"].items():
                positive = int(entry.get("positive_turns") or 0)
                negative = int(entry.get("noop_or_hud_turns") or 0)
                citations = int(entry.get("citations") or 0)
                observed = positive + negative
                score = (positive + 1.0) / (observed + 2.0)
                shadow[fact_id] = {
                    "smoothed_success_rate": score,
                    "observed_effect_turns": observed,
                    "eligible_for_future_ranking": (
                        citations >= 3 and observed >= 2
                    ),
                    "behavior_change_applied": False,
                }
            metrics["fact_utility_shadow"] = shadow
            _persist(self, state)
        except Exception as exc:
            print(
                f"EVIDENCE_LOOP telemetry error ignored: {exc!r}",
                flush=True,
            )
        return result

    def build_user_prompt(self: Any, *args: Any, **kwargs: Any) -> str:
        prompt = original_prompt(self, *args, **kwargs)
        controller = getattr(self, "_episodic_controller", None)
        playbook = getattr(controller, "playbook", None)
        consume_state_effect = getattr(
            playbook,
            "consume_state_effect_hint",
            None,
        )
        if callable(consume_state_effect):
            try:
                hint = consume_state_effect(config)
                if hint:
                    prompt += "\n\n" + hint
            except Exception as exc:
                print(
                    f"EVIDENCE_LOOP state-effect hint error ignored: {exc!r}",
                    flush=True,
                )
        consume = getattr(
            playbook,
            "consume_transition_notice_detail",
            None,
        )
        if callable(consume):
            try:
                detail = consume()
                if detail:
                    prompt += "\n\n" + _transition_notice_text(detail)
            except Exception as exc:
                print(
                    f"EVIDENCE_LOOP transition notice error ignored: {exc!r}",
                    flush=True,
                )
        consume_delta = getattr(playbook, "consume_delta", None)
        if callable(consume_delta):
            try:
                delta = consume_delta(config)
                if delta:
                    prompt += "\n\n" + delta
            except Exception as exc:
                print(
                    f"EVIDENCE_LOOP active-delta error ignored: {exc!r}",
                    flush=True,
                )
        return prompt

    def note_history_evicted(self: Any):
        result = (
            original_note_evicted(self)
            if callable(original_note_evicted)
            else None
        )
        controller = getattr(self, "_episodic_controller", None)
        playbook = getattr(controller, "playbook", None)
        episodic_config = getattr(controller, "config", None)
        force_render = getattr(playbook, "force_render", None)
        refresh = getattr(controller, "refresh_system_prompt", None)
        try:
            if callable(force_render) and episodic_config is not None:
                force_render(episodic_config)
            if callable(refresh):
                refresh(self)
        except Exception as exc:
            print(
                f"EVIDENCE_LOOP trim refresh error ignored: {exc!r}",
                flush=True,
            )
        metrics = getattr(self, "_evidence_loop_metrics", None)
        if isinstance(metrics, dict):
            metrics["metrics"]["context_trims"] += 1
            metrics["last_context_trim_at"] = datetime.now(
                timezone.utc
            ).isoformat()
            _persist(self, metrics)
        return result

    tool_agent_cls.analyze = analyze
    tool_agent_cls._build_user_prompt = build_user_prompt
    if callable(original_note_evicted):
        tool_agent_cls._note_history_evicted = note_history_evicted
    tool_agent_cls._evidence_loop_installed = True
    tool_agent_cls._evidence_loop_config = config
    result = {
        **episodic_status,
        "evidence_loop": {
            "installed": True,
            "enabled": True,
            "metrics_root": config.metrics_root,
            "retrieval_helpers": list(HELPER_NAMES),
            "adoption_is_call_site_telemetry": True,
            "playbook_class": "CacheSafeEvidencePlaybook",
            "prompt_commit_policy": "context_trim_only",
            "metrics": asdict(config),
        },
    }
    if status_path is not None:
        episodic._atomic_write_text(
            Path(status_path),
            json.dumps(result, indent=2, sort_keys=True) + "\n",
        )
    return result


def run_self_test() -> dict[str, Any]:
    sample = summarize_retrieval_text(
        "history_search(action='UP')\n"
        "PLAYBOOK VERIFIED: PB0001 evidence=T000123\n"
        "action([{'action':'UP'}])"
    )
    expected = (
        sample["helper_counts"].get("history_search") == 1
        and sample["evidence_refs"] == ["T000123"]
        and sample["fact_refs"] == ["PB0001"]
        and sample["action_call_present"] is True
        and sample["retrieval_present"] is True
    )
    return {
        "ok": bool(expected),
        "sample": sample,
    }
