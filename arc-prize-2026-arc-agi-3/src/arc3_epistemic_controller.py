"""Goal-first epistemic tools for the ARC3 frontier controller.

The scored model remains frozen.  This module adds observable, evidence-linked
queries for functional object roles, competing goal hypotheses, hierarchical
effect lookup, candidate generation, and an advisory phase supervisor.  None of
the helpers may execute an action, reset a game, or promote a table hit to a
permanent rule.
"""

from __future__ import annotations

import json
import os
import textwrap
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


PROMPT_HEADER = "=== GOAL-FIRST EPISTEMIC TOOLKIT ==="
PROMPT_FOOTER = "=== END GOAL-FIRST EPISTEMIC TOOLKIT ==="
LOCAL_CLICK_MODEL = (
    Path(__file__).resolve().parents[1]
    / "models"
    / "arc3_click_effect_extratrees_v1.json"
)


class EpistemicControllerError(RuntimeError):
    """The epistemic controller could not be installed safely."""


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
class EpistemicConfig:
    enabled: bool = True
    roles: bool = True
    goals: bool = True
    routing: bool = True
    supervisor: bool = True
    candidates: bool = True
    world_model: bool = True
    effect_model: bool = True
    click_model: bool = True
    click_model_path: str = "/kaggle/arc3_click_effect_model.json"
    max_prompt_chars: int = 2_500
    role_window: int = 32

    @classmethod
    def from_env(
        cls,
        environ: dict[str, str] | None = None,
    ) -> "EpistemicConfig":
        env = os.environ if environ is None else environ
        return cls(
            enabled=_as_bool(env.get("ARC3_EPISTEMIC_CONTROLLER"), True),
            roles=_as_bool(env.get("ARC3_EPISTEMIC_ROLES"), True),
            goals=_as_bool(env.get("ARC3_EPISTEMIC_GOALS"), True),
            routing=_as_bool(env.get("ARC3_EPISTEMIC_ROUTING"), True),
            supervisor=_as_bool(env.get("ARC3_EPISTEMIC_SUPERVISOR"), True),
            candidates=_as_bool(env.get("ARC3_EPISTEMIC_CANDIDATES"), True),
            world_model=_as_bool(
                env.get("ARC3_EPISTEMIC_WORLD_MODEL"),
                True,
            ),
            effect_model=_as_bool(
                env.get("ARC3_EPISTEMIC_EFFECT_MODEL"),
                True,
            ),
            click_model=_as_bool(
                env.get("ARC3_EPISTEMIC_CLICK_MODEL"),
                True,
            ),
            click_model_path=env.get(
                "ARC3_EPISTEMIC_CLICK_MODEL_PATH",
                "/kaggle/arc3_click_effect_model.json",
            ),
            max_prompt_chars=_as_int(
                env.get("ARC3_EPISTEMIC_MAX_PROMPT_CHARS"),
                2_500,
                500,
            ),
            role_window=_as_int(
                env.get("ARC3_EPISTEMIC_ROLE_WINDOW"),
                32,
                4,
            ),
        )

    def enabled_tools(self) -> list[str]:
        tools: list[str] = []
        if self.roles:
            tools.append("object_roles")
        if self.goals:
            tools.append("goal_hypotheses")
        if self.routing:
            tools.extend(
                (
                    "hierarchical_lookup",
                    "route_table",
                    "retrieve_similar_objects",
                    "forecast_effect",
                )
            )
        if self.supervisor:
            tools.append("supervisor_status")
        if self.candidates:
            tools.append("candidate_actions")
        if self.world_model:
            tools.append("validate_world_model")
        if self.effect_model:
            tools.append("counterfactual_effect_scores")
        if self.click_model:
            tools.append("counterfactual_click_scores")
        return tools


def render_prompt(config: EpistemicConfig) -> str:
    tools = config.enabled_tools()
    lines = [
        PROMPT_HEADER,
        "Treat this as a goal-first evidence protocol, not an autonomous policy. "
        "Tools return confidence-bearing observations and never execute actions.",
    ]
    if "object_roles" in tools:
        lines.append(
            "Call `object_roles()` to identify the controlled entity, movable "
            "or target-like objects, HUD-like regions, and evidence support. "
            "Appearance is not a role; use the reported motion/effect evidence."
        )
    if "goal_hypotheses" in tools:
        lines.append(
            "At each uncertain checkpoint call `goal_hypotheses()`, keep one "
            "leading and one alternative observable goal, and choose a probe by "
            "how strongly it discriminates them. Persist durable goal conclusions "
            "through PLAYBOOK evidence when possible."
        )
    if "hierarchical_lookup" in tools:
        lines.append(
            "Before repeating or overriding an operator, call "
            "`hierarchical_lookup(action)` or `forecast_effect(action)`. "
            "Specific-to-coarse support is evidence, never a permanent blacklist."
        )
        lines.append(
            "Use `route_table()` as a deterministic scene-route prior. It may "
            "select a primary and secondary analysis view, but must retain the "
            "uniform fallback when support or margins are weak."
        )
        lines.append(
            "Use `retrieve_similar_objects(...)` as a bounded inverted-index "
            "lookup for object/effect memory; it returns evidence IDs, never a "
            "stored action to execute unchanged."
        )
    if "candidate_actions" in tools:
        lines.append(
            "Use `candidate_actions(limit=2-5)` as candidate generation, then "
            "reason over or rerank only those candidates. Preserve current "
            "legality and do not execute a generated candidate automatically."
        )
    if "supervisor_status" in tools:
        lines.append(
            "Call `supervisor_status()` after repeated no-op/HUD effects, "
            "repeated actions, apparent cycles, or frontier exhaustion. "
            "A recommendation to probe/replan/recover is advisory; never reset "
            "solely because a phase label changed."
        )
    if "validate_world_model" in tools:
        lines.append(
            "After repeated prediction mismatches, you may write a small "
            "observable transition function and call `validate_world_model(fn)`. "
            "Use simulator-guided planning only after exact replay on the "
            "reported observed transitions; mismatches are counterexamples."
        )
    if "counterfactual_effect_scores" in tools:
        lines.append(
            "Use `counterfactual_effect_scores()` as a bounded safety prior "
            "trained on real public one-step labels. It estimates whether a "
            "legal control changes gameplay, not whether it advances the goal; "
            "never let it override goal semantics or select a policy alone."
        )
    if "counterfactual_click_scores" in tools:
        lines.append(
            "Use `counterfactual_click_scores()` to rerank component-center "
            "click targets by estimated immediate gameplay change. It is a "
            "goal-agnostic target prior and cannot select the objective alone."
        )
    lines.append(
        "Prediction-checked action queues remain authoritative. A mismatch or "
        "level transition invalidates the remaining queue and all stale plans."
    )
    lines.append(PROMPT_FOOTER)
    value = "\n".join(lines)
    if len(value) <= config.max_prompt_chars:
        return value
    return (
        value[: config.max_prompt_chars - len(PROMPT_FOOTER) - 2]
        + "\n"
        + PROMPT_FOOTER
    )


