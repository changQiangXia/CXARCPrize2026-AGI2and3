"""Lossless episodic evidence and evidence-linked playbook for Duck ARC3 runs.

The controller keeps the scored model frozen.  It mirrors the runtime's full
frame history into a bounded, deduplicated append-only store, exposes compact
inspection/search helpers inside the existing Python sandbox, and persists a
small playbook whose verified claims must cite real transition IDs.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import time
import textwrap
import threading
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Iterable


SCHEMA_VERSION = 1
PROMPT_HEADER = "=== EVIDENCE-LINKED PLAYBOOK ==="
PROMPT_FOOTER = "=== END EVIDENCE-LINKED PLAYBOOK ==="
EVIDENCE_ID_RE = re.compile(r"\b(T\d{6,})\b", re.IGNORECASE)
_ATOMIC_FILE_LOCKS: dict[str, threading.Lock] = {}
_ATOMIC_FILE_LOCKS_GUARD = threading.Lock()


def _atomic_write_text(destination: Path, text: str) -> None:
    destination = Path(destination)
    key = str(destination.absolute())
    with _ATOMIC_FILE_LOCKS_GUARD:
        lock = _ATOMIC_FILE_LOCKS.setdefault(key, threading.Lock())
    with lock:
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(
            f".{destination.name}.{os.getpid()}."
            f"{threading.get_ident()}.tmp"
        )
        try:
            temporary.write_text(text, encoding="utf-8")
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)


class EpisodicMemoryError(ValueError):
    """An episodic event or playbook update is malformed."""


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
class EpisodicConfig:
    enabled: bool = True
    store_root: str = "/kaggle/working/episodic_store"
    metrics_root: str = "/kaggle/working/episodic_metrics"
    max_prompt_chars: int = 1_250
    max_verified_facts: int = 8
    max_assumed_facts: int = 3
    fact_chars: int = 180
    history_window: int = 32
    frame_dedup: bool = True

    @classmethod
    def from_env(
        cls,
        environ: dict[str, str] | None = None,
    ) -> "EpisodicConfig":
        env = os.environ if environ is None else environ
        return cls(
            enabled=_as_bool(env.get("ARC3_EPISODIC_MEMORY"), True),
            store_root=env.get(
                "ARC3_EPISODIC_STORE_ROOT",
                "/kaggle/working/episodic_store",
            ),
            metrics_root=env.get(
                "ARC3_EPISODIC_METRICS_ROOT",
                "/kaggle/working/episodic_metrics",
            ),
            max_prompt_chars=_as_int(
                env.get("ARC3_EPISODIC_MAX_PROMPT_CHARS"),
                1_250,
                300,
            ),
            max_verified_facts=_as_int(
                env.get("ARC3_EPISODIC_MAX_VERIFIED"),
                8,
                1,
            ),
            max_assumed_facts=_as_int(
                env.get("ARC3_EPISODIC_MAX_ASSUMED"),
                3,
                0,
            ),
            fact_chars=_as_int(
                env.get("ARC3_EPISODIC_FACT_CHARS"),
                180,
                40,
            ),
            history_window=_as_int(
                env.get("ARC3_EPISODIC_HISTORY_WINDOW"),
                32,
                4,
            ),
            frame_dedup=_as_bool(
                env.get("ARC3_EPISODIC_FRAME_DEDUP"),
                True,
            ),
        )


def _normalize_grid(value: Any) -> list[list[int]]:
    grid = getattr(value, "grid", value)
    if not isinstance(grid, (list, tuple)):
        return []
    rows: list[list[int]] = []
    for raw_row in grid:
        if not isinstance(raw_row, (list, tuple)):
            return []
        row: list[int] = []
        for raw_cell in raw_row:
            try:
                row.append(int(raw_cell))
            except (TypeError, ValueError):
                row.append(0)
        rows.append(row)
    return rows


def _frame_meta(frame: Any) -> tuple[list[list[int]], int, int]:
    grid = _normalize_grid(frame)
    try:
        step = max(0, int(getattr(frame, "step", 0) or 0))
    except (TypeError, ValueError):
        step = 0
    try:
        level = max(1, int(getattr(frame, "level", 1) or 1))
    except (TypeError, ValueError):
        level = 1
    return grid, step, level


def grid_digest(grid: Any) -> str:
    """Stable digest without depending on Python's salted ``hash``."""

    rows = _normalize_grid(grid)
    if not rows:
        return "empty"
    hasher = hashlib.blake2b(digest_size=16)
    width = max((len(row) for row in rows), default=0)
    hasher.update(len(rows).to_bytes(4, "big"))
    hasher.update(width.to_bytes(4, "big"))
    for row in rows:
        padded = [*row, *([0] * (width - len(row)))]
        hasher.update(
            b"".join(
                int(cell).to_bytes(2, "big", signed=True)
                for cell in padded
            )
        )
    return hasher.hexdigest()


def _bbox(
    before: list[list[int]],
    after: list[list[int]],
) -> list[int] | None:
    if not before or not after:
        return None
    if len(before) != len(after) or any(
        len(left) != len(right) for left, right in zip(before, after)
    ):
        return None
    changed = [
        (row, col)
        for row, (left, right) in enumerate(zip(before, after))
        for col, (a, b) in enumerate(zip(left, right))
        if a != b
    ]
    if not changed:
        return None
    rows = [item[0] for item in changed]
    cols = [item[1] for item in changed]
    return [min(cols), max(cols) + 1, min(rows), max(rows) + 1]


