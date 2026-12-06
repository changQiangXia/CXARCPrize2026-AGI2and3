"""Low-frequency local Qwen action critic for ARC-AGI-3 ToolAgent.

The advisor is deliberately narrow: it runs only after an observed no-op or a
repeated visible state, returns one legal primitive action, and injects that
action as advisory user context. It never executes an action itself.
"""

from __future__ import annotations

import collections
import functools
import json
import os
import re
import sys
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
MOUSE_RE = re.compile(
    r"^MOUSE\\s*\\(\\s*(?:ROW\\s*=\\s*)?(-?\\d+)\\s*,\\s*"
    r"(?:COL\\s*=\\s*)?(-?\\d+)\\s*\\)$",
    re.IGNORECASE,
)
GAME_ID_RE = re.compile(r"([a-z0-9]{4}-[0-9a-f]{8})", re.IGNORECASE)
_ADVICE_RE = re.compile(r"Local ARC action critic[^\\n]*", re.IGNORECASE)


def _normalize_action(value: Any) -> str:
    if isinstance(value, dict):
        name = str(value.get("action") or value.get("name") or "").strip().upper()
        row = value.get("row", value.get("y"))
        col = value.get("col", value.get("x"))
        if name == "MOUSE" and row is not None and col is not None:
            return f"MOUSE({int(row)},{int(col)})"
        return ENGINE_TO_MODEL_ACTION.get(name, name)
    text = " ".join(str(value or "").split()).upper()
    match = MOUSE_RE.match(text)
    if match:
        return f"MOUSE({int(match.group(1))},{int(match.group(2))})"
    return ENGINE_TO_MODEL_ACTION.get(text, text)


def _value(item: Any, name: str, default: Any = None) -> Any:
    if isinstance(item, dict):
        return item.get(name, default)
    return getattr(item, name, default)


def _board(frame: Any) -> tuple[str, ...]:
    text = _value(frame, "ascii", "")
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
    before_board, after_board = _board(before), _board(after)
    if before_board and before_board == after_board:
        return "noop"
    gameplay_changed = _value(result, "gameplay_changed", None)
    if gameplay_changed is False:
        return "noop"
    return "gameplay_change"


def _recent_evidence(entries: list[Any], window: int = 9) -> tuple[list[str], str]:
    entries = list(entries or [])[-max(2, int(window)) :]
    evidence: list[str] = []
    last_effect = ""
    for index in range(1, len(entries)):
        before = _value(entries[index - 1], "frame", None)
        after = _value(entries[index], "frame", None)
        action = _normalize_action(_value(entries[index], "action", ""))
        if not action:
            continue
        last_effect = _effect(
            before,
            after,
            _value(entries[index], "result", None),
            action,
        )
        evidence.append(f"{action}={last_effect}")
    return evidence, last_effect


def _visual_repeat(entries: list[Any], current_frame: Any) -> bool:
    current = _board(current_frame)
    if not current:
        return False
    prior = [
        _board(_value(entry, "frame", None))
        for entry in list(entries or [])[:-1][-16:]
    ]
    return sum(board == current for board in prior if board) >= 1


def _render_prompt(
    current_frame: Any,
    entries: list[Any],
    valid_actions: list[str],
) -> str:
    board_text = _value(current_frame, "ascii", "")
    evidence, _ = _recent_evidence(entries)
    level = int(_value(current_frame, "level", 1) or 1)
    last_action = (
        _normalize_action(_value(entries[-1], "action", "")) if entries else ""
    )
    return (
        "You are the strategic advisor for an ARC-AGI-3 interactive game agent. "
        "Choose the single next primitive action most likely to make progress. "
        "Infer the mechanic from the current board and recent measured effects. "
        "Do not explain. Do not repeat a measured no-op when an untried reversible "
        "probe is available.\n\n"
        f"Level: {level}\n"
        f"Last action: {last_action or 'NONE'}\n"
        f"Recent action=effect evidence: {', '.join(evidence) or 'none'}\n"
        f"Allowed actions: {', '.join(valid_actions)}\n\n"
        "Current 64x64 color grid:\n"
        f"{board_text}\n\n"
        'Return only JSON: {"action":"UP|DOWN|LEFT|RIGHT|SPACE"}'
    )


