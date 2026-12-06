"""Locked ARC-AGI-3 evaluation panels."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PANELS = ROOT / "configs" / "arc3_panels.json"


class PanelError(ValueError):
    """A panel definition is malformed or inconsistent."""


@dataclass(frozen=True)
class Panel:
    name: str
    games: tuple[str, ...]
    role: str
    training_allowed: bool
    metadata: dict[str, Any]

    def includes(self, game_id: str) -> bool:
        short_id = str(game_id).split("-", 1)[0]
        return short_id in self.games

    def filter(self, records: Iterable[Any]) -> list[Any]:
        selected = []
        for record in records:
            game_id = (
                record.get("game_id")
                if isinstance(record, dict)
                else getattr(record, "game_id", None)
            )
            if game_id is not None and self.includes(str(game_id)):
                selected.append(record)
        return selected


class PanelRegistry:
    def __init__(self, panels: dict[str, Panel]) -> None:
        self._panels = dict(panels)

    @classmethod
    def load(cls, path: Path = DEFAULT_PANELS) -> "PanelRegistry":
        payload = json.loads(path.read_text(encoding="utf-8"))
        raw_panels = payload.get("panels")
        if not isinstance(raw_panels, dict):
            raise PanelError("panel file must contain a panels object")
        panels: dict[str, Panel] = {}
        for name, raw in raw_panels.items():
            if not isinstance(raw, dict):
                raise PanelError(f"panel {name!r} must be an object")
            games = tuple(str(item).split("-", 1)[0] for item in raw.get("games", []))
            if not games:
                raise PanelError(f"panel {name!r} has no games")
            if len(games) != len(set(games)):
                raise PanelError(f"panel {name!r} contains duplicate games")
            panels[str(name)] = Panel(
                name=str(name),
                games=games,
                role=str(raw.get("role") or ""),
                training_allowed=bool(raw.get("training_allowed", False)),
                metadata={
                    key: value
                    for key, value in raw.items()
                    if key not in {"games", "role", "training_allowed"}
                },
            )
        registry = cls(panels)
        registry.validate()
        return registry

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._panels))

    def get(self, name: str) -> Panel:
        try:
            return self._panels[name]
        except KeyError as exc:
            raise PanelError(
                f"unknown panel {name!r}; available: {', '.join(self.names)}"
            ) from exc

    def validate(self) -> None:
        full = set(self.get("public_full").games)
        dev_default = set(self.get("dev_default_10").games)
        stable = set(self.get("stable_screen").games)
        hard = set(self.get("hard_tail").games)
        if not dev_default <= full:
            raise PanelError(
                "dev_default_10 contains games outside public_full: "
                + ", ".join(sorted(dev_default - full))
            )
        if not stable <= full:
            raise PanelError(
                "stable_screen contains games outside public_full: "
                + ", ".join(sorted(stable - full))
            )
        if not hard <= full:
            raise PanelError(
                "hard_tail contains games outside public_full: "
                + ", ".join(sorted(hard - full))
            )
        overlap = stable & hard
        if overlap:
            raise PanelError(
                "stable_screen and hard_tail overlap: "
                + ", ".join(sorted(overlap))
            )
        parametric = self.get("parametric_25")
        if set(parametric.games) & full:
            raise PanelError(
                "parametric_25 overlaps public games: "
                + ", ".join(sorted(set(parametric.games) & full))
            )
        if parametric.training_allowed:
            raise PanelError("parametric_25 must remain a no-training panel")

    def as_dict(self) -> dict[str, Any]:
        return {
            "panels": {
                name: {
                    "games": list(panel.games),
                    "role": panel.role,
                    "training_allowed": panel.training_allowed,
                    **panel.metadata,
                }
                for name, panel in self._panels.items()
            }
        }