def _sandbox_helper_source() -> str:
    return textwrap.indent(
        textwrap.dedent(
            r'''
        _EPISTEMIC_ENGINE_TO_MODEL = {
            "ACTION1": "UP",
            "ACTION2": "DOWN",
            "ACTION3": "LEFT",
            "ACTION4": "RIGHT",
            "ACTION5": "INTERACT",
            "ACTION6": "MOUSE",
            "ACTION7": "UNDO",
            "ACTION8": "RESET",
        }
        _EPISTEMIC_DIRECTIONS = {
            "UP": (-1, 0),
            "DOWN": (1, 0),
            "LEFT": (0, -1),
            "RIGHT": (0, 1),
        }
        _COUNTERFACTUAL_MEAN = (
            0.24169986719787517,
            0.24169986719787517,
            0.24169986719787517,
            0.24169986719787517,
            0.033200531208499334,
            0.7783034528552457,
            0.2198993809053568,
            0.6250553342186723,
            0.22177954847277556,
            0.2182381584772023,
            0.3348732231567573,
            0.5735115095174856,
            0.46940017706949977,
            0.4773748952482795,
        )
        _COUNTERFACTUAL_STD = (
            0.4281133511050626,
            0.4281133511050626,
            0.4281133511050626,
            0.4281133511050626,
            0.17915986139751092,
            0.3150974639532313,
            0.21769398396901177,
            0.24520353912871967,
            0.4154435946695937,
            0.4130499541964379,
            0.18238578312853468,
            0.14178647180175646,
            0.15187122238736714,
            0.0915016180777363,
        )
        _COUNTERFACTUAL_COEFFICIENT = (
            -0.007365285480612155,
            -0.009332158637184902,
            0.0009748287799002626,
            -0.04534581734011595,
            0.1459267224063748,
            0.7295592634132045,
            0.056852777146490584,
            -0.026496690557544784,
            0.18265396674512047,
            1.4902929208215099,
            -0.21164270344721745,
            1.1529453424088805,
            -1.2843699091836618,
            0.3397614706917183,
        )
        _COUNTERFACTUAL_INTERCEPT = 0.6780047257971783


        def _epistemic_feature(name, default=True):
            return bool(_EPISTEMIC_FEATURE_FLAGS.get(name, default))


        def _epistemic_action(value):
            text = str(value or "").strip().upper()
            base = text.split("(", 1)[0].split()[0] if text else ""
            return _EPISTEMIC_ENGINE_TO_MODEL.get(base, base)


        def _epistemic_interior(grid, border=2):
            if not grid:
                return ()
            return tuple(
                tuple(
                    row[border:-border]
                    if len(row) > border * 2
                    else row
                )
                for row in (
                    grid[border:-border]
                    if len(grid) > border * 2
                    else grid
                )
            )


        def _epistemic_mask_hash(cells):
            if not cells:
                return 0
            min_row = min(item[0] for item in cells)
            min_col = min(item[1] for item in cells)
            value = 2166136261
            for row, col in sorted(cells):
                value ^= (row - min_row) * 131 + (col - min_col) + 1
                value = (value * 16777619) & 0xFFFFFFFF
            return value


        def _epistemic_population_std(values):
            if not values:
                return 0.0
            mean = sum(values) / len(values)
            return (
                sum((value - mean) ** 2 for value in values)
                / len(values)
            ) ** 0.5


        def _counterfactual_features(grid, action_id, recent_action_ids):
            height = len(grid)
            width = max((len(row) for row in grid), default=0)
            counts = {}
            for row in grid:
                for value in row:
                    counts[int(value)] = counts.get(int(value), 0) + 1
            background = max(counts, key=counts.get) if counts else 0
            rows = []
            cols = []
            foreground_colors = set()
            interior_total = 0
            for row_index, row in enumerate(grid):
                for col_index, value in enumerate(row):
                    if row_index < 2 or col_index < 2:
                        continue
                    if row_index >= height - 2 or col_index >= width - 2:
                        continue
                    interior_total += 1
                    if int(value) == background:
                        continue
                    rows.append(row_index)
                    cols.append(col_index)
                    foreground_colors.add(int(value))
            history = [
                int(value)
                for value in recent_action_ids
                if 1 <= int(value) <= 5
            ]
            same = history.count(int(action_id))
            last = history[-1] if history else None
            inverse = (
                last is not None
                and {last, int(action_id)} in ({1, 2}, {3, 4})
            )
            spread = (
                _epistemic_population_std(rows)
                + _epistemic_population_std(cols)
            )
            return (
                *[float(action_id == value) for value in range(1, 6)],
                len(history) / 16.0,
                same / max(1, len(history)),
                len(set(history)) / 5.0,
                float(last == action_id),
                float(inverse),
                len(rows) / max(1, interior_total),
                len(counts) / 16.0,
                len(foreground_colors) / 16.0,
                spread / 64.0,
            )


        def _counterfactual_probability(features):
            logit = _COUNTERFACTUAL_INTERCEPT
            for value, mean, std, coefficient in zip(
                features,
                _COUNTERFACTUAL_MEAN,
                _COUNTERFACTUAL_STD,
                _COUNTERFACTUAL_COEFFICIENT,
            ):
                logit += ((value - mean) / std) * coefficient
            logit = max(-30.0, min(30.0, logit))
            return 1.0 / (1.0 + 2.718281828459045 ** (-logit))


        def _click_feature_vector(grid, row, col, components, recent_actions):
            height = len(grid)
            width = max((len(item) for item in grid), default=0)
            containing = next(
                (
                    item
                    for item in components
                    if (row, col) in item["cells"]
                ),
                None,
            )
            if containing is not None:
                area = containing["area"]
                component_height = containing["height"]
                component_width = containing["width"]
                center_row, center_col = containing["center"]
                color = containing["color"]
                same_color_count = sum(
                    item["color"] == color for item in components
                )
                same_area_count = sum(
                    item["area"] == area for item in components
                )
                nearest = min(
                    (
                        abs(item["center"][0] - row)
                        + abs(item["center"][1] - col)
                        for item in components
                        if item is not containing
                    ),
                    default=height + width,
                )
                aligned = sum(
                    item["center"][0] == row
                    or item["center"][1] == col
                    for item in components
                    if item is not containing
                )
                distance_center = (
                    abs(center_row - row) / max(1, height)
                    + abs(center_col - col) / max(1, width)
                )
            else:
                area = 0
                component_height = 0
                component_width = 0
                color = int(grid[row][col])
                same_color_count = sum(
                    int(value) == color for item in grid for value in item
                )
                same_area_count = 0
                center_row, center_col = row, col
                nearest = min(
                    (
                        abs(item["center"][0] - row)
                        + abs(item["center"][1] - col)
                        for item in components
                    ),
                    default=height + width,
                )
                aligned = sum(
                    item["center"][0] == row
                    or item["center"][1] == col
                    for item in components
                )
                distance_center = 0.0
            recent_click_count = sum(
                str(value).upper().startswith("MOUSE")
                for value in recent_actions
            )
            return (
                float(containing is not None),
                area / max(1, height * width),
                component_height / 64.0,
                component_width / 64.0,
                min(8.0, component_width / max(1, component_height)) / 8.0,
                center_row / max(1, height - 1),
                center_col / max(1, width - 1),
                distance_center,
                same_color_count / 16.0,
                same_area_count / 16.0,
                len(components) / 32.0,
                nearest / max(1, height + width),
                aligned / 16.0,
                recent_click_count / 16.0,
            )


        def _click_tree_probability(features):
            if not _CLICK_MODEL_TREES:
                return None
            total = 0.0
            for tree in _CLICK_MODEL_TREES:
                node = 0
                while tree["feature"][node] != -2:
                    feature_index = tree["feature"][node]
                    if features[feature_index] <= tree["threshold"][node]:
                        node = tree["children_left"][node]
                    else:
                        node = tree["children_right"][node]
                total += tree["positive"][node]
            return total / len(_CLICK_MODEL_TREES)


        def counterfactual_click_scores(limit=10):
            if not _epistemic_feature("ARC3_EPISTEMIC_CLICK_MODEL", True):
                return {"enabled": False, "reason": "disabled_by_config"}
            if not _CLICK_MODEL_TREES:
                return {"enabled": False, "reason": "click_model_not_loaded"}
            grid, _frame = _episodic_grid_at()
            components = _epistemic_components(grid)
            candidates = []
            seen = set()
            for item in components:
                if item["border_touch"]:
                    continue
                row, col = item["center"]
                if (row, col) in seen:
                    continue
                seen.add((row, col))
                candidates.append((row, col))
                if len(candidates) >= max(2, min(20, int(limit))):
                    break
            recent_actions = [
                str(item.action or "") for item in _episodic_entries()[-16:]
            ]
            scores = []
            for row, col in candidates:
                probability = _click_tree_probability(
                    _click_feature_vector(
                        grid,
                        row,
                        col,
                        components,
                        recent_actions,
                    )
                )
                scores.append(
                    {
                        "row": row,
                        "col": col,
                        "effective_probability": round(probability or 0.0, 4),
                    }
                )
            scores.sort(
                key=lambda item: (
                    -item["effective_probability"],
                    item["row"],
                    item["col"],
                )
            )
            return {
                "enabled": True,
                "model": "official_public_click_extratrees_v1",
                "training_records": _CLICK_MODEL_RECORDS,
                "scores": scores,
                "claim_boundary": (
                    "Click scores estimate immediate gameplay change only. "
                    "They do not identify the goal or authorize an autonomous "
                    "click policy."
                ),
            }


        def _epistemic_components(grid, border=2, limit=24):
            if not grid:
                return []
            height = len(grid)
            width = max((len(row) for row in grid), default=0)
            if not height or not width:
                return []
            counts = {}
            for row in grid:
                for value in row:
                    counts[value] = counts.get(value, 0) + 1
            background = max(counts, key=counts.get) if counts else 0
            seen = set()
            components = []
            for row in range(height):
                for col in range(min(width, len(grid[row]))):
                    if (row, col) in seen or int(grid[row][col]) == background:
                        continue
                    color = int(grid[row][col])
                    queue = [(row, col)]
                    seen.add((row, col))
                    cells = []
                    cursor = 0
                    while cursor < len(queue):
                        current_row, current_col = queue[cursor]
                        cursor += 1
                        cells.append((current_row, current_col))
                        for next_row, next_col in (
                            (current_row - 1, current_col),
                            (current_row + 1, current_col),
                            (current_row, current_col - 1),
                            (current_row, current_col + 1),
                        ):
                            if (
                                next_row < 0
                                or next_row >= height
                                or next_col < 0
                                or next_col >= len(grid[next_row])
                                or (next_row, next_col) in seen
                                or int(grid[next_row][next_col]) != color
                            ):
                                continue
                            seen.add((next_row, next_col))
                            queue.append((next_row, next_col))
                    rows = [item[0] for item in cells]
                    cols = [item[1] for item in cells]
                    min_row, max_row = min(rows), max(rows)
                    min_col, max_col = min(cols), max(cols)
                    mask = _epistemic_mask_hash(cells)
                    border_touch = (
                        min_row < border
                        or min_col < border
                        or max_row >= height - border
                        or max_col >= width - border
                    )
                    components.append(
                        {
                            "color": color,
                            "cells": frozenset(cells),
                            "area": len(cells),
                            "bbox": [min_col, min_row, max_col + 1, max_row + 1],
                            "center": [
                                round(sum(rows) / len(rows)),
                                round(sum(cols) / len(cols)),
                            ],
                            "height": max_row - min_row + 1,
                            "width": max_col - min_col + 1,
                            "mask": mask,
                            "signature": (
                                color,
                                len(cells),
                                max_row - min_row + 1,
                                max_col - min_col + 1,
                                mask,
                            ),
                            "border_touch": border_touch,
                        }
                    )
            components.sort(
                key=lambda item: (
                    item["border_touch"],
                    -item["area"],
                    item["bbox"][1],
                    item["bbox"][0],
                    item["color"],
                )
            )
            return components[: max(1, int(limit))]


        def _epistemic_transition(index):
            entries = _episodic_entries()
            if index <= 0 or index > len(entries):
                raise ValueError("transition index outside history")
            after = [list(row) for row in entries[index - 1].frame._grid]
            if index <= 1:
                return [], after, _episodic_effect(index)
            before = [list(row) for row in entries[index - 2].frame._grid]
            return before, after, _episodic_effect(index)


        def _epistemic_movement(index):
            before, after, effect = _epistemic_transition(index)
            action = _epistemic_action(effect.get("action"))
            direction = _EPISTEMIC_DIRECTIONS.get(action)
            if direction is None or not before or not after:
                return []
            expected_row, expected_col = direction
            before_components = _epistemic_components(before)
            after_components = _epistemic_components(after)
            matches = []
            for left in before_components:
                for right in after_components:
                    if left["signature"] != right["signature"]:
                        continue
                    row_delta = right["center"][0] - left["center"][0]
                    col_delta = right["center"][1] - left["center"][1]
                    if row_delta == 0 and col_delta == 0:
                        continue
                    if (
                        (expected_row and row_delta * expected_row <= 0)
                        or (expected_col and col_delta * expected_col <= 0)
                    ):
                        continue
                    shifted = frozenset(
                        (row + row_delta, col + col_delta)
                        for row, col in left["cells"]
                    )
                    if shifted != right["cells"]:
                        continue
                    matches.append(
                        {
                            "signature": left["signature"],
                            "color": left["color"],
                            "area": left["area"],
                            "delta": [row_delta, col_delta],
                            "bbox": right["bbox"],
                            "evidence_id": effect["evidence_id"],
                        }
                    )
            matches.sort(key=lambda item: (item["area"], item["delta"]), reverse=True)
            return matches


        def object_roles(ref=None, window=32):
            if not _epistemic_feature("ARC3_EPISTEMIC_ROLES", True):
                return {"enabled": False, "reason": "disabled_by_config"}
            grid, frame = _episodic_grid_at(ref)
            cursor = _episodic_ref_index(ref)
            window = max(4, min(128, int(window)))
            start = max(1, cursor - window + 1)
            support = {}
            movement_evidence = []
            click_evidence = []
            for index in range(start, cursor + 1):
                item = _episodic_effect(index)
                action = _epistemic_action(item.get("action"))
                if action in _EPISTEMIC_DIRECTIONS:
                    for moved in _epistemic_movement(index):
                        signature = moved["signature"]
                        support[signature] = support.get(signature, 0) + 1
                        if len(movement_evidence) < 12:
                            movement_evidence.append(moved)
                elif action in {"MOUSE", "INTERACT", "SPACE"} and item["gameplay_changed"]:
                    if len(click_evidence) < 8:
                        click_evidence.append(item["evidence_id"])
            current = _epistemic_components(grid)
            active_signature = (
                max(support, key=support.get) if support else None
            )
            roles = []
            for index, component in enumerate(current, start=1):
                signature = component["signature"]
                movement_count = support.get(signature, 0)
                if signature == active_signature:
                    role = "controlled_entity_candidate"
                    confidence = min(0.95, 0.45 + 0.12 * movement_count)
                elif movement_count:
                    role = "movable_object_candidate"
                    confidence = min(0.85, 0.35 + 0.1 * movement_count)
                elif component["border_touch"]:
                    role = "hud_or_border_candidate"
                    confidence = 0.55
                elif component["area"] > 400:
                    role = "background_or_obstacle_candidate"
                    confidence = 0.45
                elif component["area"] <= 64:
                    role = "target_or_interactive_candidate"
                    confidence = 0.35
                else:
                    role = "object_candidate"
                    confidence = 0.3
                roles.append(
                    {
                        "object_id": f"O{index:03d}",
                        "role": role,
                        "confidence": round(confidence, 3),
                        "color": component["color"],
                        "area": component["area"],
                        "bbox": component["bbox"],
                        "center": component["center"],
                        "border_touch": component["border_touch"],
                        "movement_support": movement_count,
                    }
                )
            roles.sort(
                key=lambda item: (
                    item["role"] != "controlled_entity_candidate",
                    item["role"] != "target_or_interactive_candidate",
                    -item["confidence"],
                    -item["area"],
                )
            )
            return {
                "enabled": True,
                "level": int(frame.level),
                "step": int(frame.step),
                "window": cursor - start + 1 if cursor else 0,
                "active_object_hypothesis": (
                    roles[0]["object_id"]
                    if roles
                    and roles[0]["role"] == "controlled_entity_candidate"
                    else None
                ),
                "roles": roles[:12],
                "movement_evidence": movement_evidence,
                "interaction_evidence": click_evidence,
                "claim_boundary": (
                    "Functional roles are hypotheses inferred from visible "
                    "motion/effect evidence; appearance alone is insufficient."
                ),
            }


        def _epistemic_recent_evidence(action_name=None, limit=6):
            evidence = []
            for index in range(len(_episodic_entries()), 0, -1):
                item = _episodic_effect(index)
                if action_name and _epistemic_action(item["action"]) != action_name:
                    continue
                evidence.append(item["evidence_id"])
                if len(evidence) >= limit:
                    break
            return evidence


        def goal_hypotheses(window=32):
            if not _epistemic_feature("ARC3_EPISTEMIC_GOALS", True):
                return {"enabled": False, "reason": "disabled_by_config"}
            profile = scene_profile(window)
            roles = object_roles(window=window)
            hypotheses = []
            control_evidence = _epistemic_recent_evidence("RIGHT", 3)
            for action in ("UP", "DOWN", "LEFT", "RIGHT"):
                control_evidence.extend(_epistemic_recent_evidence(action, 2))
            control_evidence = list(dict.fromkeys(control_evidence))[:8]
            click_evidence = list(roles.get("interaction_evidence") or [])
            if roles.get("active_object_hypothesis") or profile["effective_actions"]:
                target_count = sum(
                    item["role"] in {
                        "target_or_interactive_candidate",
                        "movable_object_candidate",
                    }
                    for item in roles.get("roles", [])
                )
                hypotheses.append(
                    {
                        "hypothesis_id": "H1",
                        "goal": (
                            "Navigate the controlled/movable entity toward a "
                            "distinct target-like component or interaction region."
                        ),
                        "confidence": (
                            "medium"
                            if roles.get("active_object_hypothesis")
                            else "low"
                        ),
                        "evidence": control_evidence,
                        "probe": (
                            "Compare the next gameplay diff under two orthogonal "
                            "directions; retain object-relative motion, not raw "
                            "absolute coordinates."
                        ),
                        "target_candidates": target_count,
                    }
                )
            if click_evidence:
                hypotheses.append(
                    {
                        "hypothesis_id": "H2",
                        "goal": (
                            "Select a component or interaction region whose click "
                            "causes gameplay-relevant change."
                        ),
                        "confidence": "medium" if len(click_evidence) >= 2 else "low",
                        "evidence": click_evidence,
                        "probe": (
                            "Use one non-border component click at a time and "
                            "discard repeated targets that produce only HUD changes."
                        ),
                    }
                )
            interaction_evidence = []
            for action in ("INTERACT", "SPACE"):
                interaction_evidence.extend(
                    _epistemic_recent_evidence(action, 3)
                )
            if interaction_evidence:
                hypotheses.append(
                    {
                        "hypothesis_id": "H3",
                        "goal": (
                            "Trigger a stateful interaction or global transformation "
                            "using INTERACT/SPACE after satisfying an unknown precondition."
                        ),
                        "confidence": "low",
                        "evidence": interaction_evidence[:6],
                        "probe": (
                            "Change the controlled entity's relation to the most "
                            "plausible target, then test INTERACT once."
                        ),
                    }
                )
            if not hypotheses:
                hypotheses.append(
                    {
                        "hypothesis_id": "H1",
                        "goal": (
                            "Discover which legal action changes gameplay rather "
                            "than only HUD/border pixels."
                        ),
                        "confidence": "low",
                        "evidence": _epistemic_recent_evidence(limit=4),
                        "probe": (
                            "Execute one legal exploratory action and classify its "
                            "observable effect before forming a narrower goal."
                        ),
                    }
                )
            return {
                "enabled": True,
                "hypotheses": hypotheses[:3],
                "scene_profile": profile,
                "required_behavior": (
                    "Keep at least one alternative while uncertainty is high; "
                    "choose a probe that distinguishes the leading hypotheses."
                ),
                "claim_boundary": (
                    "Hypotheses are generated from observable history and are "
                    "not verified goals unless linked to real transition evidence."
                ),
            }


        def _epistemic_effect_summary(items):
            effects = {}
            for item in items:
                name = item["effect"]
                effects[name] = effects.get(name, 0) + 1
            return effects


        def hierarchical_lookup(action_name, ref=None, phase_mod=8):
            if not _epistemic_feature("ARC3_EPISTEMIC_ROUTING", True):
                return {"enabled": False, "reason": "disabled_by_config"}
            grid, _frame = _episodic_grid_at(ref)
            entries = _episodic_entries()
            cursor = _episodic_ref_index(ref)
            signature = _epistemic_action(action_name)
            phase_mod = max(0, int(phase_mod))
            current_interior = _epistemic_interior(grid)
            current_objects = tuple(
                sorted(
                    (
                        item["signature"]
                        for item in _epistemic_components(grid)
                    )
                )
            )
            previous_effect = (
                _episodic_effect(cursor - 1)["effect"]
                if cursor > 1
                else "unknown"
            )
            candidates = {
                "K4_full_phase_action": [],
                "K3_interior_phase_action": [],
                "K2_interior_action": [],
                "K1_object_signature_action": [],
                "K0_recent_effect_action": [],
                "Kminus1_action": [],
            }
            for index in range(1, cursor):
                before = [list(row) for row in entries[index - 1].frame._grid]
                item = _episodic_effect(index)
                if _epistemic_action(item["action"]) != signature:
                    continue
                phase_match = (
                    phase_mod <= 1
                    or index % phase_mod == cursor % phase_mod
                )
                full_match = before == grid
                interior_match = (
                    _epistemic_interior(before) == current_interior
                )
                object_match = (
                    tuple(
                        sorted(
                            (
                                component["signature"]
                                for component in _epistemic_components(before)
                            )
                        )
                    )
                    == current_objects
                )
                prior = (
                    _episodic_effect(index - 1)["effect"]
                    if index > 1
                    else "unknown"
                )
                if full_match and phase_match:
                    candidates["K4_full_phase_action"].append(item)
                if interior_match and phase_match:
                    candidates["K3_interior_phase_action"].append(item)
                if interior_match:
                    candidates["K2_interior_action"].append(item)
                if object_match:
                    candidates["K1_object_signature_action"].append(item)
                if prior == previous_effect:
                    candidates["K0_recent_effect_action"].append(item)
                candidates["Kminus1_action"].append(item)
            thresholds = {
                "K4_full_phase_action": 1,
                "K3_interior_phase_action": 1,
                "K2_interior_action": 1,
                "K1_object_signature_action": 2,
                "K0_recent_effect_action": 3,
                "Kminus1_action": 5,
            }
            levels = []
            selected = None
            for key, threshold in thresholds.items():
                items = candidates[key]
                if not items:
                    continue
                effects = _epistemic_effect_summary(items)
                effective = sum(item["gameplay_changed"] for item in items)
                entry = {
                    "level": key,
                    "support": len(items),
                    "required_support": threshold,
                    "effects": effects,
                    "effective": effective,
                    "effective_rate": round(effective / len(items), 3),
                    "evidence": [
                        item["evidence_id"] for item in items[-8:]
                    ],
                    "supported": len(items) >= threshold,
                }
                levels.append(entry)
                if selected is None and entry["supported"]:
                    selected = entry
            return {
                "enabled": True,
                "action": signature,
                "phase_mod": phase_mod,
                "selected": selected,
                "levels": levels,
                "claim_boundary": (
                    "A lookup supports a forecast; it is not a permanent rule "
                    "and must be invalidated by live contradictions."
                ),
            }


        def route_table(window=32):
            if not _epistemic_feature("ARC3_EPISTEMIC_ROUTING", True):
                return {"enabled": False, "reason": "disabled_by_config"}
            entries = _episodic_entries()
            window = max(4, min(64, int(window)))
            start = max(1, len(entries) - window + 1)
            recent = [
                _episodic_effect(index)
                for index in range(start, len(entries) + 1)
            ]
            control = sum(
                _epistemic_action(item["action"])
                in {"UP", "DOWN", "LEFT", "RIGHT", "SPACE", "INTERACT"}
                for item in recent
            )
            click = sum(
                _epistemic_action(item["action"]) == "MOUSE"
                for item in recent
            )
            effects = _epistemic_effect_summary(recent)
            effective = sum(
                item["gameplay_changed"] for item in recent
            )
            noops = effects.get("noop", 0)
            hud = effects.get("hud_only", 0)
            global_changes = effects.get("shape_change", 0)
            if click > control and click:
                primary = "component_pointer"
                secondary = "short_effect_history"
            elif control > click and control:
                primary = "control_object_relative"
                secondary = "short_effect_history"
            elif global_changes:
                primary = "global_patch_or_row_column"
                secondary = "changed_region"
            elif hud > noops and hud:
                primary = "hud_suppressed_gameplay"
                secondary = "short_temporal_difference"
            elif noops:
                primary = "exact_state_action_backoff"
                secondary = "untried_operator_probe"
            else:
                primary = "uniform_explore"
                secondary = "evidence_retrieval"
            support = max(control, click, global_changes, noops, hud)
            confidence = (
                "none"
                if not recent
                else "low"
                if support < 3
                else "medium"
                if support / max(1, len(recent)) < 0.6
                else "high"
            )
            return {
                "enabled": True,
                "primary_route": primary,
                "secondary_route": secondary,
                "fallback_route": "uniform_explore",
                "confidence": confidence,
                "window": len(recent),
                "support": support,
                "counts": {
                    "control": control,
                    "click": click,
                    "effective": effective,
                    "noop": noops,
                    "hud_only": hud,
                    "shape_change": global_changes,
                },
                "claim_boundary": (
                    "Observable deterministic route prior only; it may guide "
                    "attention and candidate generation but cannot veto actions."
                ),
            }


        def retrieve_similar_objects(
            color=None,
            area_min=None,
            area_max=None,
            action=None,
            effect=None,
            limit=12,
        ):
            if not _epistemic_feature("ARC3_EPISTEMIC_ROUTING", True):
                return {"enabled": False, "reason": "disabled_by_config"}
            color = None if color is None else int(color)
            area_min = 0 if area_min is None else max(0, int(area_min))
            area_max = (
                10_000_000
                if area_max is None
                else max(area_min, int(area_max))
            )
            action_text = (
                _epistemic_action(action) if action is not None else None
            )
            effect_text = (
                str(effect).strip().lower() if effect is not None else None
            )
            limit = max(1, min(50, int(limit)))
            grouped = {}
            for index in range(1, len(_episodic_entries()) + 1):
                before, _after, item = _epistemic_transition(index)
                if action_text and _epistemic_action(item["action"]) != action_text:
                    continue
                if effect_text and item["effect"] != effect_text:
                    continue
                for component in _epistemic_components(before):
                    if color is not None and component["color"] != color:
                        continue
                    if not area_min <= component["area"] <= area_max:
                        continue
                    key = component["signature"]
                    entry = grouped.setdefault(
                        key,
                        {
                            "signature": key,
                            "color": component["color"],
                            "area": component["area"],
                            "support": 0,
                            "effects": {},
                            "evidence": [],
                        },
                    )
                    entry["support"] += 1
                    entry["effects"][item["effect"]] = (
                        entry["effects"].get(item["effect"], 0) + 1
                    )
                    if (
                        item["evidence_id"] not in entry["evidence"]
                        and len(entry["evidence"]) < 8
                    ):
                        entry["evidence"].append(item["evidence_id"])
            ranked = sorted(
                grouped.values(),
                key=lambda item: (
                    -item["support"],
                    item["area"],
                    item["color"],
                    item["signature"],
                ),
            )[:limit]
            return {
                "enabled": True,
                "query": {
                    "color": color,
                    "area_min": area_min,
                    "area_max": area_max,
                    "action": action_text,
                    "effect": effect_text,
                },
                "objects": ranked,
                "claim_boundary": (
                    "Object matches are bounded historical evidence; transfer "
                    "to the current state still requires live verification."
                ),
            }


        def forecast_effect(action_name, ref=None):
            lookup = hierarchical_lookup(action_name, ref=ref)
            selected = lookup.get("selected")
            if not selected:
                return {
                    "action": _epistemic_action(action_name),
                    "forecast": "uncertain",
                    "reason": "no_supported_lookup",
                }
            effects = selected["effects"]
            effect = max(effects, key=effects.get)
            return {
                "action": _epistemic_action(action_name),
                "forecast": effect,
                "support": selected["support"],
                "effective_rate": selected["effective_rate"],
                "evidence": selected["evidence"],
                "lookup_level": selected["level"],
                "uncertain": len(effects) > 1,
            }


        def counterfactual_effect_scores(limit=5):
            if not _epistemic_feature("ARC3_EPISTEMIC_EFFECT_MODEL", True):
                return {"enabled": False, "reason": "disabled_by_config"}
            grid, _frame = _episodic_grid_at()
            entries = _episodic_entries()
            recent_ids = [
                _EPISTEMIC_ENGINE_TO_MODEL.get(
                    str(item.action or "").strip().upper(),
                    str(item.action or "").strip().upper(),
                )
                for item in entries[-16:]
            ]
            recent_action_ids = [
                {
                    "UP": 1,
                    "DOWN": 2,
                    "LEFT": 3,
                    "RIGHT": 4,
                    "INTERACT": 5,
                }.get(value)
                for value in recent_ids
            ]
            recent_action_ids = [
                value for value in recent_action_ids if value is not None
            ]
            legal = []
            for value in runtime_globals.get("valid_actions", []):
                action = _epistemic_action(value)
                action_id = {
                    "UP": 1,
                    "DOWN": 2,
                    "LEFT": 3,
                    "RIGHT": 4,
                    "INTERACT": 5,
                }.get(action)
                if action_id is not None:
                    legal.append((action, action_id))
            results = []
            for action, action_id in legal:
                probability = _counterfactual_probability(
                    _counterfactual_features(
                        grid,
                        action_id,
                        recent_action_ids,
                    )
                )
                results.append(
                    {
                        "action": action,
                        "effective_probability": round(probability, 4),
                        "recent_count": recent_action_ids.count(action_id),
                    }
                )
            results.sort(
                key=lambda item: (
                    -item["effective_probability"],
                    item["recent_count"],
                    item["action"],
                )
            )
            return {
                "enabled": True,
                "model": "official_public_counterfactual_logistic_v1",
                "training_records": 2259,
                "scores": results[: max(1, min(5, int(limit)))],
                "claim_boundary": (
                    "Estimates immediate gameplay change only. It does not "
                    "rank goal progress and must remain a candidate-safety "
                    "prior, never an autonomous policy."
                ),
            }


        def candidate_actions(limit=5):
            if not _epistemic_feature("ARC3_EPISTEMIC_CANDIDATES", True):
                return {"enabled": False, "reason": "disabled_by_config"}
            limit = max(2, min(8, int(limit)))
            roles = object_roles()
            effect_scores = {
                item["action"]: item["effective_probability"]
                for item in (
                    counterfactual_effect_scores(limit=5).get("scores", [])
                )
            }
            click_scores = {
                (item["row"], item["col"]): item["effective_probability"]
                for item in (
                    counterfactual_click_scores(limit=10).get("scores", [])
                )
            }
            legal = [
                _epistemic_action(value)
                for value in runtime_globals.get("valid_actions", [])
            ]
            legal = [item for item in dict.fromkeys(legal) if item]
            candidates = []
            for action in legal:
                if action == "MOUSE":
                    for item in roles.get("roles", []):
                        if item["role"] not in {
                            "target_or_interactive_candidate",
                            "movable_object_candidate",
                            "object_candidate",
                        }:
                            continue
                        candidates.append(
                            {
                                "action": "MOUSE",
                                "row": item["center"][0],
                                "col": item["center"][1],
                                "object_id": item["object_id"],
                                "role": item["role"],
                                "confidence": item["confidence"],
                                "effective_probability": click_scores.get(
                                    tuple(item["center"])
                                ),
                                "reason": "role_ranked_click_target",
                            }
                        )
                elif action in {"UP", "DOWN", "LEFT", "RIGHT", "INTERACT", "SPACE"}:
                    forecast = forecast_effect(action)
                    candidates.append(
                        {
                            "action": action,
                            "forecast": forecast.get("forecast"),
                            "lookup_support": forecast.get("support", 0),
                            "effective_probability": effect_scores.get(action),
                            "object_id": roles.get("active_object_hypothesis"),
                            "reason": "legal_operator_with_effect_lookup",
                        }
                    )
            candidates.sort(
                key=lambda item: (
                    item.get("reason") != "legal_operator_with_effect_lookup",
                    item.get("forecast") not in {
                        "gameplay_change",
                        "level_completed",
                        "shape_change",
                    },
                    -int(item.get("lookup_support") or 0),
                    -float(item.get("effective_probability") or 0.0),
                    -float(item.get("confidence") or 0),
                    item["action"],
                    int(item.get("row") or 0),
                    int(item.get("col") or 0),
                )
            )
            return {
                "enabled": True,
                "legal_actions": legal,
                "candidates": candidates[:limit],
                "claim_boundary": (
                    "Candidate generation is advisory; execute at most one "
                    "environment action after checking current legality."
                ),
            }


        def supervisor_status(window=16):
            if not _epistemic_feature("ARC3_EPISTEMIC_SUPERVISOR", True):
                return {"enabled": False, "reason": "disabled_by_config"}
            entries = _episodic_entries()
            current, _frame = _episodic_grid_at()
            window = max(4, min(64, int(window)))
            start = max(1, len(entries) - window + 1)
            recent = [
                _episodic_effect(index)
                for index in range(start, len(entries) + 1)
            ]
            effects = _epistemic_effect_summary(recent)
            actions = [item["action"] for item in recent]
            unique_actions = len(set(actions))
            effective = sum(item["gameplay_changed"] for item in recent)
            effective_rate = effective / max(1, len(recent))
            noops = effects.get("noop", 0)
            hud = effects.get("hud_only", 0)
            repeat_streak = 0
            if actions:
                repeat_streak = 1
                for value in reversed(actions[:-1]):
                    if value != actions[-1]:
                        break
                    repeat_streak += 1
            last_result = runtime_globals.get("last_action_result") or {}
            try:
                remaining = float(last_result.get("time_remaining_seconds"))
            except (TypeError, ValueError):
                remaining = None
            if not entries:
                phase = "BOOTSTRAP"
            elif remaining is not None and remaining <= 300:
                phase = "FINALIZE"
            elif (noops + hud >= 3 and effective_rate < 0.25) or repeat_streak >= 4:
                phase = "RECOVER"
            elif effective_rate >= 0.55:
                phase = "EXPLOIT"
            else:
                phase = "EXPLORE"
            flags = []
            if repeat_streak >= 4:
                flags.append("repeated_action_streak")
            if len(recent) >= 4 and unique_actions <= 2 and effective_rate < 0.25:
                flags.append("exploration_collapsed")
            if noops + hud >= max(3, len(recent) // 2):
                flags.append("unproductive_dominant")
            frontier = frontier_graph(max_depth=4)
            if frontier.get("frontier_exhausted"):
                flags.append("observed_frontier_exhausted")
            if phase == "FINALIZE":
                recommendation = "protect_current_plan_and_avoid_new_branches"
            elif phase == "RECOVER":
                recommendation = "switch_operator_or_run_one_discriminating_probe"
            elif "observed_frontier_exhausted" in flags:
                recommendation = "reconsider_goal_then_replan"
            elif phase == "EXPLOIT":
                recommendation = "continue_only_while_prediction_and_effect_agree"
            else:
                recommendation = "one_step_explore_then_forecast"
            return {
                "enabled": True,
                "phase": phase,
                "recommendation": recommendation,
                "flags": flags,
                "window": len(recent),
                "effects": effects,
                "effective_rate": round(effective_rate, 3),
                "unique_actions": unique_actions,
                "repeat_streak": repeat_streak,
                "time_remaining_seconds": remaining,
                "frontier_untested_actions": frontier.get(
                    "untested_legal_actions",
                    [],
                ),
                "claim_boundary": (
                    "Advisory only. Do not reset or stop solely from this phase."
                ),
            }


        def validate_world_model(
            model_fn,
            start=1,
            stop_on_mismatch=False,
            mismatch_limit=20,
        ):
            if not _epistemic_feature("ARC3_EPISTEMIC_WORLD_MODEL", True):
                return {"enabled": False, "reason": "disabled_by_config"}
            if not callable(model_fn):
                raise TypeError("model_fn must be callable")
            entries = _episodic_entries()
            start = max(1, int(start))
            mismatch_limit = max(1, min(100, int(mismatch_limit)))
            supported = 0
            exact = 0
            mismatches = []
            fields = (
                "effect",
                "bbox",
                "level_completed",
                "gameplay_changed",
            )
            for index in range(start, len(entries) + 1):
                before, after, actual = _epistemic_transition(index)
                if not before:
                    continue
                expected = model_fn(
                    [list(row) for row in before],
                    _epistemic_action(actual.get("action")),
                    int(actual.get("level_before") or 1),
                )
                if expected is None:
                    continue
                if isinstance(expected, str):
                    expected = {"effect": expected}
                if not isinstance(expected, dict):
                    raise TypeError(
                        "model_fn must return None, a dict, or an effect string"
                    )
                supported += 1
                differences = {}
                for field in fields:
                    if field not in expected:
                        continue
                    if expected[field] != actual[field]:
                        differences[field] = {
                            "expected": expected[field],
                            "actual": actual[field],
                        }
                if not differences:
                    exact += 1
                    continue
                if len(mismatches) < mismatch_limit:
                    mismatches.append(
                        {
                            "evidence_id": actual["evidence_id"],
                            "action": _epistemic_action(actual["action"]),
                            "differences": differences,
                        }
                    )
                if stop_on_mismatch:
                    break
            accuracy = exact / max(1, supported)
            return {
                "enabled": True,
                "supported_observations": supported,
                "exact_observations": exact,
                "accuracy": round(accuracy, 4),
                "mismatches": mismatches,
                "ready_for_planning": bool(
                    supported >= 4
                    and exact == supported
                    and not mismatches
                ),
                "claim_boundary": (
                    "Only exact replay on all supported observed transitions "
                    "permits simulator-guided planning; a mismatch is a "
                    "counterexample, not a rule to ignore."
                ),
            }


        runtime_globals["object_roles"] = object_roles
        runtime_globals["goal_hypotheses"] = goal_hypotheses
        runtime_globals["hierarchical_lookup"] = hierarchical_lookup
        runtime_globals["route_table"] = route_table
        runtime_globals["retrieve_similar_objects"] = retrieve_similar_objects
        runtime_globals["forecast_effect"] = forecast_effect
        runtime_globals["counterfactual_effect_scores"] = (
            counterfactual_effect_scores
        )
        runtime_globals["counterfactual_click_scores"] = (
            counterfactual_click_scores
        )
        runtime_globals["candidate_actions"] = candidate_actions
        runtime_globals["supervisor_status"] = supervisor_status
        runtime_globals["validate_world_model"] = validate_world_model
'''
        ).strip("\n"),
        "    ",
    ) + "\n"