def _parse_action(text: str, valid_actions: list[str]) -> str:
    match = re.search(r"\\{.*?\\}", text, re.DOTALL)
    candidates: list[str] = []
    if match:
        try:
            payload = json.loads(match.group(0))
            candidates.append(_normalize_action(payload.get("action")))
        except (TypeError, ValueError, json.JSONDecodeError):
            pass
    upper = text.upper()
    candidates.extend(
        action
        for action in PRIMITIVE_ORDER
        if action in upper and action not in candidates
    )
    return next((action for action in candidates if action in valid_actions), "")


def _confidence_blocked(
    margin: float,
    min_margin: float,
    valid_count: int,
) -> bool:
    """A one-candidate action space has no pairwise confidence margin."""

    return valid_count > 1 and margin < min_margin


class QwenActionAdvisor:
    """Lazy, bounded, fail-open action critic."""

    def __init__(
        self,
        model_dir: str,
        *,
        dependency_bundle: str | None = None,
        device: str = "cpu",
        cpu_threads: int = 4,
        max_calls_per_game: int = 40,
        max_calls_per_level: int = 12,
        min_interval_seconds: float = 8.0,
        min_margin: float = 0.5,
        tree_skip_margin: float | None = None,
        skip_single_control: bool = False,
        max_new_tokens: int = 8,
        cache_size: int = 128,
    ) -> None:
        self.model_dir = Path(model_dir)
        self.dependency_bundle = (
            Path(dependency_bundle) if dependency_bundle else None
        )
        self.device = str(device).strip().lower()
        if self.device not in {"cpu", "cuda"}:
            raise ValueError(f"unsupported advisor device: {device!r}")
        self.cpu_threads = max(1, min(16, int(cpu_threads)))
        self.max_calls_per_game = max(1, int(max_calls_per_game))
        self.max_calls_per_level = max(1, int(max_calls_per_level))
        self.min_interval_seconds = max(0.0, float(min_interval_seconds))
        self.min_margin = max(0.0, min(1.0, float(min_margin)))
        self.tree_skip_margin = (
            None
            if tree_skip_margin is None
            else max(0.0, min(1.0, float(tree_skip_margin)))
        )
        self.skip_single_control = bool(skip_single_control)
        self.max_new_tokens = max(1, min(32, int(max_new_tokens)))
        self.cache_size = max(1, int(cache_size))
        self._cache: collections.OrderedDict[str, str] = collections.OrderedDict()
        self._lock = threading.RLock()
        self._load_lock = threading.Lock()
        self._tokenizer = None
        self._model = None
        self._torch = None
        self._load_error: str | None = None
        self._last_call: dict[str, float] = {}
        self._calls: dict[str, int] = {}
        self._level_calls: dict[tuple[str, int], int] = {}
        self._metrics_root = Path(
            os.environ.get(
                "ARC3_QWEN_ADVISOR_METRICS_ROOT",
                "/kaggle/working/qwen_action_advisor",
            )
        )
        self._status_path = Path(
            os.environ.get(
                "ARC3_QWEN_ADVISOR_STATUS_PATH",
                "/kaggle/working/qwen_action_advisor_status.json",
            )
        )
        self._status = {
            "enabled": True,
            "model_dir": str(self.model_dir),
            "dependency_bundle": (
                str(self.dependency_bundle)
                if self.dependency_bundle is not None
                else None
            ),
            "device": self.device,
            "cpu_threads": self.cpu_threads,
            "loaded": False,
            "load_error": None,
            "triggers": 0,
            "advise_calls": 0,
            "summary_board_changed_false": 0,
            "summary_gameplay_changed_false": 0,
            "history_noop_seen": 0,
            "visual_repeat_seen": 0,
            "cache_hits": 0,
            "confidence_rejected": 0,
            "evidence_rejected": 0,
            "inferences": 0,
            "injected": 0,
            "refused": 0,
            "min_margin": self.min_margin,
            "tree_skip_margin": self.tree_skip_margin,
            "tree_confidence_skips": 0,
            "single_control_skips": 0,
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
                # The competition image can mix a newer Transformers with a
                # Pillow whose private typing module lacks aliases imported by
                # the former. These aliases are annotations only.
                import numbers

                if not hasattr(numbers, "_IntegralLike"):
                    numbers._IntegralLike = numbers.Integral  # type: ignore[attr-defined]
                try:
                    import PIL._typing as pil_typing

                    if not hasattr(pil_typing, "_Ink"):
                        pil_typing._Ink = Any  # type: ignore[attr-defined]
                except Exception:
                    pass
                model_root = str(self.model_dir)
                dependency_paths = [model_root]
                if self.device == "cuda":
                    dependency_root = self.model_dir
                    bundle = (
                        self.dependency_bundle
                        if self.dependency_bundle is not None
                        else self.model_dir / "bitsandbytes_bundle.zip"
                    )
                    if bundle.is_dir():
                        dependency_root = bundle
                    elif (
                        not (self.model_dir / "bitsandbytes").is_dir()
                        and bundle.is_file()
                    ):
                        import zipfile

                        dependency_root = Path(
                            os.environ.get(
                                "ARC3_QWEN_ADVISOR_DEPS_DIR",
                                "/kaggle/working/arc3_qwen_advisor_deps",
                            )
                        )
                        if not (
                            dependency_root / "bitsandbytes" / "__init__.py"
                        ).is_file():
                            dependency_root.mkdir(parents=True, exist_ok=True)
                            with zipfile.ZipFile(bundle) as archive:
                                archive.extractall(dependency_root)
                    dependency_paths.insert(0, str(dependency_root))
                for dependency_path in dependency_paths:
                    if dependency_path not in sys.path:
                        sys.path.insert(0, dependency_path)
                import torch
                from transformers import (
                    AutoModelForCausalLM,
                    AutoTokenizer,
                )

                if self.device == "cpu":
                    torch.set_num_threads(self.cpu_threads)
                tokenizer = AutoTokenizer.from_pretrained(
                    self.model_dir,
                    local_files_only=True,
                )
                if tokenizer.pad_token_id is None:
                    tokenizer.pad_token = tokenizer.eos_token
                if self.device == "cpu":
                    model = AutoModelForCausalLM.from_pretrained(
                        self.model_dir,
                        local_files_only=True,
                        torch_dtype=torch.bfloat16,
                        device_map={"": "cpu"},
                        low_cpu_mem_usage=True,
                    )
                else:
                    from transformers import BitsAndBytesConfig

                    quantization = BitsAndBytesConfig(
                        load_in_4bit=True,
                        bnb_4bit_quant_type="nf4",
                        bnb_4bit_compute_dtype=torch.bfloat16,
                        bnb_4bit_use_double_quant=True,
                    )
                    model = AutoModelForCausalLM.from_pretrained(
                        self.model_dir,
                        local_files_only=True,
                        quantization_config=quantization,
                        device_map={"": 0},
                        low_cpu_mem_usage=True,
                    )
                model.generation_config.do_sample = False
                model.generation_config.temperature = None
                model.generation_config.top_p = None
                model.generation_config.top_k = None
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

    def _infer(
        self,
        prompt: str,
        valid_actions: list[str],
    ) -> tuple[str, str, float]:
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
            max_length=4096,
        ).to(self.device)
        with self._torch.inference_mode():
            generation = self._model.generate(
                **inputs,
                max_new_tokens=self.max_new_tokens,
                do_sample=False,
                pad_token_id=tokenizer.pad_token_id,
                eos_token_id=tokenizer.eos_token_id,
                use_cache=True,
                return_dict_in_generate=True,
                output_scores=True,
            )
        width = inputs["input_ids"].shape[1]
        text = tokenizer.decode(
            generation.sequences[0, width:],
            skip_special_tokens=True,
        )
        action = _parse_action(text, valid_actions)
        margin = 0.0
        if generation.scores:
            token_ids: list[int] = []
            for candidate in valid_actions:
                encoded = tokenizer.encode(
                    candidate,
                    add_special_tokens=False,
                )
                if len(encoded) == 1:
                    token_ids.append(int(encoded[0]))
            if len(token_ids) >= 2:
                probabilities = self._torch.softmax(
                    generation.scores[0][0, token_ids].float(),
                    dim=-1,
                )
                ordered = sorted(
                    probabilities.tolist(),
                    reverse=True,
                )
                margin = float(ordered[0] - ordered[1])
        return action, text, margin

    def advise(
        self,
        *,
        game: str,
        current_frame: Any,
        entries: list[Any],
        valid_actions: list[Any],
        previous_step_summary: Any = None,
        tree_margin: float | None = None,
    ) -> dict[str, Any]:
        started = time.monotonic()
        normalized_valid = [
            _normalize_action(item)
            for item in (valid_actions or [])
            if _normalize_action(item) in PRIMITIVE_ORDER
        ]
        evidence, last_effect = _recent_evidence(entries)
        evidence_effects: dict[str, set[str]] = {}
        for item in evidence:
            action_name, separator, effect_name = item.partition("=")
            if separator and action_name and effect_name:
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
            if (
                self._status["advise_calls"] == 1
                or summary_board_false
                or summary_gameplay_false
            ):
                self._write_status()
        if summary_board_false or summary_gameplay_false:
            last_effect = "noop"
        repeated = _visual_repeat(entries, current_frame)
        if repeated:
            with self._lock:
                self._status["visual_repeat_seen"] += 1
        trigger = last_effect == "noop" or repeated
        if not trigger or not normalized_valid:
            return {"status": "not_triggered"}
        if self.skip_single_control and len(normalized_valid) <= 1:
            with self._lock:
                self._status["single_control_skips"] += 1
                self._write_status()
            return {"status": "single_control_skip"}
        if (
            self.tree_skip_margin is not None
            and tree_margin is not None
            and float(tree_margin) >= self.tree_skip_margin
        ):
            with self._lock:
                self._status["tree_confidence_skips"] += 1
                self._write_status()
            return {
                "status": "tree_confidence_skip",
                "tree_margin": float(tree_margin),
            }
        level = int(_value(current_frame, "level", 1) or 1)
        with self._lock:
            self._status["triggers"] += 1
            if self._calls.get(game, 0) >= self.max_calls_per_game:
                self._status["refused"] += 1
                self._write_status()
                return {"status": "game_budget"}
            if self._level_calls.get((game, level), 0) >= self.max_calls_per_level:
                self._status["refused"] += 1
                self._write_status()
                return {"status": "level_budget"}
            last_call = self._last_call.get(game, 0.0)
            if started - last_call < self.min_interval_seconds:
                self._status["refused"] += 1
                self._write_status()
                return {"status": "cooldown"}
            board_text = "\n".join(_board(current_frame))
            last_action = (
                _normalize_action(_value(entries[-1], "action", ""))
                if entries
                else ""
            )
            key = json.dumps(
                [game, level, board_text, last_action, evidence],
                ensure_ascii=True,
                separators=(",", ":"),
            )
            if key in self._cache:
                action = self._cache.pop(key)
                self._cache[key] = action
                self._status["cache_hits"] += 1
                self._status["injected"] += 1
                self._write_status()
                return {
                    "status": "cached",
                    "action": action,
                    "last_effect": last_effect,
                    "visual_repeat": repeated,
                }
            if not self._load():
                return {"status": "load_error", "error": self._load_error}
            prompt = _render_prompt(
                current_frame,
                entries,
                normalized_valid,
            )
            self._last_call[game] = started
            self._calls[game] = self._calls.get(game, 0) + 1
            self._level_calls[(game, level)] = (
                self._level_calls.get((game, level), 0) + 1
            )
            self._status["inferences"] += 1
            try:
                action, raw, margin = self._infer(
                    prompt,
                    normalized_valid,
                )
            except Exception as exc:
                self._status["errors"] += 1
                self._write_status()
                self._log(
                    game,
                    {
                        "timestamp": time.time(),
                        "status": "error",
                        "error": f"{type(exc).__name__}: {exc}"[:500],
                    },
                )
                return {"status": "error"}
            prior_effects = evidence_effects.get(action, set())
            evidence_blocked = bool(prior_effects & {"noop", "game_over"})
            confidence_blocked = _confidence_blocked(
                margin,
                self.min_margin,
                len(normalized_valid),
            )
            accepted = (
                bool(action)
                and action != last_action
                and not evidence_blocked
                and not confidence_blocked
            )
            if accepted:
                self._status["injected"] += 1
                self._cache[key] = action
                while len(self._cache) > self.cache_size:
                    self._cache.popitem(last=False)
            else:
                self._status["refused"] += 1
                if confidence_blocked:
                    self._status["confidence_rejected"] += 1
                if evidence_blocked:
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
                    "action": action,
                    "margin": margin,
                    "min_margin": self.min_margin,
                    "prior_effects": sorted(prior_effects),
                    "evidence_blocked": evidence_blocked,
                    "confidence_blocked": confidence_blocked,
                    "raw": raw[-160:],
                    "latency_seconds": time.monotonic() - started,
                },
            )
            return {
                "status": "accepted" if accepted else "refused",
                "action": action,
                "margin": margin,
                "last_effect": last_effect,
                "visual_repeat": repeated,
            }


