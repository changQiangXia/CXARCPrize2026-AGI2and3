"""Cache-safe solved-level memory for the Duck ToolAgent.

The production notebook imports this module after applying the frozen harness
patch. The integration is intentionally fail-open: a memory error must leave
the stock agent turn unchanged rather than terminate a scored run.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable


HEADER = (
    "=== SOLVED LEVELS (facts from this game + your own conclusions; "
    "kept for the whole game) ==="
)
FOOTER = "=== END SOLVED LEVELS ==="


@dataclass(frozen=True)
class MemoryConfig:
    enabled: bool = True
    max_actions: int = 30
    reasoning_chars: int = 900
    rule_chars: int = 600
    full_levels: int = 3
    ask_turns: int = 2
    max_block_chars: int = 8_000

    @classmethod
    def from_env(
        cls,
        environ: dict[str, str] | None = None,
    ) -> "MemoryConfig":
        env = os.environ if environ is None else environ

        def read_int(name: str, default: str, minimum: int) -> int:
            try:
                return max(minimum, int(env.get(name, default)))
            except (TypeError, ValueError):
                return max(minimum, int(default))

        enabled = str(
            env.get("ARC3_SOLVED_LEVEL_MEMORY", "1")
        ).strip().lower() not in {"0", "false", "off", "no"}
        return cls(
            enabled=enabled,
            max_actions=read_int("ARC3_SLM_MAX_ACTIONS", "30", 0),
            reasoning_chars=read_int(
                "ARC3_SLM_REASONING_CHARS",
                "900",
                0,
            ),
            rule_chars=read_int("ARC3_SLM_RULE_CHARS", "600", 0),
            full_levels=read_int("ARC3_SLM_FULL_LEVELS", "3", 0),
            ask_turns=read_int("ARC3_SLM_ASK_TURNS", "2", 0),
            max_block_chars=read_int(
                "ARC3_SLM_MAX_BLOCK_CHARS",
                "8000",
                1_000,
            ),
        )


def message_text(message: Any) -> str:
    if not isinstance(message, dict):
        return ""
    parts = []
    for key in ("content", "reasoning_content", "reasoning"):
        value = message.get(key)
        if isinstance(value, str):
            parts.append(value)
        elif isinstance(value, list):
            parts.extend(
                item["text"]
                for item in value
                if isinstance(item, dict)
                and isinstance(item.get("text"), str)
            )
    return "\n".join(part for part in parts if part)


def level_actions(entries: Iterable[Any], level: int) -> list[str]:
    """Return the successful attempt's actions for one completed level."""

    actions: list[str] = []
    previous_level: int | None = None
    for entry in entries or ():
        action = str(getattr(entry, "action", "") or "").strip()
        if action and previous_level == level:
            if action.upper().startswith("RESET"):
                actions = []
            else:
                actions.append(action)
        entry_level = getattr(
            getattr(entry, "frame", None),
            "level",
            None,
        )
        if isinstance(entry_level, int):
            previous_level = entry_level
    return actions


def extract_rule(text: str, level: int, max_chars: int = 600) -> str | None:
    match = re.search(
        r"Rule for level\s*%d\s*:[ \t]*" % int(level),
        text or "",
        re.IGNORECASE,
    )
    if not match:
        return None
    lines = text[match.end():].splitlines()
    first = lines[0].strip()
    if len(first) >= 40:
        rule = first
    else:
        out = [first] if first else []
        for line in lines[1:6]:
            if not line.strip():
                if out:
                    break
                continue
            out.append(line.strip())
        rule = " ".join(out)
    rule = " ".join(rule.split())[:max_chars]
    return rule if len(rule) >= 20 else None


