"""Conservative level-1 scheduler floor for ARC-AGI-3."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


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
class Level1PriorityConfig:
    enabled: bool = True
    floor: float = 250.0
    max_actions: int = 75

    @classmethod
    def from_env(
        cls,
        environ: dict[str, str] | None = None,
    ) -> "Level1PriorityConfig":
        env = os.environ if environ is None else environ
        try:
            floor = float(env.get("ARC3_LEVEL1_PRIORITY_FLOOR_VALUE", "250"))
        except (TypeError, ValueError):
            floor = 250.0
        return cls(
            enabled=_as_bool(
                env.get("ARC3_LEVEL1_PRIORITY_FLOOR"),
                True,
            ),
            floor=max(0.0, floor),
            max_actions=_as_int(
                env.get("ARC3_LEVEL1_PRIORITY_FLOOR_ACTIONS"),
                75,
                1,
            ),
        )


def install_level1_priority_floor(
    modules: list[Any],
    *,
    config: Level1PriorityConfig | None = None,
    status_path: Path | None = None,
) -> dict[str, Any]:
    """Patch every module that owns a scheduler priority function."""

    config = config or Level1PriorityConfig()
    report = {
        "installed": False,
        "enabled": config.enabled,
        "config": asdict(config),
        "patched_modules": [],
        "already_patched": [],
        "missing_modules": [],
    }
    if not config.enabled:
        report["reason"] = "disabled_by_config"
        _write_status(status_path, report)
        return report

    patched = []
    already = []
    missing = []
    for module in modules:
        name = str(getattr(module, "__name__", repr(module)))
        original = getattr(module, "priority_value", None)
        if not callable(original):
            missing.append(name)
            continue
        if getattr(module, "_arc3_level1_priority_patched", False):
            already.append(name)
            continue

        def boosted_priority(
            state: Any,
            *args: Any,
            _original: Any = original,
            **kwargs: Any,
        ) -> Any:
            value = _original(state, *args, **kwargs)
            level = getattr(state, "level", 1)
            actions = getattr(state, "actions", 0)
            try:
                level = int(level)
                actions = float(actions)
            except (TypeError, ValueError):
                return value
            if level == 1 and actions < config.max_actions:
                try:
                    return max(float(value), config.floor)
                except (TypeError, ValueError):
                    return value
            return value

        boosted_priority.__name__ = getattr(
            original,
            "__name__",
            "priority_value",
        )
        boosted_priority.__doc__ = getattr(original, "__doc__", None)
        setattr(module, "priority_value", boosted_priority)
        setattr(module, "_arc3_level1_priority_patched", True)
        setattr(module, "_arc3_level1_priority_original", original)
        patched.append(name)

    report["patched_modules"] = patched
    report["already_patched"] = already
    report["missing_modules"] = missing
    report["installed"] = bool(patched or already)
    if not report["installed"]:
        report["reason"] = "no_priority_value_hooks"
    _write_status(status_path, report)
    return report


def _write_status(path: Path | None, payload: dict[str, Any]) -> None:
    if path is None:
        return
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
