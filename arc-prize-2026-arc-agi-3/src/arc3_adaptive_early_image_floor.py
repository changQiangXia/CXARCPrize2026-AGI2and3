"""Preserve visual detail while the first levels introduce new mechanics."""

from __future__ import annotations

from typing import Any

try:
    from src import arc3_adaptive_context_budget as adaptive
except ImportError:
    import arc3_adaptive_context_budget as adaptive


EARLY_LEVELS = 3
EARLY_IMAGE_FLOOR = 6


def install(
    controller_cls: type = adaptive.AdaptiveContextController,
) -> dict[str, Any]:
    """Keep image scale at 6 or above through level 3."""

    if getattr(
        controller_cls,
        "_arc3_adaptive_early_image_floor",
        False,
    ):
        return {
            "installed": True,
            "reason": "already_installed",
            "early_levels": EARLY_LEVELS,
            "early_image_floor": EARLY_IMAGE_FLOOR,
        }

    original_set_image_scale = controller_cls._set_image_scale

    def set_image_scale(
        self: Any,
        value: int,
        reason: str,
    ) -> bool:
        current_level = (
            1 if self.last_level is None else int(self.last_level)
        )
        if current_level <= EARLY_LEVELS:
            value = max(EARLY_IMAGE_FLOOR, int(value))
        return original_set_image_scale(self, value, reason)

    controller_cls._set_image_scale = set_image_scale
    controller_cls._arc3_adaptive_early_image_floor = True
    return {
        "installed": True,
        "reason": "patched",
        "early_levels": EARLY_LEVELS,
        "early_image_floor": EARLY_IMAGE_FLOOR,
    }