def patch_sandbox_source(
    source: str,
    config: EpistemicConfig | None = None,
    click_model_payload: dict[str, Any] | None = None,
) -> str:
    marker = 'runtime_globals["frontier_graph"] = frontier_graph'
    if source.count(marker) != 1:
        raise EpistemicControllerError(
            "frontier sandbox marker must occur exactly once"
        )
    if 'runtime_globals["object_roles"]' in source:
        return source
    config = config or EpistemicConfig()
    click_model_path = Path(config.click_model_path)
    if config.click_model:
        if not click_model_path.is_file():
            click_model_path = LOCAL_CLICK_MODEL
        if click_model_payload is None and click_model_path.is_file():
            click_model_payload = json.loads(
                click_model_path.read_text(encoding="utf-8")
            )
    flags = {
        "ARC3_EPISTEMIC_ROLES": config.roles,
        "ARC3_EPISTEMIC_GOALS": config.goals,
        "ARC3_EPISTEMIC_ROUTING": config.routing,
        "ARC3_EPISTEMIC_SUPERVISOR": config.supervisor,
        "ARC3_EPISTEMIC_CANDIDATES": config.candidates,
        "ARC3_EPISTEMIC_WORLD_MODEL": config.world_model,
        "ARC3_EPISTEMIC_EFFECT_MODEL": config.effect_model,
        "ARC3_EPISTEMIC_CLICK_MODEL": config.click_model,
    }
    training_records = (
        int(click_model_payload.get("training_records") or 0)
        if isinstance(click_model_payload, dict)
        else 0
    )
    return source.replace(
        marker,
        marker
        + "\n\n"
        + " " * 4
        + "_EPISTEMIC_FEATURE_FLAGS = "
        + repr(flags)
        + "\n"
        + " " * 4
        + "_CLICK_MODEL_PATH = "
        + repr(str(click_model_path))
        + "\n"
        + " " * 4
        + "_CLICK_MODEL_RECORDS = "
        + repr(training_records)
        + "\n"
        + " " * 4
        + "_CLICK_MODEL_TREES = []\n"
        + " " * 4
        + "try:\n"
        + " " * 8
        + "with open(_CLICK_MODEL_PATH, \"r\", encoding=\"utf-8\") as _click_handle:\n"
        + " " * 12
        + "_CLICK_MODEL_TREES = json.load(_click_handle).get(\"trees\", [])\n"
        + " " * 4
        + "except Exception:\n"
        + " " * 8
        + "_CLICK_MODEL_TREES = []\n"
        + _sandbox_helper_source(),
        1,
    )


