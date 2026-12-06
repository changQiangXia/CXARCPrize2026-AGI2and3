"""Keep image scale stable at level boundaries until prompt pressure is seen."""

from __future__ import annotations

from typing import Any

try:
    from src import arc3_adaptive_context_budget as adaptive
except ImportError:
    import arc3_adaptive_context_budget as adaptive


def install(
    controller_cls: type = adaptive.AdaptiveContextController,
) -> dict[str, Any]:
    """Install an idempotent level-progress image-restore guard."""

    if getattr(
        controller_cls,
        "_arc3_stable_level_image_restore",
        False,
    ):
        return {
            "installed": True,
            "reason": "already_installed",
            "policy": "observe_prompt_only",
        }

    original_observe_turn = controller_cls.observe_turn

    def observe_turn(self: Any, **kwargs: Any) -> dict[str, Any]:
        previous_scale = self.image_scale
        observation = original_observe_turn(self, **kwargs)
        if (
            kwargs.get("level_transition")
            and self.image_scale > previous_scale
            and self.last_reason == "level_progress_restore_image"
        ):
            self.image_scale = previous_scale
            self.last_reason = "level_progress_keep_context"
            observation["image_scale"] = previous_scale
            observation["last_reason"] = "level_progress_keep_context"
        return observation

    controller_cls.observe_turn = observe_turn
    controller_cls._arc3_stable_level_image_restore = True
    return {
        "installed": True,
        "reason": "patched",
        "policy": "observe_prompt_only",
    }