def render_memory(
    levels: list[dict[str, Any]],
    config: MemoryConfig,
) -> str:
    if not levels:
        return ""
    lines = [HEADER]
    full_from = max(0, len(levels) - config.full_levels)
    for index, record in enumerate(levels):
        lines.append(
            f"Level {record['level']} - cleared after "
            f"{record['n_actions']} actions."
        )
        lines.append(
            "  Your rule: "
            + (record.get("rule") or "not stated")
        )
        if index >= full_from:
            stored = list(record.get("actions") or [])
            actions = (
                stored[-config.max_actions:]
                if config.max_actions
                else []
            )
            skipped = int(record["n_actions"]) - len(actions)
            omitted = (
                f" ({skipped} earlier omitted)"
                if skipped > 0
                else ""
            )
            lines.append(
                "  Last actions before it cleared"
                + omitted
                + ": "
                + (", ".join(actions) if actions else "none recorded")
            )
            reasoning = str(record.get("reasoning") or "")
            if reasoning:
                lines.append(
                    "  Your reasoning in the turn that cleared it: "
                    + reasoning
                )
    lines.extend(
        [
            "Reuse these where the new level has the same controls; "
            "verify with one probe before relying on them.",
            FOOTER,
        ]
    )
    block = "\n".join(lines)
    if len(block) <= config.max_block_chars:
        return block
    return block[: config.max_block_chars - len(FOOTER) - 2] + "\n" + FOOTER


def _trim_record(record: dict[str, Any], config: MemoryConfig) -> None:
    stored = list(record.get("actions") or [])
    record["actions"] = (
        stored[-config.max_actions:]
        if config.max_actions
        else []
    )
    record["reasoning"] = str(record.get("reasoning") or "")[
        -config.reasoning_chars:
    ] if config.reasoning_chars else ""
    if record.get("rule"):
        record["rule"] = str(record["rule"])[: config.rule_chars]