def _prompt_present(agent: Any, block: str) -> bool:
    system_prompt = getattr(agent, "_system_prompt", "")
    return isinstance(system_prompt, str) and block in system_prompt


def _install_prompt(agent: Any, block: str) -> bool:
    current = getattr(agent, "_system_prompt", None)
    if not isinstance(current, str):
        agent._epistemic_prompt_fallback = block
        return False
    if block in current:
        return False
    agent._system_prompt = current.rstrip("\n") + "\n\n" + block
    agent._epistemic_prompt_block = block
    return True


def install(
    tool_agent_cls: type,
    *,
    config: EpistemicConfig | None = None,
    strict: bool = False,
    status_path: Path | None = None,
) -> dict[str, Any]:
    """Install observable epistemic tools around an already-patched agent."""

    config = config or EpistemicConfig.from_env()
    if not config.enabled:
        return {
            "installed": False,
            "enabled": False,
            "reason": "disabled_by_config",
        }
    if not config.enabled_tools():
        return {
            "installed": False,
            "enabled": True,
            "reason": "all_features_disabled",
        }
    required = ("analyze", "_build_user_prompt", "_ensure_session")
    missing = [
        name
        for name in required
        if not callable(getattr(tool_agent_cls, name, None))
    ]
    if missing:
        reason = "missing_hooks: " + ", ".join(missing)
        if strict:
            raise EpistemicControllerError(reason)
        return {"installed": False, "enabled": True, "reason": reason}
    if getattr(tool_agent_cls, "_epistemic_controller_installed", False):
        return {
            "installed": True,
            "enabled": True,
            "reason": "already_installed",
            "config": asdict(config),
        }

    from inference.agent import python_tool_sandbox as sandbox

    click_model_payload = None
    click_model_source = None
    if config.click_model:
        click_model_path = Path(config.click_model_path)
        if not click_model_path.is_file():
            click_model_path = LOCAL_CLICK_MODEL
        if not click_model_path.is_file():
            reason = f"click model not found: {config.click_model_path}"
            if strict:
                raise EpistemicControllerError(reason)
            click_model_source = reason
        else:
            click_model_payload = json.loads(
                click_model_path.read_text(encoding="utf-8")
            )
            click_model_source = str(click_model_path)
    sandbox._SANDBOX_BOOTSTRAP = patch_sandbox_source(
        sandbox._SANDBOX_BOOTSTRAP,
        config,
        click_model_payload,
    )
    original_analyze = tool_agent_cls.analyze
    original_prompt = tool_agent_cls._build_user_prompt
    prompt = render_prompt(config)

    def analyze(self: Any, *args: Any, **kwargs: Any):
        state_path = kwargs.get("state_path")
        if state_path is None and args:
            state_path = args[0]
        try:
            if state_path is not None:
                ensure = getattr(self, "_ensure_session", None)
                if callable(ensure):
                    ensure(Path(state_path))
            _install_prompt(self, prompt)
        except Exception as exc:
            print(
                f"EPISTEMIC_PROMPT pre-install error ignored: {exc!r}",
                flush=True,
            )
        return original_analyze(self, *args, **kwargs)

    def build_user_prompt(self: Any, *args: Any, **kwargs: Any) -> str:
        value = original_prompt(self, *args, **kwargs)
        if not _prompt_present(self, prompt):
            return value + "\n\n" + prompt
        return value

    tool_agent_cls.analyze = analyze
    tool_agent_cls._build_user_prompt = build_user_prompt
    tool_agent_cls._epistemic_controller_installed = True
    tool_agent_cls._epistemic_config = config
    result = {
        "installed": True,
        "enabled": True,
        "reason": "patched",
        "config": asdict(config),
        "tools": config.enabled_tools(),
        "click_model_path": click_model_source,
        "click_model_trees": (
            len(click_model_payload.get("trees") or [])
            if isinstance(click_model_payload, dict)
            else 0
        ),
        "status_path": str(status_path) if status_path is not None else None,
        "claim_boundary": (
            "Observable-state advisory tools only; no autonomous action, reset, "
            "training, or hidden-source access."
        ),
    }
    if status_path is not None:
        Path(status_path).parent.mkdir(parents=True, exist_ok=True)
        Path(status_path).write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return result
