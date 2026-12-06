"""CPU-only counterfactual direction advisor for ARC-AGI-3 ToolAgent.

The advisor ranks legal primitive actions with a fixed LoRA-adapted Qwen
checkpoint. It injects a short top-two prior only on evidence-backed stalls and
never executes an action itself.
"""

from __future__ import annotations

import collections
import functools
import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any


PRIMITIVE_ORDER = ("UP", "DOWN", "LEFT", "RIGHT", "SPACE")
ENGINE_TO_MODEL_ACTION = {
    "ACTION1": "UP",
    "ACTION2": "DOWN",
    "ACTION3": "LEFT",
    "ACTION4": "RIGHT",
    "ACTION5": "SPACE",
}
_ADVICE_RE = re.compile(
    r"Local counterfactual direction prior[^\n]*",
    re.IGNORECASE,
)


def _normalize_action(value: Any) -> str:
    if isinstance(value, dict):
        name = str(value.get("action") or value.get("name") or "").strip().upper()
        return ENGINE_TO_MODEL_ACTION.get(name, name)
    text = " ".join(str(value or "").split()).upper()
    return ENGINE_TO_MODEL_ACTION.get(text, text)


def _value(item: Any, name: str, default: Any = None) -> Any:
    if isinstance(item, dict):
        return item.get(name, default)
    return getattr(item, name, default)


def _board(text: Any) -> tuple[str, ...]:
    if not isinstance(text, str) or not text:
        return ()
    return tuple(text.splitlines())


def _result_flag(result: Any, name: str) -> bool:
    return bool(_value(result, name, False))


def _effect(before: Any, after: Any, result: Any, action: str) -> str:
    for flag in ("run_complete", "done", "level_completed", "game_over"):
        if _result_flag(result, flag):
            return flag
    if action == "RESET":
        return "reset"
    if _value(result, "board_changed", None) is False:
        return "noop"
    before_board, after_board = _board(_value(before, "ascii", "")), _board(
        _value(after, "ascii", "")
    )
    if before_board and before_board == after_board:
        return "noop"
    if _value(result, "gameplay_changed", None) is False:
        return "noop"
    return "gameplay_change"


def _recent_effects(entries: list[Any], window: int = 9) -> tuple[list[str], str]:
    entries = list(entries or [])[-max(2, int(window)) :]
    evidence: list[str] = []
    last_effect = ""
    for index in range(1, len(entries)):
        action = _normalize_action(_value(entries[index], "action", ""))
        if not action:
            continue
        before = _value(entries[index - 1], "frame", None)
        after = _value(entries[index], "frame", None)
        result = _value(entries[index], "result", None)
        last_effect = _effect(before, after, result, action)
        evidence.append(f"{action}={last_effect}")
    return evidence, last_effect


def _recent_actions(entries: list[Any], window: int = 12) -> list[str]:
    actions = [
        _normalize_action(_value(entry, "action", ""))
        for entry in list(entries or [])[-max(1, int(window)) :]
    ]
    return [action for action in actions if action]


def _visual_repeat(entries: list[Any], current_frame: Any) -> bool:
    current = _board(_value(current_frame, "ascii", ""))
    if not current:
        return False
    prior = [
        _board(_value(entry, "frame", None))
        for entry in list(entries or [])[:-1][-16:]
    ]
    return sum(board == current for board in prior if board) >= 1


def _board_rle(text: str) -> str:
    output = []
    for row_index, row in enumerate(text.splitlines()):
        groups = []
        start = 0
        while start < len(row):
            end = start + 1
            while end < len(row) and row[end] == row[start]:
                end += 1
            groups.append(f"{row[start]}x{end - start}")
            start = end
        output.append(f"{row_index}:{','.join(groups)}")
    return "\n".join(output)


def _render_prompt(
    current_frame: Any,
    entries: list[Any],
    valid_actions: list[str],
) -> str:
    recent = _recent_actions(entries)
    last_action = recent[-1] if recent else "NONE"
    return (
        "You are the strategic action advisor for an ARC-AGI-3 game. "
        "Choose the one legal action most likely to cause an immediate board "
        "or level change. Do not explain and do not choose a known no-op.\n\n"
        f"Level: {int(_value(current_frame, 'level', 1) or 1)}\n"
        f"Last action: {last_action}\n"
        f"Recent actions: {', '.join(recent) or 'none'}\n"
        f"Allowed actions: {', '.join(valid_actions)}\n\n"
        "Current 64x64 color grid as run-length rows "
        "(row:colorxcount,...):\n"
        f"{_board_rle(str(_value(current_frame, 'ascii', '') or ''))}\n\n"
        'Return only JSON: {"action":"'
        + "|".join(valid_actions)
        + '"}'
    )