def install_solved_level_memory(
    tool_agent_cls: type,
    load_runtime_state: Callable[[Path], tuple[Any, list[Any]]],
    *,
    config: MemoryConfig | None = None,
    strict: bool = False,
) -> dict[str, Any]:
    """Patch a frozen Duck ToolAgent class.

    ``strict`` is intended only for local tests. Production uses fail-open
    semantics so a missing internal hook cannot turn a scored run into zero.
    """

    config = config or MemoryConfig.from_env()
    if not config.enabled:
        return {
            "installed": False,
            "enabled": False,
            "reason": "disabled_by_config",
        }
    required = (
        "analyze",
        "_build_user_prompt",
        "_note_history_evicted",
        "_trim_messages_for_context",
    )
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
    if getattr(tool_agent_cls, "_solved_level_memory_installed", False):
        return {
            "installed": True,
            "enabled": True,
            "reason": "already_installed",
        }

    original_analyze = tool_agent_cls.analyze
    original_user_prompt = tool_agent_cls._build_user_prompt
    original_evicted = tool_agent_cls._note_history_evicted
    original_trim = tool_agent_cls._trim_messages_for_context

    def refresh_system_prompt(self: Any) -> bool:
        levels = getattr(self, "_slm_levels", [])
        block = render_memory(levels, config)
        if block == getattr(self, "_slm_block_text", ""):
            return False
        prompt = str(self._system_prompt)
        old = str(getattr(self, "_slm_block_text", ""))
        if old and old in prompt:
            prompt = prompt.replace(old, block)
        elif block:
            prompt = prompt.rstrip("\n") + "\n\n" + block
        self._system_prompt = prompt
        self._slm_block_text = block
        print(
            "SOLVED_LEVEL_MEMORY pinned: "
            f"{len(levels)} level(s), {len(block)} chars",
            flush=True,
        )
        return True

    def before_turn(self: Any, state_path: Path) -> None:
        levels = self.__dict__.setdefault("_slm_levels", [])
        for record in levels:
            if record.get("rule") or not record.get("asked"):
                continue
            for message in reversed(self._history_messages[-8:]):
                if not isinstance(message, dict):
                    continue
                if message.get("role") != "assistant":
                    continue
                rule = extract_rule(
                    message_text(message),
                    record["level"],
                    config.rule_chars,
                )
                if rule:
                    record["rule"] = rule
                    print(
                        "SOLVED_LEVEL_MEMORY rule captured "
                        f"level={record['level']}",
                        flush=True,
                    )
                    break
        current = int(
            (self._last_step_summary or {}).get("level") or 1
        )
        recorded = {int(record["level"]) for record in levels}
        missing = [
            level
            for level in range(1, current)
            if level not in recorded
        ]
        if not missing:
            return
        _frame, entries = load_runtime_state(state_path)
        reasoning = ""
        for message in reversed(self._history_messages):
            if not isinstance(message, dict):
                continue
            if message.get("role") != "assistant":
                continue
            reasoning = " ".join(message_text(message).split())
            if reasoning:
                break
        for level in missing:
            actions = level_actions(entries, level)
            record = {
                "level": level,
                "n_actions": len(actions),
                "actions": (
                    actions[-config.max_actions:]
                    if config.max_actions
                    else []
                ),
                "reasoning": reasoning if level == missing[-1] else "",
                "rule": None,
                "asked": False,
                "asks_left": config.ask_turns,
            }
            _trim_record(record, config)
            levels.append(record)
            print(
                "SOLVED_LEVEL_MEMORY recorded "
                f"level={level} actions={len(actions)}",
                flush=True,
            )
        levels.sort(key=lambda item: int(item["level"]))

    def analyze(self: Any, state_path: Path, *args: Any, **kwargs: Any):
        try:
            before_turn(self, state_path)
        except Exception as exc:
            print(
                f"SOLVED_LEVEL_MEMORY error (turn unchanged): {exc!r}",
                flush=True,
            )
        return original_analyze(self, state_path, *args, **kwargs)

    def build_user_prompt(self: Any, *args: Any, **kwargs: Any) -> str:
        prompt = original_user_prompt(self, *args, **kwargs)
        try:
            for record in getattr(self, "_slm_levels", []):
                if record.get("rule") or record.get("asks_left", 0) <= 0:
                    continue
                record["asks_left"] -= 1
                record["asked"] = True
                prompt += (
                    "\n\nBefore your tool call, write a line starting "
                    f"`Rule for level {record['level']}:` that states "
                    "the goal, what each control did and the plan that "
                    "won (at most 5 lines). It is kept for the rest of "
                    "the game."
                )
                print(
                    "SOLVED_LEVEL_MEMORY asked "
                    f"level={record['level']}",
                    flush=True,
                )
                break
        except Exception as exc:
            print(
                f"SOLVED_LEVEL_MEMORY prompt error ignored: {exc!r}",
                flush=True,
            )
        return prompt

    def note_history_evicted(self: Any) -> None:
        original_evicted(self)
        try:
            refresh_system_prompt(self)
        except Exception as exc:
            print(
                f"SOLVED_LEVEL_MEMORY error (prompt unchanged): {exc!r}",
                flush=True,
            )

    def trim_messages(self: Any, messages: list[dict[str, Any]], *args: Any, **kwargs: Any):
        result = original_trim(self, messages, *args, **kwargs)
        try:
            if (
                len(result) < len(messages)
                and result
                and isinstance(result[0], dict)
                and result[0].get("role") == "system"
                and result[0].get("content") != self._system_prompt
            ):
                result = [
                    {**result[0], "content": self._system_prompt},
                    *result[1:],
                ]
        except Exception as exc:
            print(
                f"SOLVED_LEVEL_MEMORY trim error ignored: {exc!r}",
                flush=True,
            )
        return result

    tool_agent_cls.analyze = analyze
    tool_agent_cls._build_user_prompt = build_user_prompt
    tool_agent_cls._note_history_evicted = note_history_evicted
    tool_agent_cls._trim_messages_for_context = trim_messages
    tool_agent_cls._solved_level_memory_installed = True
    tool_agent_cls._slm_config = config
    return {
        "installed": True,
        "enabled": True,
        "reason": "patched",
        "config": config.__dict__,
    }