def effect_class(
    before: list[list[int]],
    after: list[list[int]],
    *,
    level_before: int,
    level_after: int,
    result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Classify one settled transition using observable evidence only."""

    result = result or {}
    if level_after > level_before or result.get("level_completed"):
        name = "level_completed"
    elif not before or not after:
        name = "unknown"
    elif len(before) != len(after) or any(
        len(left) != len(right) for left, right in zip(before, after)
    ):
        name = "shape_change"
    else:
        changed = [
            (row, col)
            for row, (left, right) in enumerate(zip(before, after))
            for col, (a, b) in enumerate(zip(left, right))
            if a != b
        ]
        if not changed:
            name = "noop"
        else:
            height, width = len(after), len(after[0]) if after else 0
            border = 2
            interior_changed = any(
                border <= row < height - border
                and border <= col < width - border
                for row, col in changed
            )
            if not interior_changed:
                name = "hud_only"
            elif result.get("gameplay_changed") is False:
                name = "hud_only"
            else:
                name = "gameplay_change"
    return {
        "effect": name,
        "changed_cells": (
            sum(
                int(a != b)
                for left, right in zip(before, after)
                for a, b in zip(left, right)
            )
            if before
            and after
            and len(before) == len(after)
            and all(len(a) == len(b) for a, b in zip(before, after))
            else None
        ),
        "bbox": _bbox(before, after),
        "board_changed": bool(
            result.get("board_changed")
            if result.get("board_changed") is not None
            else (before != after)
        ),
        "gameplay_changed": bool(
            result.get("gameplay_changed")
            if result.get("gameplay_changed") is not None
            else name == "gameplay_change"
        ),
    }


def evidence_id(index: int) -> str:
    return f"T{max(1, int(index)):06d}"


def _safe_name(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("._")
    return cleaned[:120] or "session"


class EpisodicStore:
    """Per-session append-only transition ledger plus deduplicated frames."""

    def __init__(
        self,
        root: Path,
        session_name: str,
        *,
        frame_dedup: bool = True,
    ) -> None:
        self.root = Path(root)
        self.session_name = _safe_name(session_name)
        self.session_dir = self.root / self.session_name
        self.frames_dir = self.session_dir / "frames"
        self.events_path = self.session_dir / "events.jsonl"
        self.playbook_path = self.session_dir / "playbook.json"
        self.manifest_path = self.session_dir / "manifest.json"
        self.frame_dedup = bool(frame_dedup)
        self.frames_dir.mkdir(parents=True, exist_ok=True)
        self.current_level = 1
        self.events_recovery: dict[str, Any] | None = None
        self.events_append_blocked = False

    def _write_frame(self, grid: list[list[int]], step: int, level: int) -> str:
        digest = grid_digest(grid)
        path = self.frames_dir / f"{digest}.json"
        if not path.exists() or not self.frame_dedup:
            payload = {
                "schema_version": SCHEMA_VERSION,
                "grid": grid,
                "step": int(step),
                "level": int(level),
                "grid_hash": digest,
            }
            _atomic_write_text(
                path,
                json.dumps(payload, separators=(",", ":")) + "\n",
            )
        return digest

    def load_events(self) -> list[dict[str, Any]]:
        if not self.events_path.exists():
            return []
        events: list[dict[str, Any]] = []
        try:
            lines = self.events_path.read_text(
                encoding="utf-8"
            ).splitlines()
        except (OSError, UnicodeError) as exc:
            backup = _backup_playbook(self.events_path, "corrupt")
            self.events_recovery = {
                "status": "recovered_unreadable_events",
                "error": type(exc).__name__,
                "backup": backup,
                "valid_events": 0,
                "discarded_lines": 1,
            }
            if backup:
                _atomic_write_text(self.events_path, "")
            else:
                self.events_append_blocked = True
                self.events_recovery["status"] = "recovery_blocked"
                self.events_recovery["reason"] = (
                    "pre_repair_backup_unavailable"
                )
            return events
        recovery_reason: str | None = None
        discarded_lines = 0
        for line_number, line in enumerate(lines, 1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                recovery_reason = "malformed_jsonl"
                discarded_lines += len(lines) - line_number + 1
                break
            expected_index = len(events)
            expected_id = evidence_id(expected_index + 1)
            if (
                not isinstance(value, dict)
                or value.get("index") != expected_index
                or str(value.get("evidence_id") or "") != expected_id
            ):
                recovery_reason = "non_contiguous_jsonl"
                discarded_lines += len(lines) - line_number + 1
                break
            events.append(value)
        if recovery_reason is not None:
            backup = _backup_playbook(self.events_path, recovery_reason)
            self.events_recovery = {
                "status": "recovered",
                "reason": recovery_reason,
                "backup": backup,
                "valid_events": len(events),
                "discarded_lines": discarded_lines,
            }
            if backup:
                cleaned = "".join(
                    json.dumps(item, sort_keys=True) + "\n"
                    for item in events
                )
                _atomic_write_text(self.events_path, cleaned)
            else:
                self.events_append_blocked = True
                self.events_recovery["status"] = "recovery_blocked"
                self.events_recovery[
                    "blocked_reason"
                ] = "pre_repair_backup_unavailable"
        return events

    def evidence_refs(self) -> set[str]:
        return {str(item.get("evidence_id")) for item in self.load_events()}

    def sync(
        self,
        current_frame: Any,
        history: Iterable[Any],
    ) -> dict[str, Any]:
        entries = list(history or [])
        existing = self.load_events()
        start = (
            len(entries)
            if self.events_append_blocked
            else min(len(existing), len(entries))
        )
        appended = 0
        self.session_dir.mkdir(parents=True, exist_ok=True)
        with self.events_path.open("a", encoding="utf-8") as handle:
            for index in range(start, len(entries)):
                entry = entries[index]
                after_frame = getattr(entry, "frame", None)
                after_grid, step, level = _frame_meta(after_frame)
                if index > 0:
                    before_frame = getattr(entries[index - 1], "frame", None)
                else:
                    before_frame = None
                before_grid, _, before_level = _frame_meta(before_frame)
                result = (
                    dict(getattr(entry, "result", {}) or {})
                    if isinstance(getattr(entry, "result", {}), dict)
                    else {}
                )
                effect = effect_class(
                    before_grid,
                    after_grid,
                    level_before=before_level,
                    level_after=level,
                    result=result,
                )
                after_hash = self._write_frame(after_grid, step, level)
                before_hash = (
                    grid_digest(before_grid) if before_grid else None
                )
                payload = {
                    "schema_version": SCHEMA_VERSION,
                    "evidence_id": evidence_id(index + 1),
                    "index": index,
                    "action": str(getattr(entry, "action", "") or ""),
                    "level_before": before_level,
                    "level_after": level,
                    "step_before": max(0, step - 1),
                    "step_after": step,
                    "state": str(result.get("state") or "UNKNOWN"),
                    "before_frame_hash": before_hash,
                    "after_frame_hash": after_hash,
                    **effect,
                }
                handle.write(json.dumps(payload, sort_keys=True) + "\n")
                appended += 1
        current_grid, current_step, current_level = _frame_meta(current_frame)
        current_hash = (
            self._write_frame(current_grid, current_step, current_level)
            if current_grid
            else None
        )
        self.current_level = current_level
        manifest = {
            "schema_version": SCHEMA_VERSION,
            "session_name": self.session_name,
            "transition_count": len(existing) + appended,
            "current_level": current_level,
            "current_step": current_step,
            "current_frame_hash": current_hash,
        }
        if self.events_recovery is not None:
            manifest["events_recovery"] = dict(self.events_recovery)
        _atomic_write_text(
            self.manifest_path,
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        )
        return {
            **manifest,
            "appended": appended,
            "events_path": str(self.events_path),
            "playbook_path": str(self.playbook_path),
        }


def _backup_playbook(path: Path, reason: str) -> str | None:
    if not path.is_file():
        return None
    backup = path.with_name(
        f"{path.name}.{reason}.{int(time.time_ns())}.bak"
    )
    try:
        shutil.copy2(path, backup)
        return str(backup)
    except OSError:
        return None


def _sanitize_playbook(payload: dict[str, Any]) -> dict[str, Any]:
    sanitized = dict(payload)
    sanitized.pop("_load_sanitization", None)
    raw_facts = payload.get("facts")
    facts = raw_facts if isinstance(raw_facts, list) else []
    clean_facts: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    dropped_facts = 0
    downgraded_facts = 0
    max_fact_number = 0
    for raw in facts:
        if not isinstance(raw, dict):
            dropped_facts += 1
            continue
        fact_id = str(raw.get("fact_id") or "").strip().upper()
        match = re.fullmatch(r"PB(\d+)", fact_id)
        claim = " ".join(str(raw.get("claim") or "").split())
        if not match or not claim or fact_id in seen_ids:
            dropped_facts += 1
            continue
        scope = str(raw.get("scope") or "level").lower()
        if scope not in {"level", "game"}:
            dropped_facts += 1
            continue
        status = str(raw.get("status") or "assumed").lower()
        if status not in {"verified", "assumed", "refuted"}:
            dropped_facts += 1
            continue
        evidence = sorted(
            {
                item.upper()
                for item in (raw.get("evidence") or [])
                if EVIDENCE_ID_RE.fullmatch(str(item).strip())
            }
        )
        if status == "verified" and not evidence:
            status = "assumed"
            downgraded_facts += 1
        fact = dict(raw)
        fact.update(
            {
                "fact_id": fact_id,
                "claim": claim[:240],
                "scope": scope,
                "status": status,
                "evidence": evidence,
                "created_level": _as_int(
                    raw.get("created_level"),
                    0,
                    0,
                ),
                "support_count": _as_int(
                    raw.get("support_count"),
                    1,
                    1,
                ),
                "active": _as_bool(raw.get("active"), True),
            }
        )
        clean_facts.append(fact)
        seen_ids.add(fact_id)
        max_fact_number = max(max_fact_number, int(match.group(1)))
    sanitized["facts"] = clean_facts
    sanitized["next_id"] = max(
        max_fact_number + 1,
        _as_int(payload.get("next_id"), 1, 1),
    )
    if "plan" in sanitized:
        plan = " ".join(str(sanitized.get("plan") or "").split())[:600]
        if plan:
            sanitized["plan"] = plan
            sanitized["plan_level"] = _as_int(
                sanitized.get("plan_level"),
                0,
                0,
            )
        else:
            sanitized.pop("plan", None)
    metrics = {
        "dropped_facts": dropped_facts,
        "downgraded_facts": downgraded_facts,
    }
    if dropped_facts or downgraded_facts:
        sanitized["_load_sanitization"] = metrics
    return sanitized


def load_playbook(path: Path) -> dict[str, Any]:
    default = {
        "schema_version": SCHEMA_VERSION,
        "facts": [],
        "next_id": 1,
    }
    if not path.exists():
        return default
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        backup = _backup_playbook(path, "corrupt")
        default["_load_sanitization"] = {
            "status": "recovered_corrupt_json",
            "error": type(exc).__name__,
            "backup": backup,
        }
        return default
    if not isinstance(payload, dict):
        backup = _backup_playbook(path, "non_object")
        default["_load_sanitization"] = {
            "status": "recovered_non_object",
            "backup": backup,
        }
        return default
    sanitized = _sanitize_playbook(payload)
    if sanitized.get("_load_sanitization"):
        sanitized["_load_sanitization"]["status"] = "sanitized"
        sanitized["_load_sanitization"]["backup"] = _backup_playbook(
            path,
            "sanitized",
        )
    return sanitized


def save_playbook(path: Path, payload: dict[str, Any]) -> None:
    _atomic_write_text(
        path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )


def parse_playbook_updates(text: str) -> list[dict[str, Any]]:
    """Parse explicit, code-auditable playbook lines from assistant text."""

    updates: list[dict[str, Any]] = []
    pattern = re.compile(
        r"^\s*PLAYBOOK\s+"
        r"(?P<kind>VERIFIED|ASSUMED|RETRACT)\s*:\s*"
        r"(?P<body>.+?)\s*$",
        re.IGNORECASE,
    )
    for raw_line in str(text or "").splitlines():
        match = pattern.match(raw_line)
        if not match:
            continue
        kind = match.group("kind").upper()
        body = match.group("body").strip()
        if kind == "RETRACT":
            updates.append({"kind": kind, "fact_id": body.upper()})
            continue
        parts = [part.strip() for part in body.split("|")]
        claim = " ".join(parts[0].split()) if parts else ""
        if not claim:
            continue
        evidence: list[str] = []
        scope = "level"
        for part in parts[1:]:
            lowered = part.lower()
            if lowered.startswith("evidence="):
                evidence = [
                    item.upper()
                    for item in EVIDENCE_ID_RE.findall(part)
                ]
            elif lowered.startswith("scope="):
                scope = lowered.split("=", 1)[1].strip()
        updates.append(
            {
                "kind": kind,
                "claim": claim[:240],
                "evidence": evidence,
                "scope": scope if scope in {"level", "game"} else "level",
            }
        )
    return updates


class EvidencePlaybook:
    """Evidence-validated facts with level-scoped invalidation."""

    def __init__(self, store: EpisodicStore) -> None:
        self.store = store
        self.data = load_playbook(store.playbook_path)
        self.current_level = int(store.current_level)

    def note_level(self, level: int) -> None:
        level = max(1, int(level))
        if level == self.current_level:
            return
        self.current_level = level
        for fact in self.data.get("facts", []):
            if fact.get("scope") == "level":
                fact["active"] = False
                fact["inactive_reason"] = "level_changed"
        save_playbook(self.store.playbook_path, self.data)

    def note_reset(self, reset_evidence_id: str) -> int:
        """Invalidate level facts after a new observed RESET.

        The evidence itself stays queryable. Only promotion to active working
        memory is removed, so a failed attempt remains available as a
        counterexample without being treated as a fact about the fresh pass.
        """

        reset_evidence_id = str(reset_evidence_id or "").upper()
        if not reset_evidence_id:
            return 0
        if self.data.get("last_reset_evidence_id") == reset_evidence_id:
            return 0
        changed = 0
        for fact in self.data.get("facts", []):
            if bool(fact.get("active")) and fact.get("scope") == "level":
                fact["active"] = False
                fact["inactive_reason"] = "reset_experiment_boundary"
                changed += 1
        self.data["last_reset_evidence_id"] = reset_evidence_id
        save_playbook(self.store.playbook_path, self.data)
        return changed

    def apply_updates(self, text: str) -> dict[str, Any]:
        updates = parse_playbook_updates(text)
        valid_evidence = self.store.evidence_refs()
        accepted = 0
        rejected = 0
        for update in updates:
            kind = str(update.get("kind") or "").upper()
            if kind == "RETRACT":
                found = False
                for fact in self.data.get("facts", []):
                    if str(fact.get("fact_id")) == update["fact_id"]:
                        fact["active"] = False
                        fact["inactive_reason"] = "retracted"
                        found = True
                accepted += int(found)
                rejected += int(not found)
                continue
            evidence_list = list(update.get("evidence") or [])
            if kind == "VERIFIED" and (
                not evidence_list
                or any(item not in valid_evidence for item in evidence_list)
            ):
                rejected += 1
                continue
            claim = str(update.get("claim") or "").strip()
            duplicate = any(
                bool(item.get("active"))
                and item.get("claim") == claim
                and item.get("scope") == update.get("scope")
                for item in self.data.get("facts", [])
            )
            if duplicate:
                continue
            fact_id = f"PB{int(self.data.get('next_id', 1)):04d}"
            self.data["next_id"] = int(self.data.get("next_id", 1)) + 1
            self.data.setdefault("facts", []).append(
                {
                    "fact_id": fact_id,
                    "claim": claim,
                    "status": "verified" if kind == "VERIFIED" else "assumed",
                    "scope": update.get("scope", "level"),
                    "evidence": evidence_list,
                    "created_level": self.current_level,
                    "active": True,
                }
            )
            accepted += 1
        if updates:
            save_playbook(self.store.playbook_path, self.data)
        return {
            "updates": len(updates),
            "accepted": accepted,
            "rejected": rejected,
        }

    def active_facts(self) -> list[dict[str, Any]]:
        return [
            fact
            for fact in self.data.get("facts", [])
            if bool(fact.get("active"))
            and (
                fact.get("scope") == "game"
                or int(fact.get("created_level") or 0) == self.current_level
            )
        ]

    def render(self, config: EpisodicConfig) -> str:
        verified = [
            fact for fact in self.active_facts() if fact.get("status") == "verified"
        ][-config.max_verified_facts :]
        assumed = [
            fact for fact in self.active_facts() if fact.get("status") == "assumed"
        ][-config.max_assumed_facts :] if config.max_assumed_facts else []
        lines = [
            PROMPT_HEADER,
            "Call `scene_profile()`, `frontier_graph()`, and "
            "`history_search(...)` to recover evidence after context loss. "
            "Evidence IDs are real transition IDs.",
            "`state_action_lookup(..., phase_mod=8)` returns both broad and "
            "action-phase support; use it as confidence, never as a permanent "
            "blacklist.",
            "To persist a claim, write exactly one of:",
            "`PLAYBOOK VERIFIED: <claim> | evidence=T000001,T000002 | scope=level`",
            "`PLAYBOOK ASSUMED: <claim> | scope=level`",
            "`PLAYBOOK RETRACT: PB0001`",
            "Verified claims with missing or unknown evidence IDs are rejected.",
        ]
        if verified:
            lines.append("Verified:")
            for fact in verified:
                lines.append(
                    f"- {fact['fact_id']} [{fact.get('scope')}] "
                    f"{str(fact.get('claim'))[: config.fact_chars]} "
                    f"(evidence {','.join(fact.get('evidence') or [])})"
                )
        if assumed:
            lines.append("Assumed:")
            for fact in assumed:
                lines.append(
                    f"- {fact['fact_id']} [{fact.get('scope')}] "
                    f"{str(fact.get('claim'))[: config.fact_chars]}"
                )
        lines.append(PROMPT_FOOTER)
        block = "\n".join(lines)
        if len(block) <= config.max_prompt_chars:
            return block
        return (
            block[: config.max_prompt_chars - len(PROMPT_FOOTER) - 2]
            + "\n"
            + PROMPT_FOOTER
        )


def _sandbox_helper_source() -> str:
    return textwrap.indent(
        textwrap.dedent(
            r'''
        def _episodic_entries():
            return list(runtime_globals.get("history") or [])


        def _episodic_ref_index(ref=None):
            entries = _episodic_entries()
            if not entries:
                raise ValueError("no history is available")
            if ref is None:
                return len(entries)
            text = str(ref).strip().upper()
            if text.startswith("T"):
                text = text[1:]
            try:
                value = int(text)
            except (TypeError, ValueError):
                raise ValueError("evidence ref must look like T000001 or an index")
            if value <= 0 or value > len(entries):
                raise ValueError(f"evidence ref {ref!r} is not in history")
            return value


        def _episodic_grid_at(ref=None):
            entries = _episodic_entries()
            if not entries and ref is None:
                current = runtime_globals.get("current_frame")
                if current is None:
                    raise ValueError("current_frame is unavailable")
                return ([list(row) for row in current._grid], current)
            index = _episodic_ref_index(ref)
            if index == 0:
                current = runtime_globals.get("current_frame")
                return ([list(row) for row in current._grid], current)
            entry = entries[index - 1]
            return ([list(row) for row in entry.frame._grid], entry.frame)


        def _episodic_bbox(left, right):
            if not left or not right or len(left) != len(right):
                return None
            changed = [
                (row, col)
                for row, (a_row, b_row) in enumerate(zip(left, right))
                if len(a_row) == len(b_row)
                for col, (a, b) in enumerate(zip(a_row, b_row))
                if a != b
            ]
            if not changed:
                return None
            rows = [item[0] for item in changed]
            cols = [item[1] for item in changed]
            return [min(cols), max(cols) + 1, min(rows), max(rows) + 1]


        def _episodic_effect(index):
            entries = _episodic_entries()
            if index <= 0 or index > len(entries):
                raise ValueError("transition index outside history")
            entry = entries[index - 1]
            after = [list(row) for row in entry.frame._grid]
            if index > 1:
                before = [list(row) for row in entries[index - 2].frame._grid]
                before_level = int(entries[index - 2].frame.level)
            else:
                before = []
                before_level = int(entry.frame.level)
            after_level = int(entry.frame.level)
            result = dict(getattr(entry, "result", {}) or {})
            if after_level > before_level or result.get("level_completed"):
                effect = "level_completed"
            elif not before:
                effect = "unknown"
            elif len(before) != len(after):
                effect = "shape_change"
            else:
                bbox = _episodic_bbox(before, after)
                if bbox is None:
                    effect = "noop"
                else:
                    x0, x1, y0, y1 = bbox
                    border = 2
                    if (
                        x0 >= border
                        and y0 >= border
                        and x1 <= len(after[0]) - border
                        and y1 <= len(after) - border
                    ) or result.get("gameplay_changed") is not False:
                        effect = "gameplay_change"
                    else:
                        effect = "hud_only"
            return {
                "evidence_id": f"T{index:06d}",
                "index": index,
                "action": str(entry.action or ""),
                "level_before": before_level,
                "level_after": after_level,
                "step": int(entry.frame.step),
                "effect": effect,
                "bbox": _episodic_bbox(before, after),
                "board_changed": bool(
                    result.get("board_changed")
                    if result.get("board_changed") is not None
                    else before != after
                ),
                "gameplay_changed": bool(
                    result.get("gameplay_changed")
                    if result.get("gameplay_changed") is not None
                    else effect == "gameplay_change"
                ),
            }


        def history_search(
            action=None,
            level=None,
            effect=None,
            changed=None,
            start=1,
            limit=20,
        ):
            entries = _episodic_entries()
            cursor = max(1, int(start))
            limit = max(1, min(100, int(limit)))
            action_text = str(action or "").strip().upper()
            effect_text = str(effect or "").strip().lower()
            found = []
            for index in range(cursor, len(entries) + 1):
                item = _episodic_effect(index)
                if level is not None and item["level_after"] != int(level):
                    continue
                if action_text and action_text not in item["action"].upper():
                    continue
                if effect_text and item["effect"] != effect_text:
                    continue
                if changed is not None and item["gameplay_changed"] is not bool(changed):
                    continue
                found.append(item)
                if len(found) >= limit:
                    break
            return found


        def inspect_frame(ref=None, bbox=None):
            grid, frame = _episodic_grid_at(ref)
            if not grid:
                raise ValueError("frame has no visible grid")
            x0, y0, x1, y1 = 0, 0, len(grid[0]), len(grid)
            if bbox is not None:
                if len(bbox) != 4:
                    raise ValueError("bbox must be [x0, y0, x1, y1]")
                x0, y0, x1, y1 = [int(value) for value in bbox]
                if x0 < 0 or y0 < 0 or x1 <= x0 or y1 <= y0:
                    raise ValueError("invalid bbox")
                if x1 > len(grid[0]) or y1 > len(grid):
                    raise ValueError("bbox exceeds frame")
            crop = [row[x0:x1] for row in grid[y0:y1]]
            return {
                "evidence_id": (
                    f"T{_episodic_ref_index(ref):06d}" if _episodic_entries() else None
                ),
                "level": int(frame.level),
                "step": int(frame.step),
                "shape": [len(crop), len(crop[0]) if crop else 0],
                "bbox": [x0, y0, x1, y1],
                "ascii": "\n".join(
                    "".join(COLOR_CHARS[value] if 0 <= value < len(COLOR_CHARS) else "?" for value in row)
                    for row in crop
                ),
            }


        def read_pixels(ref=None, x0=0, y0=0, x1=None, y1=None):
            grid, _frame = _episodic_grid_at(ref)
            if not grid:
                raise ValueError("frame has no visible grid")
            x1 = len(grid[0]) if x1 is None else int(x1)
            y1 = len(grid) if y1 is None else int(y1)
            x0, y0 = int(x0), int(y0)
            if x0 < 0 or y0 < 0 or x1 <= x0 or y1 <= y0:
                raise ValueError("invalid pixel window")
            if x1 > len(grid[0]) or y1 > len(grid):
                raise ValueError("pixel window exceeds frame")
            return {
                "bbox": [x0, y0, x1, y1],
                "rows": [
                    "".join(
                        COLOR_CHARS[value] if 0 <= value < len(COLOR_CHARS) else "?"
                        for value in row[x0:x1]
                    )
                    for row in grid[y0:y1]
                ],
            }


        def state_action_lookup(action_name, ref=None, phase_mod=8):
            grid, _frame = _episodic_grid_at(ref)
            entries = _episodic_entries()
            cursor = _episodic_ref_index(ref)
            signature = str(action_name or "").strip().upper()
            phase_mod = int(phase_mod)
            if phase_mod < 0:
                phase_mod = 0
            outcomes = []
            phase_outcomes = []
            for index in range(1, cursor):
                before = [list(row) for row in entries[index - 1].frame._grid]
                if before != grid:
                    continue
                item = _episodic_effect(index)
                if signature and signature not in item["action"].upper():
                    continue
                outcomes.append(item)
                if (
                    phase_mod <= 1
                    or index % phase_mod == cursor % phase_mod
                ):
                    phase_outcomes.append(item)
            return {
                "observations": len(outcomes),
                "effects": [item["effect"] for item in outcomes],
                "effective": sum(
                    item["gameplay_changed"] for item in outcomes
                ),
                "noop_or_hud": sum(
                    item["effect"] in ("noop", "hud_only")
                    for item in outcomes
                ),
                "confidence": (
                    "none" if not outcomes else "conflicted" if len({item["effect"] for item in outcomes}) > 1 else "single_effect"
                ),
                "phase_mod": phase_mod,
                "phase_bucket": cursor % phase_mod if phase_mod > 1 else None,
                "phase_observations": len(phase_outcomes),
                "phase_effects": [item["effect"] for item in phase_outcomes],
                "phase_effective": sum(
                    item["gameplay_changed"] for item in phase_outcomes
                ),
                "phase_noop_or_hud": sum(
                    item["effect"] in ("noop", "hud_only")
                    for item in phase_outcomes
                ),
                "phase_confidence": (
                    "none"
                    if not phase_outcomes
                    else "conflicted"
                    if len({item["effect"] for item in phase_outcomes}) > 1
                    else "single_effect"
                ),
            }


        def scene_profile(window=32):
            entries = _episodic_entries()
            start = max(1, len(entries) - max(1, min(128, int(window))) + 1)
            recent = [_episodic_effect(index) for index in range(start, len(entries) + 1)]
            control = sum(
                item["action"].startswith(("UP", "DOWN", "LEFT", "RIGHT", "SPACE", "INTERACT"))
                for item in recent
            )
            click = sum(item["action"].startswith(("MOUSE", "CLICK")) for item in recent)
            effective = sum(item["gameplay_changed"] for item in recent)
            noop = sum(item["effect"] == "noop" for item in recent)
            hud = sum(item["effect"] == "hud_only" for item in recent)
            if effective and click > control:
                route = "click_component_then_prediction_queue"
            elif effective and control > click:
                route = "control_relative_then_stable_continuation"
            elif hud > noop:
                route = "hud_suppressed_recovery"
            elif noop:
                route = "exact_state_action_backoff"
            else:
                route = "uniform_explore_then_evidence"
            return {
                "window": len(recent),
                "control_actions": control,
                "click_actions": click,
                "effective_actions": effective,
                "noops": noop,
                "hud_only": hud,
                "recommended_route": route,
                "last_evidence_id": f"T{len(entries):06d}" if entries else None,
            }


        _ENGINE_TO_MODEL = {
            "ACTION1": "UP",
            "ACTION2": "DOWN",
            "ACTION3": "LEFT",
            "ACTION4": "RIGHT",
            "ACTION5": "INTERACT",
            "ACTION6": "MOUSE",
            "ACTION7": "UNDO",
        }
        _KNOWN_CONTROLS = ("UP", "DOWN", "LEFT", "RIGHT", "INTERACT")


        def _frontier_action_name(value):
            text = str(value or "").strip().upper()
            base = text.split("(", 1)[0].split()[0] if text else ""
            return _ENGINE_TO_MODEL.get(base, base)


        def _frontier_state_key(grid, border=2):
            if not grid:
                return ()
            rows = grid[border:-border] if len(grid) > border * 2 else grid
            return tuple(
                tuple(
                    row[border:-border]
                    if len(row) > border * 2
                    else row
                )
                for row in rows
            )


        def frontier_graph(max_depth=8):
            entries = _episodic_entries()
            nodes = {}
            edges = {}

            def note_node(grid):
                key = _frontier_state_key(grid)
                if key not in nodes:
                    nodes[key] = {
                        "id": f"S{len(nodes) + 1:04d}",
                        "tested_actions": set(),
                        "first_index": len(entries) + 1,
                        "last_index": 0,
                    }
                return key

            current = runtime_globals.get("current_frame")
            if current is not None:
                current_key = note_node([list(row) for row in current._grid])
            else:
                current_key = ()
            for index in range(1, len(entries) + 1):
                after = [list(row) for row in entries[index - 1].frame._grid]
                after_key = note_node(after)
                nodes[after_key]["first_index"] = min(
                    nodes[after_key]["first_index"],
                    index,
                )
                nodes[after_key]["last_index"] = max(
                    nodes[after_key]["last_index"],
                    index,
                )
                if index == 1:
                    continue
                before = [list(row) for row in entries[index - 2].frame._grid]
                before_key = note_node(before)
                action = _frontier_action_name(entries[index - 1].action)
                nodes[before_key]["tested_actions"].add(action)
                effect = _episodic_effect(index)
                edges.setdefault(before_key, []).append(
                    {
                        "action": action,
                        "to": after_key,
                        "effect": effect["effect"],
                        "evidence_id": effect["evidence_id"],
                    }
                )

            legal = [
                _frontier_action_name(value)
                for value in runtime_globals.get("valid_actions", [])
            ]
            legal = list(dict.fromkeys(action for action in legal if action))
            current_node = nodes.get(
                current_key,
                {"id": "S0001", "tested_actions": set()},
            )
            tested = sorted(current_node["tested_actions"])
            untested = [
                action
                for action in legal
                if action not in current_node["tested_actions"]
            ]

            depth_limit = max(1, min(64, int(max_depth)))
            queue = [(current_key, [])]
            visited = {current_key}
            nearest = None
            while queue:
                key, path = queue.pop(0)
                node = nodes.get(key)
                if node is not None and path:
                    open_controls = [
                        action
                        for action in _KNOWN_CONTROLS
                        if action not in node["tested_actions"]
                    ]
                    if open_controls:
                        nearest = {
                            "node": node["id"],
                            "path": path,
                            "untested_controls": open_controls,
                        }
                        break
                if len(path) >= depth_limit:
                    continue
                for edge in edges.get(key, []):
                    target = edge["to"]
                    if target in visited:
                        continue
                    visited.add(target)
                    queue.append(
                        (
                            target,
                            [
                                *path,
                                {
                                    "action": edge["action"],
                                    "effect": edge["effect"],
                                    "evidence_id": edge["evidence_id"],
                                },
                            ],
                        )
                    )
            return {
                "node_count": len(nodes),
                "edge_count": sum(len(items) for items in edges.values()),
                "current_node": current_node["id"],
                "legal_actions": legal,
                "tested_actions": tested,
                "untested_legal_actions": untested,
                "frontier_exhausted": bool(legal) and not untested,
                "nearest_historical_frontier": nearest,
                "masked_border": 2,
            }

        runtime_globals["history_search"] = history_search
        runtime_globals["inspect_frame"] = inspect_frame
        runtime_globals["read_pixels"] = read_pixels
        runtime_globals["state_action_lookup"] = state_action_lookup
        runtime_globals["scene_profile"] = scene_profile
        runtime_globals["frontier_graph"] = frontier_graph
'''
        ).strip("\n"),
        "    ",
    ) + "\n"


def patch_sandbox_source(source: str) -> str:
    marker = "    # Both refusals derive from BaseException"
    if source.count(marker) != 1:
        raise EpisodicMemoryError(
            "sandbox refusal marker must occur exactly once"
        )
    if 'runtime_globals["history_search"]' in source:
        return source
    return source.replace(
        marker,
        _sandbox_helper_source() + "\n\n" + marker,
        1,
    )


def _latest_new_assistant_text(
    messages: Iterable[dict[str, Any]],
    previous_ids: set[int],
) -> str:
    for message in reversed(list(messages or [])):
        if id(message) in previous_ids or message.get("role") != "assistant":
            continue
        parts = []
        for key in ("content", "reasoning", "reasoning_content"):
            value = message.get(key)
            if isinstance(value, str) and value.strip():
                parts.append(value)
        if parts:
            return "\n".join(parts)
    return ""


def _session_name(state_path: Path) -> str:
    """Derive a stable per-game name from the runtime state file."""

    path = Path(state_path)
    stem = path.stem
    runtime_suffix = "_tool_runtime_state"
    if stem.endswith(runtime_suffix):
        stem = stem[: -len(runtime_suffix)]
    return _safe_name(stem or path.parent.name or "session")


def install(
    tool_agent_cls: type,
    load_runtime_state: Any,
    *,
    config: EpisodicConfig | None = None,
    playbook_factory: Callable[[EpisodicStore], EvidencePlaybook] | None = None,
    strict: bool = False,
    status_path: Path | None = None,
) -> dict[str, Any]:
    """Install the evidence store and playbook around a frozen ToolAgent."""

    config = config or EpisodicConfig.from_env()
    make_playbook = playbook_factory or EvidencePlaybook
    if not config.enabled:
        return {
            "installed": False,
            "enabled": False,
            "reason": "disabled_by_config",
        }
    required = ("analyze", "_build_user_prompt", "_ensure_session")
    missing = [
        name
        for name in required
        if not callable(getattr(tool_agent_cls, name, None))
    ]
    if missing:
        result = {
            "installed": False,
            "enabled": True,
            "reason": "missing_hooks: " + ", ".join(missing),
        }
        if strict:
            raise RuntimeError(result["reason"])
        return result
    if getattr(tool_agent_cls, "_episodic_controller_installed", False):
        return {
            "installed": True,
            "enabled": True,
            "reason": "already_installed",
        }

    from inference.agent import python_tool_sandbox as sandbox

    sandbox._SANDBOX_BOOTSTRAP = patch_sandbox_source(
        sandbox._SANDBOX_BOOTSTRAP
    )
    original_analyze = tool_agent_cls.analyze
    original_prompt = tool_agent_cls._build_user_prompt

    @dataclass
    class Controller:
        store: EpisodicStore
        playbook: EvidencePlaybook
        config: EpisodicConfig
        metrics_path: Path | None = None
        sync_count: int = 0
        accepted_facts: int = 0
        rejected_updates: int = 0
        prompt_refreshes: int = 0
        prompt_fallbacks: int = 0

        def persist(self, sync_report: dict[str, Any] | None = None) -> None:
            if self.metrics_path is None:
                return
            self.metrics_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "installed": True,
                "config": asdict(config),
                "metrics": {
                    "sync_count": self.sync_count,
                    "accepted_facts": self.accepted_facts,
                    "rejected_updates": self.rejected_updates,
                    "prompt_refreshes": self.prompt_refreshes,
                    "prompt_fallbacks": self.prompt_fallbacks,
                },
                "store": sync_report
                or {
                    "session_name": self.store.session_name,
                    "transition_count": len(self.store.load_events()),
                    "current_level": self.store.current_level,
                },
                "active_facts": self.playbook.active_facts(),
            }
            _atomic_write_text(
                self.metrics_path,
                json.dumps(payload, indent=2, sort_keys=True) + "\n",
            )

        def sync(self, state_path: Path) -> dict[str, Any]:
            current, history = load_runtime_state(state_path)
            result = self.store.sync(current, history)
            self.playbook.note_level(self.store.current_level)
            resets = [
                event
                for event in self.store.load_events()
                if str(event.get("action") or "").upper().startswith("RESET")
            ]
            if resets:
                self.playbook.note_reset(
                    str(resets[-1].get("evidence_id") or "")
                )
            self.sync_count += 1
            self.persist(result)
            return result

        def refresh_system_prompt(self, agent: Any) -> str:
            block = self.playbook.render(config)
            current = getattr(agent, "_system_prompt", None)
            if not isinstance(current, str):
                return block
            previous = str(
                getattr(agent, "_episodic_prompt_block", "") or ""
            )
            if block == previous and block in current:
                return ""
            if previous and previous in current:
                updated = current.replace(previous, block)
            else:
                updated = current.rstrip("\n") + "\n\n" + block
            agent._system_prompt = updated
            agent._episodic_prompt_block = block
            self.prompt_refreshes += 1
            self.persist()
            return block

    def controller_for(
        agent: Any,
        state_path: Path,
        *,
        reset: bool = False,
    ) -> Controller:
        key = str(Path(state_path).resolve())
        controller = getattr(agent, "_episodic_controller", None)
        if reset or controller is None or getattr(
            agent, "_episodic_runtime_key", None
        ) != key:
            store = EpisodicStore(
                Path(config.store_root),
                _session_name(state_path),
                frame_dedup=config.frame_dedup,
            )
            metrics_path = (
                Path(config.metrics_root)
                / f"{_session_name(state_path)}.json"
            )
            controller = Controller(
                store,
                make_playbook(store),
                config=config,
                metrics_path=metrics_path,
            )
            controller.persist()
            agent._episodic_controller = controller
            agent._episodic_runtime_key = key
        return controller

    def analyze(self: Any, *args: Any, **kwargs: Any):
        state_path = kwargs.get("state_path")
        if state_path is None and args:
            state_path = args[0]
        controller: Controller | None = None
        if state_path is not None:
            try:
                ensure = getattr(self, "_ensure_session", None)
                if callable(ensure):
                    ensure(Path(state_path))
                controller = controller_for(self, Path(state_path))
                controller.sync(Path(state_path))
                controller.refresh_system_prompt(self)
                self._episodic_prompt_ready = True
            except Exception as exc:
                print(
                    f"EPISODIC_STORE pre-sync error ignored: {exc!r}",
                    flush=True,
                )
        previous_ids = {
            id(message)
            for message in getattr(self, "_history_messages", [])
            if isinstance(message, dict) and message.get("role") == "assistant"
        }
        result = original_analyze(self, *args, **kwargs)
        if controller is not None and state_path is not None:
            try:
                controller.sync(Path(state_path))
                text = _latest_new_assistant_text(
                    getattr(self, "_history_messages", []),
                    previous_ids,
                )
                report = controller.playbook.apply_updates(text)
                controller.accepted_facts += int(report["accepted"])
                controller.rejected_updates += int(report["rejected"])
                controller.refresh_system_prompt(self)
                controller.persist()
            except Exception as exc:
                print(
                    f"EPISODIC_PLAYBOOK update error ignored: {exc!r}",
                    flush=True,
                )
        return result

    def build_user_prompt(self: Any, *args: Any, **kwargs: Any) -> str:
        prompt = original_prompt(self, *args, **kwargs)
        try:
            controller = getattr(self, "_episodic_controller", None)
            if controller is None:
                return prompt
            block = controller.playbook.render(config)
            system_prompt = getattr(self, "_system_prompt", "")
            if block and (
                not isinstance(system_prompt, str)
                or block not in system_prompt
            ):
                controller.prompt_fallbacks += 1
                controller.persist()
                prompt += "\n\n" + block
        except Exception as exc:
            print(
                f"EPISODIC_PLAYBOOK prompt error ignored: {exc!r}",
                flush=True,
            )
        return prompt

    tool_agent_cls.analyze = analyze
    tool_agent_cls._build_user_prompt = build_user_prompt
    tool_agent_cls._episodic_controller_installed = True
    tool_agent_cls._episodic_config = config
    result = {
        "installed": True,
        "enabled": True,
        "reason": "patched",
        "config": asdict(config),
        "playbook_class": make_playbook.__name__,
        "status_path": str(status_path) if status_path is not None else None,
        "sandbox_readout": "inspect_frame/read_pixels",
        "sandbox_search": (
            "history_search/state_action_lookup/scene_profile/frontier_graph"
        ),
        "playbook_evidence_gate": True,
    }
    if status_path is not None:
        _atomic_write_text(
            Path(status_path),
            json.dumps(result, indent=2, sort_keys=True) + "\n",
        )
    return result