class CounterfactualDirectionAdvisor:
    """Lazy, bounded, fail-open top-two action ranker."""

    def __init__(
        self,
        model_dir: str,
        *,
        device: str = "cpu",
        cpu_threads: int = 4,
        max_calls_per_game: int = 6,
        max_calls_per_level: int = 2,
        min_interval_seconds: float = 12.0,
        min_margin: float = 0.01,
        cache_size: int = 128,
    ) -> None:
        self.model_dir = Path(model_dir)
        self.device = str(device).strip().lower()
        if self.device not in {"cpu", "cuda"}:
            raise ValueError(f"unsupported advisor device: {device!r}")
        self.cpu_threads = max(1, min(16, int(cpu_threads)))
        self.max_calls_per_game = max(1, int(max_calls_per_game))
        self.max_calls_per_level = max(1, int(max_calls_per_level))
        self.min_interval_seconds = max(0.0, float(min_interval_seconds))
        self.min_margin = max(0.0, min(1.0, float(min_margin)))
        self.cache_size = max(1, int(cache_size))
        self._cache: collections.OrderedDict[str, tuple[str, ...]] = (
            collections.OrderedDict()
        )
        self._lock = threading.RLock()
        self._load_lock = threading.Lock()
        self._inference_lock = threading.Lock()
        self._tokenizer = None
        self._model = None
        self._torch = None
        self._load_error: str | None = None
        self._last_call: dict[str, float] = {}
        self._calls: dict[str, int] = {}
        self._level_calls: dict[tuple[str, int], int] = {}
        self._metrics_root = Path(
            os.environ.get(
                "ARC3_COUNTERFACTUAL_ADVISOR_METRICS_ROOT",
                "/kaggle/working/counterfactual_direction_advisor",
            )
        )
        self._status_path = Path(
            os.environ.get(
                "ARC3_COUNTERFACTUAL_ADVISOR_STATUS_PATH",
                "/kaggle/working/counterfactual_direction_advisor_status.json",
            )
        )
        self._status = {
            "enabled": True,
            "model_dir": str(self.model_dir),
            "device": self.device,
            "cpu_threads": self.cpu_threads,
            "min_margin": self.min_margin,
            "loaded": False,
            "load_error": None,
            "advise_calls": 0,
            "triggers": 0,
            "history_noop_seen": 0,
            "summary_board_changed_false": 0,
            "summary_gameplay_changed_false": 0,
            "visual_repeat_seen": 0,
            "cache_hits": 0,
            "confidence_rejected": 0,
            "evidence_rejected": 0,
            "inferences": 0,
            "injected": 0,
            "refused": 0,
            "errors": 0,
        }
        self._write_status()

    def _write_status(self) -> None:
        try:
            self._status_path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self._status_path.with_suffix(".tmp")
            temporary.write_text(
                json.dumps(self._status, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            temporary.replace(self._status_path)
        except OSError:
            pass

    def _log(self, game: str, payload: dict[str, Any]) -> None:
        try:
            safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", game or "unknown")[:96]
            path = self._metrics_root / f"{safe}.jsonl"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.open("a", encoding="utf-8").write(
                json.dumps(payload, sort_keys=True) + "\n"
            )
        except OSError:
            pass

    def _load(self) -> bool:
        if self._model is not None:
            return True
        if self._load_error is not None:
            return False
        with self._load_lock:
            if self._model is not None:
                return True
            try:
                import numbers

                if not hasattr(numbers, "_IntegralLike"):
                    numbers._IntegralLike = numbers.Integral  # type: ignore[attr-defined]
                try:
                    import PIL._typing as pil_typing

                    if not hasattr(pil_typing, "_Ink"):
                        pil_typing._Ink = Any  # type: ignore[attr-defined]
                except Exception:
                    pass
                import torch
                from transformers import AutoModelForCausalLM, AutoTokenizer

                if self.device == "cpu":
                    torch.set_num_threads(self.cpu_threads)
                tokenizer = AutoTokenizer.from_pretrained(
                    self.model_dir,
                    local_files_only=True,
                )
                if tokenizer.pad_token_id is None:
                    tokenizer.pad_token = tokenizer.eos_token
                model = AutoModelForCausalLM.from_pretrained(
                    self.model_dir,
                    local_files_only=True,
                    torch_dtype=torch.bfloat16,
                    device_map={"": self.device},
                    low_cpu_mem_usage=True,
                )
                model.eval()
                self._torch = torch
                self._tokenizer = tokenizer
                self._model = model
                self._status["loaded"] = True
                self._write_status()
                return True
            except Exception as exc:
                self._load_error = f"{type(exc).__name__}: {exc}"[:500]
                self._status["load_error"] = self._load_error
                self._write_status()
                return False

    def _rank(
        self,
        prompt: str,
        valid_actions: list[str],
    ) -> tuple[list[str], dict[str, float], float]:
        assert self._model is not None
        assert self._tokenizer is not None
        assert self._torch is not None
        tokenizer = self._tokenizer
        rendered = tokenizer.apply_chat_template(
            [
                {
                    "role": "system",
                    "content": (
                        "You are a concise ARC-AGI-3 action planner. "
                        "Return only the requested JSON object."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=False,
        )
        inputs = tokenizer(
            rendered + '{"action":"',
            return_tensors="pt",
            truncation=True,
            max_length=6144,
        ).to(self.device)
        action_ids = []
        for action in valid_actions:
            encoded = tokenizer.encode(action, add_special_tokens=False)
            if len(encoded) != 1:
                raise RuntimeError(f"action is not one token: {action!r}")
            action_ids.append(int(encoded[0]))
        with self._inference_lock, self._torch.inference_mode():
            logits = self._model(**inputs).logits[0, -1].float()
        probabilities = self._torch.softmax(logits[action_ids], dim=-1)
        order = probabilities.argsort(descending=True).tolist()
        actions = [valid_actions[index] for index in order]
        values = [float(probabilities[index]) for index in order]
        margin = values[0] - values[1] if len(values) > 1 else 1.0
        return actions, dict(zip(actions, values)), margin

    def advise(
        self,
        *,
        game: str,
        current_frame: Any,
        entries: list[Any],
        valid_actions: list[Any],
        previous_step_summary: Any = None,
    ) -> dict[str, Any]:
        started = time.monotonic()
        normalized_valid = sorted(
            {
                _normalize_action(item)
                for item in (valid_actions or [])
                if _normalize_action(item) in PRIMITIVE_ORDER
            },
            key=PRIMITIVE_ORDER.index,
        )
        evidence, last_effect = _recent_effects(entries)
        evidence_effects: dict[str, set[str]] = {}
        for item in evidence:
            action_name, separator, effect_name = item.partition("=")
            if separator:
                evidence_effects.setdefault(action_name, set()).add(effect_name)
        summary_board_false = (
            _value(previous_step_summary, "board_changed", None) is False
        )
        summary_gameplay_false = (
            _value(previous_step_summary, "gameplay_changed", None) is False
        )
        with self._lock:
            self._status["advise_calls"] += 1
            if summary_board_false:
                self._status["summary_board_changed_false"] += 1
            if summary_gameplay_false:
                self._status["summary_gameplay_changed_false"] += 1
            if last_effect == "noop":
                self._status["history_noop_seen"] += 1
            if self._status["advise_calls"] == 1 or summary_board_false or summary_gameplay_false:
                self._write_status()
        if summary_board_false or summary_gameplay_false:
            last_effect = "noop"
        repeated = _visual_repeat(entries, current_frame)
        if repeated:
            with self._lock:
                self._status["visual_repeat_seen"] += 1
        if (last_effect != "noop" and not repeated) or len(normalized_valid) < 2:
            return {"status": "not_triggered"}
        level = int(_value(current_frame, "level", 1) or 1)
        with self._lock:
            self._status["triggers"] += 1
            if self._calls.get(game, 0) >= self.max_calls_per_game:
                self._status["refused"] += 1
                return {"status": "game_budget"}
            if self._level_calls.get((game, level), 0) >= self.max_calls_per_level:
                self._status["refused"] += 1
                return {"status": "level_budget"}
            if started - self._last_call.get(game, 0.0) < self.min_interval_seconds:
                self._status["refused"] += 1
                return {"status": "cooldown"}
            history = _recent_actions(entries)
            last_action = history[-1] if history else ""
            key = json.dumps(
                [
                    level,
                    _board(_value(current_frame, "ascii", "")),
                    last_action,
                    evidence,
                ],
                separators=(",", ":"),
            )
            if key in self._cache:
                candidates = self._cache.pop(key)
                self._cache[key] = candidates
                self._status["cache_hits"] += 1
                self._status["injected"] += 1
                return {
                    "status": "cached",
                    "actions": list(candidates),
                }
            if not self._load():
                return {"status": "load_error", "error": self._load_error}
            prompt = _render_prompt(current_frame, entries, normalized_valid)
            self._last_call[game] = started
            self._calls[game] = self._calls.get(game, 0) + 1
            self._level_calls[(game, level)] = (
                self._level_calls.get((game, level), 0) + 1
            )
            self._status["inferences"] += 1
            try:
                ranked, probabilities, margin = self._rank(
                    prompt,
                    normalized_valid,
                )
            except Exception as exc:
                self._status["errors"] += 1
                self._status["load_error"] = f"{type(exc).__name__}: {exc}"[:500]
                self._write_status()
                return {"status": "error"}
            safe = [
                action
                for action in ranked
                if action != last_action
                and not (
                    evidence_effects.get(action, set())
                    & {"noop", "game_over"}
                )
            ][:2]
            confidence_blocked = margin < self.min_margin
            accepted = bool(safe) and not confidence_blocked
            if accepted:
                candidates = tuple(safe)
                self._cache[key] = candidates
                while len(self._cache) > self.cache_size:
                    self._cache.popitem(last=False)
                self._status["injected"] += 1
            else:
                candidates = ()
                self._status["refused"] += 1
                if confidence_blocked:
                    self._status["confidence_rejected"] += 1
                if not safe:
                    self._status["evidence_rejected"] += 1
            self._write_status()
            self._log(
                game,
                {
                    "timestamp": time.time(),
                    "status": "accepted" if accepted else "refused",
                    "level": level,
                    "last_action": last_action,
                    "last_effect": last_effect,
                    "visual_repeat": repeated,
                    "evidence": evidence,
                    "ranked": ranked[:3],
                    "probabilities": probabilities,
                    "candidates": list(candidates),
                    "margin": margin,
                    "confidence_blocked": confidence_blocked,
                    "latency_seconds": time.monotonic() - started,
                },
            )
            return {
                "status": "accepted" if accepted else "refused",
                "actions": list(candidates),
                "margin": margin,
            }


def _game_key(agent: Any, state_path: Any = None) -> str:
    game = getattr(agent, "game_id", None)
    if game:
        return str(game)
    if state_path is not None:
        return Path(state_path).parent.name
    return "unknown"


def install(model_dir: str, **options: Any) -> dict[str, Any]:
    """Install one lazy ranker wrapper on the current ToolAgent class."""
    import inference.agent.tool_agent as agent

    if getattr(agent, "_arc3_counterfactual_advisor_installed", False):
        return {"installed": True, "already_installed": True}
    advisor = CounterfactualDirectionAdvisor(model_dir, **options)
    original_prompt = agent.ToolAgent._build_user_prompt
    original_session = agent.ToolAgent._ensure_session

    @functools.wraps(original_session)
    def ensure_session(self, state_path):
        result = original_session(self, state_path)
        self._arc3_counterfactual_game = _game_key(self, state_path)
        return result

    @functools.wraps(original_prompt)
    def prompt_with_advisor(
        self,
        action_num,
        *,
        valid_actions=None,
        current_frame=None,
        history_entries=None,
        previous_step_summary=None,
    ):
        prompt = original_prompt(
            self,
            action_num,
            valid_actions=valid_actions,
            current_frame=current_frame,
            history_entries=history_entries,
            previous_step_summary=previous_step_summary,
        )
        game = getattr(self, "_arc3_counterfactual_game", _game_key(self))
        advice = advisor.advise(
            game=game,
            current_frame=current_frame,
            entries=list(history_entries or []),
            valid_actions=list(valid_actions or []),
            previous_step_summary=previous_step_summary,
        )
        if advice.get("status") not in {"accepted", "cached"}:
            return prompt
        actions = tuple(
            action
            for action in advice.get("actions", [])
            if action in PRIMITIVE_ORDER
        )
        if not actions:
            return prompt
        ordered = ", then ".join(actions)
        line = (
            "Local counterfactual direction prior (low-frequency private prior; "
            f"may be wrong): prefer {ordered}. Ignore it if stronger observed "
            "evidence points elsewhere."
        )
        prompt = _ADVICE_RE.sub("", prompt).rstrip()
        marker = "\nOnly tool: `python`."
        if marker in prompt:
            return prompt.replace(marker, "\n" + line + marker, 1)
        return prompt + "\n" + line

    agent.ToolAgent._ensure_session = ensure_session
    agent.ToolAgent._build_user_prompt = prompt_with_advisor
    original_init = agent.ToolAgent.__init__

    @functools.wraps(original_init)
    def init_with_advisor(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        self._arc3_counterfactual_game = _game_key(self)
        self._build_user_prompt = prompt_with_advisor.__get__(self, type(self))

    agent.ToolAgent.__init__ = init_with_advisor
    agent._arc3_counterfactual_advisor_installed = True
    agent._arc3_counterfactual_advisor = advisor
    return {
        "installed": True,
        "model_dir": str(model_dir),
        "device": advisor.device,
        "trigger": "observed_noop_or_visible_state_repeat",
        "read_only": True,
        "max_calls_per_game": advisor.max_calls_per_game,
        "max_calls_per_level": advisor.max_calls_per_level,
        "min_interval_seconds": advisor.min_interval_seconds,
        "min_margin": advisor.min_margin,
    }