def _game_key(agent: Any, state_path: Any = None) -> str:
    game = (
        getattr(agent, "game_id", None)
        or getattr(agent, "_game_id", None)
    )
    if game:
        return str(game)
    if state_path is not None:
        path = Path(state_path)
        match = GAME_ID_RE.search(path.name)
        if match is not None:
            return match.group(1)
        stem = path.stem
        for suffix in (
            "_tool_runtime_state",
            "_runtime_state",
            "_state",
        ):
            if stem.endswith(suffix):
                stem = stem[: -len(suffix)]
                break
        return stem or path.parent.name or "unknown"
    return "unknown"


def install(
    model_dir: str,
    *,
    dependency_bundle: str | None = None,
    **options: Any,
) -> dict[str, Any]:
    """Install one lazy advisor wrapper on the current ToolAgent class."""
    import inference.agent.tool_agent as agent

    if getattr(agent, "_arc3_qwen_advisor_installed", False):
        return {"installed": True, "already_installed": True}
    advisor = QwenActionAdvisor(
        model_dir,
        dependency_bundle=dependency_bundle,
        **options,
    )
    original_prompt = agent.ToolAgent._build_user_prompt
    original_session = agent.ToolAgent._ensure_session

    @functools.wraps(original_session)
    def ensure_session(self, state_path):
        result = original_session(self, state_path)
        self._arc3_qwen_advisor_game = _game_key(self, state_path)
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
        game = getattr(
            self,
            "_arc3_qwen_advisor_game",
            _game_key(self),
        )
        advice = advisor.advise(
            game=game,
            current_frame=current_frame,
            entries=list(history_entries or []),
            valid_actions=list(valid_actions or []),
            previous_step_summary=previous_step_summary,
            tree_margin=getattr(
                self,
                "_arc3_tree_last_margin",
                None,
            ),
        )
        if advice.get("status") not in {"accepted", "cached"}:
            return prompt
        action = _normalize_action(advice.get("action"))
        if action not in PRIMITIVE_ORDER:
            return prompt
        line = (
            "Local ARC action critic (low-frequency private prior; may be "
            f"wrong): consider {action}. Ignore it if stronger observed "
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
        self._arc3_qwen_advisor_game = _game_key(self)
        self._build_user_prompt = prompt_with_advisor.__get__(self, type(self))

    agent.ToolAgent.__init__ = init_with_advisor
    agent._arc3_qwen_advisor_installed = True
    agent._arc3_qwen_advisor = advisor
    return {
        "installed": True,
        "model_dir": str(model_dir),
        "trigger": "observed_noop_or_visible_state_repeat",
        "read_only": True,
        "max_calls_per_game": advisor.max_calls_per_game,
        "max_calls_per_level": advisor.max_calls_per_level,
        "min_interval_seconds": advisor.min_interval_seconds,
        "tree_skip_margin": advisor.tree_skip_margin,
        "skip_single_control": advisor.skip_single_control,
    }
