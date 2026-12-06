"""Build a fail-open, risk-reduced variant of the ARC3 composite candidate."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import (
    CLICK_MODEL,
    EFFECT_MODEL,
    EPISTEMIC_MODULE,
    GOAL_MODULE,
    HARNESS_PATCH,
    MEMORY_MODULE,
    NOTEBOOK_NAME,
    RUNTIME_MODULE,
    build_metadata as build_composite_metadata,
    build_notebook as build_composite_notebook,
    compress_writefile_cells,
    find_unique,
    lines,
    patched_memory_source,
    sha256,
    source,
)


ROOT = Path(__file__).resolve().parents[1]
CIRCUIT_MODULE = ROOT / "src" / "arc3_composite_circuit_breaker.py"
TOOL_RISK_MODULE = ROOT / "src" / "arc3_tool_risk_control.py"
TOOL_PERFORMANCE = ROOT / "research" / "ARC3_EPISTEMIC_PERFORMANCE.json"
TOOL_CALIBRATION_DECISION = (
    ROOT
    / "research"
    / "ARC3_TOOL_CALIBRATION_DECISION_20261025.json"
)
TOP3_SUCCESS_UCB_AUDIT = (
    ROOT / "research" / "ARC3_TOP3_SUCCESS_UCB_AUDIT.json"
)
STAGED_RETRY_AUDIT = ROOT / "research" / "ARC3_STAGED_RETRY_AUDIT.json"
STAGE0_GATE = ROOT / "src" / "arc3_nonregressive_stage0_gate.py"
STAGE0_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "composite_safe_noprog_stage0.json"
)
FULL_GATE_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "composite_nonregression_8p.json"
)
V3_CONTROL_READINESS = (
    ROOT / "research" / "ARC3_NONREGRESSIVE_V3_CONTROL_READINESS.json"
)
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_memory_composite_nonregressive"
)


def _replace_once(
    text: str,
    before: str,
    after: str,
    label: str,
) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"{label} must occur exactly once")
    return text.replace(before, after, 1)


def _replace_span_once(
    text: str,
    start: str,
    end: str,
    replacement: str,
    label: str,
) -> str:
    if text.count(start) != 1:
        raise RuntimeError(f"{label} start must occur exactly once")
    start_index = text.index(start)
    end_index = text.find(end, start_index)
    if end_index < 0 or text.count(end, start_index) != 1:
        raise RuntimeError(f"{label} end must occur exactly once")
    return text[:start_index] + replacement + text[end_index:]


def posterior_patched_memory_source() -> str:
    """Add a success-UCB ranker and Dirichlet top3 gate to solved memory."""

    text = patched_memory_source()
    text = _replace_once(
        text,
        "import os\n"
        "import re\n",
        "import math\n"
        "import os\n"
        "import re\n",
        "math import",
    )
    text = _replace_once(
        text,
        "    action_prior_min_actions: int = 30\n"
        "    max_block_chars: int = 8_000\n",
        "    action_prior_min_actions: int = 30\n"
        "    action_prior_min_top3_mass: float = 0.0\n"
        "    action_prior_evidence_actions: int = 30\n"
        "    action_prior_ranker: str = \"frequency\"\n"
        "    max_block_chars: int = 8_000\n",
        "posterior and ranker config fields",
    )
    text = _replace_once(
        text,
        "        def read_int(name: str, default: str, minimum: int) -> int:\n"
        "            try:\n"
        "                return max(minimum, int(env.get(name, default)))\n"
        "            except (TypeError, ValueError):\n"
        "                return max(minimum, int(default))\n",
        "        def read_int(name: str, default: str, minimum: int) -> int:\n"
        "            try:\n"
        "                return max(minimum, int(env.get(name, default)))\n"
        "            except (TypeError, ValueError):\n"
        "                return max(minimum, int(default))\n\n"
        "        def read_float(\n"
        "            name: str,\n"
        "            default: str,\n"
        "            minimum: float,\n"
        "            maximum: float,\n"
        "        ) -> float:\n"
        "            try:\n"
        "                value = float(env.get(name, default))\n"
        "            except (TypeError, ValueError):\n"
        "                value = float(default)\n"
        "            return min(maximum, max(minimum, value))\n",
        "posterior float reader",
    )
    text = _replace_once(
        text,
        "            action_prior_min_actions=read_int(\n"
        '                "ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS",\n'
        '                "30",\n'
        "                1,\n"
        "            ),\n",
        "            action_prior_min_actions=read_int(\n"
        '                "ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS",\n'
        '                "30",\n'
        "                1,\n"
        "            ),\n"
        "            action_prior_evidence_actions=read_int(\n"
        '                "ARC3_SLM_ACTION_PRIOR_EVIDENCE_ACTIONS",\n'
        '                "30",\n'
        "                1,\n"
        "            ),\n"
        "            action_prior_ranker=(\n"
        "                str(env.get(\n"
        '                    "ARC3_SLM_ACTION_PRIOR_RANKER",\n'
        '                    "frequency",\n'
        "                )).strip().lower()\n"
        "                if str(env.get(\n"
        '                    "ARC3_SLM_ACTION_PRIOR_RANKER",\n'
        '                    "frequency",\n'
        "                )).strip().lower()\n"
        '                in {"frequency", "bayesian_ucb"}\n'
        '                else "frequency"\n'
        "            ),\n",
        "ranker env fields",
    )
    text = _replace_once(
        text,
        "            action_prior_min_actions=read_int(\n"
        '                "ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS",\n'
        '                "30",\n'
        "                1,\n"
        "            ),\n",
        "            action_prior_min_actions=read_int(\n"
        '                "ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS",\n'
        '                "30",\n'
        "                1,\n"
        "            ),\n"
        "            action_prior_min_top3_mass=read_float(\n"
        '                "ARC3_SLM_ACTION_PRIOR_MIN_TOP3_MASS",\n'
        '                "0.0",\n'
        "                0.0,\n"
        "                1.0,\n"
        "            ),\n",
        "posterior env field",
    )
    text = _replace_once(
        text,
        "def action_prior(\n"
        "    levels: list[dict[str, Any]],\n"
        "    limit: int = 3,\n"
        "    min_actions: int = 0,\n"
        ") -> list[str]:\n",
        "def action_prior(\n"
        "    levels: list[dict[str, Any]],\n"
        "    limit: int = 3,\n"
        "    min_actions: int = 0,\n"
        "    min_top3_mass: float = 0.0,\n"
        ") -> list[str]:\n",
        "posterior action-prior signature",
    )
    text = _replace_once(
        text,
        "    if sum(counts.values()) < max(0, int(min_actions)):\n"
        "        return []\n"
        "    return ranked[: max(1, min(5, int(limit)))]\n",
        "    total = sum(counts.values())\n"
        "    if total < max(0, int(min_actions)):\n"
        "        return []\n"
        "    selected = ranked[: max(1, min(5, int(limit)))]\n"
        "    if selected and float(min_top3_mass) > 0.0:\n"
        "        universe = (\n"
        '            "UP", "DOWN", "LEFT", "RIGHT", "INTERACT",\n'
        "        )\n"
        "        alpha = 0.5\n"
        "        posterior_mass = (\n"
        "            sum(counts.get(action, 0) for action in selected)\n"
        "            + alpha * len(selected)\n"
        "        ) / (total + alpha * len(universe))\n"
        "        if posterior_mass < float(min_top3_mass):\n"
        "            return []\n"
        "    return selected\n",
        "posterior mass gate",
    )
    text = _replace_once(
        text,
        "    prior = action_prior(\n"
        "        levels,\n"
        "        config.action_prior_limit,\n"
        "        config.action_prior_min_actions,\n"
        "    )\n",
        "    prior = action_prior(\n"
        "        levels,\n"
        "        config.action_prior_limit,\n"
        "        config.action_prior_min_actions,\n"
        "        config.action_prior_min_top3_mass,\n"
        "    )\n",
        "posterior render call",
    )
    text = _replace_once(
        text,
        "            prior = action_prior(\n"
        "                levels,\n"
        "                config.action_prior_limit,\n"
        "                config.action_prior_min_actions,\n"
        "            )\n",
        "            prior = action_prior(\n"
        "                levels,\n"
        "                config.action_prior_limit,\n"
        "                config.action_prior_min_actions,\n"
        "                config.action_prior_min_top3_mass,\n"
        "            )\n",
        "posterior telemetry call",
    )
    text = _replace_once(
        text,
        "def extract_rule(text: str, level: int, max_chars: int = 600) -> str | None:\n",
        '''def _frame_grid(frame: Any) -> list[list[int]]:
    grid = getattr(frame, "grid", None)
    if not isinstance(grid, (list, tuple)):
        return []
    rows: list[list[int]] = []
    for raw_row in grid:
        if not isinstance(raw_row, (list, tuple)):
            return []
        row: list[int] = []
        for value in raw_row:
            try:
                row.append(int(value))
            except (TypeError, ValueError):
                row.append(0)
        rows.append(row)
    return rows


def frame_effect(before: Any, after: Any) -> str:
    """Classify one settled runtime transition without model judgment."""

    before_grid = _frame_grid(before)
    after_grid = _frame_grid(after)
    before_level = int(getattr(before, "level", 1) or 1)
    after_level = int(getattr(after, "level", 1) or 1)
    if after_level > before_level:
        return "level_completed"
    if (
        not before_grid
        or not after_grid
        or len(before_grid) != len(after_grid)
        or any(
            len(left) != len(right)
            for left, right in zip(before_grid, after_grid)
        )
    ):
        return "shape_change"
    changed = [
        (row, col)
        for row, (left, right) in enumerate(
            zip(before_grid, after_grid)
        )
        for col, (first, second) in enumerate(zip(left, right))
        if first != second
    ]
    if not changed:
        return "noop"
    height = len(after_grid)
    width = len(after_grid[0]) if after_grid else 0
    interior = 2
    if any(
        interior <= row < height - interior
        and interior <= col < width - interior
        for row, col in changed
    ):
        return "gameplay_change"
    return "hud_only"


def level_action_effects(
    entries: Iterable[Any],
    level: int,
) -> list[tuple[str, str]]:
    """Return the successful attempt's action/effect pairs for one level."""

    pairs: list[tuple[str, str]] = []
    previous_level: int | None = None
    previous_frame: Any = None
    for entry in entries or ():
        action = str(getattr(entry, "action", "") or "").strip()
        frame = getattr(entry, "frame", None)
        if action and previous_level == level:
            if action.upper().startswith("RESET"):
                pairs = []
            else:
                pairs.append((action, frame_effect(previous_frame, frame)))
        entry_level = getattr(frame, "level", None)
        if isinstance(entry_level, int):
            previous_level = entry_level
        if frame is not None:
            previous_frame = frame
    return pairs


def extract_rule(text: str, level: int, max_chars: int = 600) -> str | None:
''',
        "runtime effect features",
    )
    ranker_source = '''def action_prior(
    levels: list[dict[str, Any]],
    limit: int = 3,
    min_actions: int = 0,
    min_top3_mass: float = 0.0,
    ranker: str = "frequency",
) -> list[str]:
    """Rank controls by frequency or a conservative success-rate UCB."""

    aliases = {
        "ACTION1": "UP",
        "ACTION2": "DOWN",
        "ACTION3": "LEFT",
        "ACTION4": "RIGHT",
        "ACTION5": "INTERACT",
        "ACTION7": "UNDO",
        "SPACE": "INTERACT",
    }
    universe = ("UP", "DOWN", "LEFT", "RIGHT", "INTERACT")
    counts: dict[str, int] = {}
    successes: dict[str, int] = {}
    last_seen: dict[str, int] = {}
    index = 0
    for record in levels:
        pairs = record.get("prior_action_effects")
        if not pairs:
            pairs = (
                (raw, "unknown")
                for raw in (record.get("actions") or [])
            )
        for raw_action, raw_effect in pairs:
            action = " ".join(str(raw_action).split()).upper()
            action = aliases.get(action, action)
            if (
                not action
                or action in {"RESET", "UNDO", "MOUSE"}
                or action.startswith("MOUSE(")
            ):
                continue
            counts[action] = counts.get(action, 0) + 1
            if str(raw_effect) in {
                "gameplay_change",
                "level_completed",
            }:
                successes[action] = successes.get(action, 0) + 1
            last_seen[action] = index
            index += 1
    total = sum(counts.values())
    if total < max(0, int(min_actions)):
        return []
    frequent = sorted(
        counts,
        key=lambda action: (-counts[action], -last_seen[action]),
    )
    bounded_limit = max(1, min(5, int(limit)))
    frequency_top = frequent[:bounded_limit]
    if frequency_top and float(min_top3_mass) > 0.0:
        alpha = 0.5
        posterior_mass = (
            sum(counts.get(action, 0) for action in frequency_top)
            + alpha * len(frequency_top)
        ) / (total + alpha * len(universe))
        if posterior_mass < float(min_top3_mass):
            return []
    if str(ranker).strip().lower() == "frequency":
        return frequency_top

    def ucb_score(action: str) -> float:
        calls = counts.get(action, 0)
        alpha = successes.get(action, 0) + 0.5
        beta = calls - successes.get(action, 0) + 0.5
        posterior_total = alpha + beta
        mean = alpha / posterior_total
        variance = (
            alpha
            * beta
            / (
                posterior_total
                * posterior_total
                * (posterior_total + 1.0)
            )
        )
        return mean + 0.5 * math.sqrt(variance)

    return sorted(
        universe,
        key=lambda action: (
            -ucb_score(action),
            -counts.get(action, 0),
            -last_seen.get(action, -1),
            universe.index(action),
        ),
    )[:bounded_limit]


'''
    text = _replace_span_once(
        text,
        "def action_prior(\n",
        "def render_memory(\n",
        ranker_source,
        "success-UCB action prior",
    )
    text = _replace_once(
        text,
        "        config.action_prior_min_actions,\n"
        "        config.action_prior_min_top3_mass,\n"
        "    )\n",
        "        config.action_prior_min_actions,\n"
        "        config.action_prior_min_top3_mass,\n"
        "        config.action_prior_ranker,\n"
        "    )\n",
        "success-UCB render call",
    )
    text = _replace_once(
        text,
        "                config.action_prior_min_actions,\n"
        "                config.action_prior_min_top3_mass,\n"
        "            )\n",
        "                config.action_prior_min_actions,\n"
        "                config.action_prior_min_top3_mass,\n"
        "                config.action_prior_ranker,\n"
        "            )\n",
        "success-UCB telemetry call",
    )
    text = _replace_once(
        text,
        "def _trim_record(record: dict[str, Any], config: MemoryConfig) -> None:\n"
        "    stored = list(record.get(\"actions\") or [])\n"
        "    record[\"actions\"] = (\n"
        "        stored[-config.max_actions:]\n"
        "        if config.max_actions\n"
        "        else []\n"
        "    )\n",
        "def _trim_record(record: dict[str, Any], config: MemoryConfig) -> None:\n"
        "    stored = list(record.get(\"actions\") or [])\n"
        "    record[\"actions\"] = (\n"
        "        stored[-config.max_actions:]\n"
        "        if config.max_actions\n"
        "        else []\n"
        "    )\n"
        "    prior_pairs = list(record.get(\"prior_action_effects\") or [])\n"
        "    record[\"prior_action_effects\"] = (\n"
        "        prior_pairs[-config.action_prior_evidence_actions:]\n"
        "        if config.action_prior_evidence_actions\n"
        "        else []\n"
        "    )\n",
        "UCB evidence trimming",
    )
    text = _replace_once(
        text,
        "        for level in missing:\n"
        "            actions = level_actions(entries, level)\n"
        "            record = {\n"
        "                \"level\": level,\n"
        "                \"n_actions\": len(actions),\n"
        "                \"actions\": (\n"
        "                    actions[-config.max_actions:]\n"
        "                    if config.max_actions\n"
        "                    else []\n"
        "                ),\n",
        "        for level in missing:\n"
        "            prior_pairs = level_action_effects(entries, level)\n"
        "            actions = [action for action, _effect in prior_pairs]\n"
        "            record = {\n"
        "                \"level\": level,\n"
        "                \"n_actions\": len(actions),\n"
        "                \"actions\": (\n"
        "                    actions[-config.max_actions:]\n"
        "                    if config.max_actions\n"
        "                    else []\n"
        "                ),\n"
        "                \"prior_action_effects\": (\n"
        "                    prior_pairs[\n"
        "                        -config.action_prior_evidence_actions:\n"
        "                    ]\n"
        "                    if config.action_prior_evidence_actions\n"
        "                    else []\n"
        "                ),\n",
        "UCB evidence capture",
    )
    text = _replace_once(
        text,
        "                    \"SOLVED_LEVEL_MEMORY action_prior active \"\n"
        "                    f\"candidates={prior}\",\n",
        "                    \"SOLVED_LEVEL_MEMORY action_prior active \"\n"
        "                    f\"ranker={config.action_prior_ranker} \"\n"
        "                    f\"candidates={prior}\",\n",
        "UCB telemetry label",
    )
    return text


def beta_patched_runtime_source() -> str:
    """Require repeated failures and conservative Beta-Bernoulli evidence."""

    text = RUNTIME_MODULE.read_text(encoding="utf-8")
    text = _replace_once(
        text,
        "    phase_failure_history: int = 3\n"
        "    phase_failure_max_keys: int = 128\n",
        "    phase_failure_history: int = 3\n"
        "    phase_failure_min_support: int = 1\n"
        "    phase_failure_max_success_probability: float = 1.0\n"
        "    phase_failure_max_keys: int = 128\n",
        "beta guard config fields",
    )
    text = _replace_once(
        text,
        "            phase_failure_history=_as_int(\n"
        '                env.get("ARC3_PHASE_FAILURE_HISTORY"),\n'
        "                3,\n"
        "                1,\n"
        "            ),\n",
        "            phase_failure_history=_as_int(\n"
        '                env.get("ARC3_PHASE_FAILURE_HISTORY"),\n'
        "                3,\n"
        "                1,\n"
        "            ),\n"
        "            phase_failure_min_support=_as_int(\n"
        '                env.get("ARC3_PHASE_FAILURE_MIN_SUPPORT"),\n'
        "                1,\n"
        "                1,\n"
        "            ),\n"
        "            phase_failure_max_success_probability=min(\n"
        "                1.0,\n"
        "                _as_float(\n"
        '                    env.get(\n'
        '                        "ARC3_PHASE_FAILURE_MAX_SUCCESS_PROBABILITY"\n'
        "                    ),\n"
        "                    1.0,\n"
        "                    0.0,\n"
        "                ),\n"
        "            ),\n",
        "beta guard env fields",
    )
    text = _replace_once(
        text,
        "    phase_failure_records: int = 0\n"
        "    phase_failure_blocks: int = 0\n",
        "    phase_failure_records: int = 0\n"
        "    phase_failure_insufficient_support: int = 0\n"
        "    phase_failure_posterior_abstentions: int = 0\n"
        "    phase_failure_blocks: int = 0\n",
        "beta guard metrics",
    )
    text = _replace_once(
        text,
        "                if self.config.phase_failure_hints:\n"
        "                    if key in self.phase_successes:\n"
        "                        self.phase_successes[key] += 1\n"
        "                    else:\n"
        "                        self.phase_successes[key] = 1\n"
        "                    self.phase_successes.move_to_end(key)\n"
        "                    while (\n"
        "                        len(self.phase_successes)\n"
        "                        > self.config.phase_failure_max_keys\n"
        "                    ):\n"
        "                        self.phase_successes.popitem(last=False)\n",
        "                if key in self.phase_successes:\n"
        "                    self.phase_successes[key] += 1\n"
        "                else:\n"
        "                    self.phase_successes[key] = 1\n"
        "                self.phase_successes.move_to_end(key)\n"
        "                while (\n"
        "                    len(self.phase_successes)\n"
        "                    > self.config.phase_failure_max_keys\n"
        "                ):\n"
        "                    self.phase_successes.popitem(last=False)\n",
        "beta success tracking",
    )
    text = _replace_once(
        text,
        "        key = self._phase_key(grid, signature)\n"
        "        if key not in self.phase_failures:\n"
        "            self.phase_override_key = None\n"
        "            self.pending_phase_key = key\n"
        "            return False, \"\"\n",
        "        key = self._phase_key(grid, signature)\n"
        "        failure_count = int(self.phase_failures.get(key, 0))\n"
        "        if failure_count < self.config.phase_failure_min_support:\n"
        "            if failure_count:\n"
        "                self.metrics.phase_failure_insufficient_support += 1\n"
        "            self.phase_override_key = None\n"
        "            self.pending_phase_key = key\n"
        "            return False, \"\"\n"
        "        success_count = int(self.phase_successes.get(key, 0))\n"
        "        posterior_success = (\n"
        "            success_count + 0.5\n"
        "        ) / (success_count + failure_count + 1.0)\n"
        "        if (\n"
        "            posterior_success\n"
        "            > self.config.phase_failure_max_success_probability\n"
        "        ):\n"
        "            self.metrics.phase_failure_posterior_abstentions += 1\n"
        "            self.phase_override_key = None\n"
        "            self.pending_phase_key = key\n"
        "            return False, \"\"\n",
        "beta guard gate",
    )
    return text


def calibrated_tool_limits() -> dict[str, float]:
    if TOOL_CALIBRATION_DECISION.is_file():
        decision = json.loads(
            TOOL_CALIBRATION_DECISION.read_text(encoding="utf-8")
        )
        if decision.get("fallback_validation_passed") is True:
            return {
                str(name): float(detail["selected_threshold_seconds"])
                for name, detail in (decision.get("tools") or {}).items()
            }
    payload = json.loads(TOOL_PERFORMANCE.read_text(encoding="utf-8"))
    limits = {}
    for name, detail in (payload.get("calls") or {}).items():
        elapsed = float(detail.get("elapsed_seconds") or 0.0)
        limits[str(name)] = round(
            min(20.0, max(5.0, 4.0 * elapsed)),
            3,
        )
    return limits


def tool_calibration_summary() -> dict[str, Any]:
    if not TOOL_CALIBRATION_DECISION.is_file():
        return {
            "raw_strict_conformal_passed": None,
            "selected_multiplier": None,
            "minimum_floor_seconds": None,
            "combined_validation_passed": False,
        }
    decision = json.loads(
        TOOL_CALIBRATION_DECISION.read_text(encoding="utf-8")
    )
    return {
        "raw_strict_conformal_passed": bool(
            decision.get("strict_conformal_passed")
        ),
        "selected_multiplier": decision.get("fallback_multiplier"),
        "minimum_floor_seconds": decision.get("fallback_min_seconds"),
        "combined_validation_passed": bool(
            decision.get("fallback_validation_passed")
        ),
        "five_second_floor_conformal": bool(
            (decision.get("decision") or {}).get(
                "use_five_second_floor_conformal"
            )
        ),
    }


def profile_activation() -> str:
    return r'''# Select a fail-open behavior profile before installing optional layers.
import json as _profile_json
import os as _profile_os
from pathlib import Path as _ProfilePath

_PROFILE = (
    _profile_os.environ.get("ARC3_COMPOSITE_PROFILE", "safe")
    .strip()
    .lower()
)
if _PROFILE not in {"v3", "safe", "merged", "full"}:
    print(
        f"ARC3_COMPOSITE_PROFILE={_PROFILE!r} unknown; using safe",
        flush=True,
    )
    _PROFILE = "safe"

if _PROFILE == "v3":
    _PROFILE_SETTINGS = {
        "ARC3_SOLVED_LEVEL_MEMORY": "1",
        "ARC3_SLM_ACTION_PRIOR": "0",
        "ARC3_SLM_ACTION_PRIOR_MIN_TOP3_MASS": "0.0",
        "ARC3_SLM_ACTION_PRIOR_EVIDENCE_ACTIONS": "30",
        "ARC3_SLM_ACTION_PRIOR_RANKER": "frequency",
        "ARC3_SLM_MAX_ACTIONS": "30",
        "ARC3_SLM_REASONING_CHARS": "900",
        "ARC3_HYPOTHESIS_PROBE": "0",
        "ARC3_HP_CONTEXT_DRAIN": "0",
        "ARC3_HP_LEVEL1_RETRY_ACTIONS": "140",
        "ARC3_HP_LEVEL1_RETRY_STAGED": "0",
        "ARC3_HP_LEVEL1_RETRY_EARLY_ACTIONS": "120",
        "ARC3_HP_LEVEL1_RETRY_STAGNATION_THRESHOLD": "0.25",
        "ARC3_HP_LEVEL1_RETRY_STAGNATION_WINDOW": "20",
        "EXPOSE_RESET": "0",
        "ARC3_PREDICTION_GATE": "0",
        "ARC3_EPISODIC_MEMORY": "0",
        "ARC3_RUNTIME_POSTPROCESS": "0",
        "ARC3_PHASE_FAILURE_GUARD": "0",
        "ARC3_PHASE_FAILURE_MIN_SUPPORT": "1",
        "ARC3_PHASE_FAILURE_MAX_SUCCESS_PROBABILITY": "1.0",
        "ARC3_TOOL_RISK_CONTROL": "0",
        "ARC3_TOOL_RISK_DRIFT_FRACTION": "0.8",
        "ARC3_TOOL_RISK_DRIFT_MIN_CALLS": "5",
        "ARC3_TOOL_RISK_DRIFT_COOLDOWN_SECONDS": "120",
        "ARC3_TOOL_RISK_DRIFT_MAX_COOLDOWN_SECONDS": "600",
        "ARC3_EPISTEMIC_CONTROLLER": "0",
        "ARC3_GOAL_PREDICATE_VERIFIER": "0",
        "ARC3_EPISTEMIC_EFFECT_MODEL": "0",
        "ARC3_EPISTEMIC_CLICK_MODEL": "0",
    }
elif _PROFILE == "full":
    _PROFILE_SETTINGS = {
        "ARC3_SOLVED_LEVEL_MEMORY": "1",
        "ARC3_SLM_ACTION_PRIOR": "1",
        "ARC3_SLM_ACTION_PRIOR_MIN_TOP3_MASS": "0.0",
        "ARC3_SLM_ACTION_PRIOR_EVIDENCE_ACTIONS": "30",
        "ARC3_SLM_ACTION_PRIOR_RANKER": "frequency",
        "ARC3_SLM_MAX_ACTIONS": "30",
        "ARC3_SLM_REASONING_CHARS": "900",
        "ARC3_HYPOTHESIS_PROBE": "1",
        "EXPOSE_RESET": "1",
        "ARC3_HP_CONTEXT_DRAIN": "1",
        "ARC3_HP_EARLY_FORK": "1",
        "ARC3_HP_LEVEL1_RETRY": "1",
        "ARC3_HP_LEVEL1_RETRY_ACTIONS": "140",
        "ARC3_HP_LEVEL1_RETRY_STAGED": "0",
        "ARC3_HP_LEVEL1_RETRY_EARLY_ACTIONS": "120",
        "ARC3_HP_LEVEL1_RETRY_STAGNATION_THRESHOLD": "0.25",
        "ARC3_HP_LEVEL1_RETRY_STAGNATION_WINDOW": "20",
        "ARC3_PREDICTION_GATE": "1",
        "ARC3_EPISODIC_MEMORY": "1",
        "ARC3_RUNTIME_POSTPROCESS": "1",
        "ARC3_PHASE_FAILURE_GUARD": "1",
        "ARC3_PHASE_FAILURE_MIN_SUPPORT": "1",
        "ARC3_PHASE_FAILURE_MAX_SUCCESS_PROBABILITY": "1.0",
        "ARC3_TOOL_RISK_CONTROL": "1",
        "ARC3_TOOL_RISK_DRIFT_FRACTION": "0.8",
        "ARC3_TOOL_RISK_DRIFT_MIN_CALLS": "5",
        "ARC3_TOOL_RISK_DRIFT_COOLDOWN_SECONDS": "120",
        "ARC3_TOOL_RISK_DRIFT_MAX_COOLDOWN_SECONDS": "600",
        "ARC3_PHASE_FAILURE_HINTS": "0",
        "ARC3_EPISTEMIC_CONTROLLER": "1",
        "ARC3_GOAL_PREDICATE_VERIFIER": "1",
        "ARC3_EPISTEMIC_EFFECT_MODEL": "0",
        "ARC3_EPISTEMIC_CLICK_MODEL": "0",
    }
elif _PROFILE == "merged":
    _PROFILE_SETTINGS = {
        "ARC3_SOLVED_LEVEL_MEMORY": "1",
        "ARC3_SLM_ACTION_PRIOR": "1",
        "ARC3_SLM_ACTION_PRIOR_MIN_TOP3_MASS": "0.8",
        "ARC3_SLM_ACTION_PRIOR_EVIDENCE_ACTIONS": "30",
        "ARC3_SLM_ACTION_PRIOR_RANKER": "bayesian_ucb",
        "ARC3_SLM_MAX_ACTIONS": "30",
        "ARC3_SLM_REASONING_CHARS": "900",
        "ARC3_HYPOTHESIS_PROBE": "1",
        "EXPOSE_RESET": "1",
        "ARC3_HP_CONTEXT_DRAIN": "1",
        "ARC3_HP_EARLY_FORK": "1",
        "ARC3_HP_LEVEL1_RETRY": "1",
        "ARC3_HP_LEVEL1_RETRY_ACTIONS": "170",
        "ARC3_HP_LEVEL1_RETRY_STAGED": "1",
        "ARC3_HP_LEVEL1_RETRY_EARLY_ACTIONS": "120",
        "ARC3_HP_LEVEL1_RETRY_STAGNATION_THRESHOLD": "0.25",
        "ARC3_HP_LEVEL1_RETRY_STAGNATION_WINDOW": "20",
        "ARC3_PREDICTION_GATE": "1",
        "ARC3_EPISODIC_MEMORY": "1",
        "ARC3_RUNTIME_POSTPROCESS": "1",
        "ARC3_PHASE_FAILURE_GUARD": "1",
        "ARC3_PHASE_FAILURE_MIN_SUPPORT": "2",
        "ARC3_PHASE_FAILURE_MAX_SUCCESS_PROBABILITY": "0.2",
        "ARC3_TOOL_RISK_CONTROL": "1",
        "ARC3_TOOL_RISK_DRIFT_FRACTION": "0.8",
        "ARC3_TOOL_RISK_DRIFT_MIN_CALLS": "5",
        "ARC3_TOOL_RISK_DRIFT_COOLDOWN_SECONDS": "120",
        "ARC3_TOOL_RISK_DRIFT_MAX_COOLDOWN_SECONDS": "600",
        "ARC3_PHASE_FAILURE_HINTS": "0",
        "ARC3_EPISTEMIC_CONTROLLER": "1",
        "ARC3_EPISTEMIC_ROLES": "1",
        "ARC3_EPISTEMIC_GOALS": "1",
        "ARC3_EPISTEMIC_ROUTING": "1",
        "ARC3_EPISTEMIC_SUPERVISOR": "1",
        "ARC3_EPISTEMIC_CANDIDATES": "1",
        "ARC3_EPISTEMIC_WORLD_MODEL": "1",
        "ARC3_GOAL_PREDICATE_VERIFIER": "1",
        "ARC3_EPISTEMIC_EFFECT_MODEL": "0",
        "ARC3_EPISTEMIC_CLICK_MODEL": "0",
    }
else:
    _PROFILE_SETTINGS = {
        "ARC3_SOLVED_LEVEL_MEMORY": "1",
        "ARC3_SLM_ACTION_PRIOR": "1",
        "ARC3_SLM_ACTION_PRIOR_MIN_TOP3_MASS": "0.8",
        "ARC3_SLM_ACTION_PRIOR_EVIDENCE_ACTIONS": "30",
        "ARC3_SLM_ACTION_PRIOR_RANKER": "bayesian_ucb",
        "ARC3_SLM_MAX_ACTIONS": "0",
        "ARC3_SLM_REASONING_CHARS": "0",
        "ARC3_HYPOTHESIS_PROBE": "1",
        "EXPOSE_RESET": "1",
        "ARC3_HP_CONTEXT_DRAIN": "0",
        "ARC3_HP_EARLY_FORK": "0",
        "ARC3_HP_NO_PROGRESS_ACTIONS": "1000000000",
        "ARC3_HP_REPEAT_ACTIONS": "0",
        "ARC3_HP_LEVEL1_RETRY": "1",
        "ARC3_HP_LEVEL1_RETRY_ACTIONS": "170",
        "ARC3_HP_LEVEL1_RETRY_STAGED": "1",
        "ARC3_HP_LEVEL1_RETRY_EARLY_ACTIONS": "120",
        "ARC3_HP_LEVEL1_RETRY_STAGNATION_THRESHOLD": "0.25",
        "ARC3_HP_LEVEL1_RETRY_STAGNATION_WINDOW": "20",
        "ARC3_PREDICTION_GATE": "0",
        "ARC3_EPISODIC_MEMORY": "0",
        "ARC3_RUNTIME_POSTPROCESS": "1",
        "ARC3_PHASE_FAILURE_GUARD": "1",
        "ARC3_PHASE_FAILURE_MIN_SUPPORT": "2",
        "ARC3_PHASE_FAILURE_MAX_SUCCESS_PROBABILITY": "0.2",
        "ARC3_TOOL_RISK_CONTROL": "1",
        "ARC3_TOOL_RISK_DRIFT_FRACTION": "0.8",
        "ARC3_TOOL_RISK_DRIFT_MIN_CALLS": "5",
        "ARC3_TOOL_RISK_DRIFT_COOLDOWN_SECONDS": "120",
        "ARC3_TOOL_RISK_DRIFT_MAX_COOLDOWN_SECONDS": "600",
        "ARC3_PHASE_FAILURE_HINTS": "0",
        "ARC3_EPISTEMIC_CONTROLLER": "0",
        "ARC3_GOAL_PREDICATE_VERIFIER": "0",
        "ARC3_EPISTEMIC_EFFECT_MODEL": "0",
        "ARC3_EPISTEMIC_CLICK_MODEL": "0",
    }
for _profile_key, _profile_value in _PROFILE_SETTINGS.items():
    _profile_os.environ[_profile_key] = _profile_value

_PROFILE_STATUS = {
    "schema_version": 1,
    "profile": _PROFILE,
    "settings": _PROFILE_SETTINGS,
    "fallback_policy": "optional layer failures are recorded and ignored",
    "full_profile_available": True,
    "v3_profile_available": True,
    "merged_profile_available": True,
}
_ProfilePath("/kaggle/working/composite_profile_status.json").write_text(
    _profile_json.dumps(_PROFILE_STATUS, indent=2, sort_keys=True) + "\n",
    encoding="utf-8",
)
print("ARC3_COMPOSITE_PROFILE_STATUS", _PROFILE_STATUS, flush=True)
'''


def _make_activation_fail_open(
    text: str,
    *,
    strict_count: int,
    raise_block: str,
    warning_block: str,
) -> str:
    if text.count("strict=True") != strict_count:
        raise RuntimeError(
            f"expected {strict_count} strict activations, "
            f"found {text.count('strict=True')}"
        )
    text = text.replace("strict=True", "strict=False")
    return _replace_once(
        text,
        raise_block,
        warning_block,
        "optional activation raise block",
    )


def build_notebook() -> dict:
    notebook = build_composite_notebook()
    cells = copy.deepcopy(notebook["cells"])
    memory_marker = "%%writefile /kaggle/arc3_solved_level_memory.py\n"
    memory_index = find_unique(
        cells,
        lambda text: text.startswith(memory_marker),
    )
    cells[memory_index]["source"] = lines(
        memory_marker + posterior_patched_memory_source()
    )
    runtime_marker = "%%writefile /kaggle/arc3_runtime_postprocess.py\n"
    runtime_index = find_unique(
        cells,
        lambda text: text.startswith(runtime_marker),
    )
    cells[runtime_index]["source"] = lines(
        runtime_marker + beta_patched_runtime_source()
    )
    title_index = find_unique(
        cells,
        lambda text: text.startswith(
            "# ARC3 Score-First Deterministic Composite"
        ),
    )
    cells[title_index]["source"] = lines(
        "# ARC3 Nonregressive Memory Composite\n\n"
        "This candidate is derived from the score-first deterministic "
        "composite but defaults to a risk-reduced `safe` profile:\n\n"
        "- retained: rule-only solved-level memory without action transcripts "
        "or turn reasoning, frequency-gated success-UCB top3 candidate prior, "
        "staged one-shot level-1 retry, reversible runtime guards, and "
        "phase-aware failure memory;\n"
        "- disabled in safe mode: episodic evidence injection, context-drain "
        "forced-action checkpoints, generic no-progress probes, level-1 early "
        "fork, prediction grammar, epistemic tools, and the goal-predicate "
        "verifier;\n"
        "- all learned effect/click policies and recovery hints remain off.\n\n"
        "Optional activation is fail-open. `merged` adds deterministic "
        "epistemic/goal tools, prediction checks, and early fork on top of "
        "the safe controls; `full` reproduces the aggressive composite; "
        "`v3` disables every optional layer while retaining solved-level "
        "memory for matched controls.\n"
    )

    profile_index = find_unique(
        cells,
        lambda text: "SOLVED_LEVEL_MEMORY_STATUS" in text
        and "install_solved_level_memory(" in text,
    )
    cells.insert(
        profile_index,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(profile_activation()),
        },
    )
    cells.insert(
        profile_index,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(
                "%%writefile /kaggle/arc3_composite_circuit_breaker.py\n"
                + CIRCUIT_MODULE.read_text(encoding="utf-8")
            ),
        },
    )
    cells.insert(
        profile_index,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(
                "%%writefile /kaggle/arc3_tool_risk_control.py\n"
                + TOOL_RISK_MODULE.read_text(encoding="utf-8")
            ),
        },
    )
    memory_index = find_unique(
        cells,
        lambda text: "SOLVED_LEVEL_MEMORY_STATUS" in text
        and "install_solved_level_memory(" in text,
    )
    cells.insert(
        memory_index + 1,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(
                "# Capture the exact memory-v3 method set for runtime fallback.\n"
                "import sys as _cb_sys\n"
                "_cb_sys.path.insert(0, \"/kaggle\")\n"
                "import arc3_composite_circuit_breaker as _cb\n"
                "import inference.agent.tool_agent as _cb_tool_agent\n"
                "_CB_BASE_METHODS = _cb.capture_methods(_cb_tool_agent.ToolAgent)\n"
                "print(\n"
                "    \"ARC3_COMPOSITE_CAPTURED_METHODS\",\n"
                "    sorted(_CB_BASE_METHODS),\n"
                "    flush=True,\n"
                ")\n"
            ),
        },
    )

    hypothesis_index = find_unique(
        cells,
        lambda text: "HYPOTHESIS_PROBE_STATUS" in text
        and "install_hypothesis_probe(" in text,
    )
    hypothesis = _make_activation_fail_open(
        source(cells[hypothesis_index]),
        strict_count=1,
        raise_block=(
            "if _HP_CONFIG.enabled and not _HP_STATUS.get(\"installed\"):\n"
            "    raise RuntimeError(\n"
            "        f\"hypothesis probe failed to install: {_HP_STATUS}\"\n"
            "    )\n"
        ),
        warning_block=(
            "if _HP_CONFIG.enabled and not _HP_STATUS.get(\"installed\"):\n"
            "    print(\n"
            "        f\"hypothesis probe inactive; continuing: {_HP_STATUS}\",\n"
            "        flush=True,\n"
            "    )\n"
        ),
    )
    cells[hypothesis_index]["source"] = lines(hypothesis)

    frontier_index = find_unique(
        cells,
        lambda text: "ARC3_FRONTIER_CONTROLLER_STATUS" in text,
    )
    frontier = _make_activation_fail_open(
        source(cells[frontier_index]),
        strict_count=2,
        raise_block=(
            "if _PREDICTION_ENABLED and not _PREDICTION_STATUS.get(\"installed\"):\n"
            "    raise RuntimeError(f\"prediction gate failed to install: {_PREDICTION_STATUS}\")\n"
            "if _PREDICTION_ENABLED and not _PREDICTION_SELF_TEST.get(\"ok\"):\n"
            "    raise RuntimeError(f\"prediction gate self-test failed: {_PREDICTION_SELF_TEST}\")\n"
            "if _EPISODIC_ENABLED and not _EPISODIC_STATUS.get(\"installed\"):\n"
            "    raise RuntimeError(f\"episodic controller failed to install: {_EPISODIC_STATUS}\")\n"
            "if _RUNTIME_ENABLED and not _RUNTIME_STATUS.get(\"installed\"):\n"
            "    raise RuntimeError(f\"runtime postprocess failed to install: {_RUNTIME_STATUS}\")\n"
        ),
        warning_block=(
            "if _PREDICTION_ENABLED and (\n"
            "    not _PREDICTION_STATUS.get(\"installed\")\n"
            "    or not _PREDICTION_SELF_TEST.get(\"ok\")\n"
            "):\n"
            "    print(\"prediction gate inactive; continuing\", flush=True)\n"
            "if _EPISODIC_ENABLED and not _EPISODIC_STATUS.get(\"installed\"):\n"
            "    print(\"episodic controller inactive; continuing\", flush=True)\n"
            "if _RUNTIME_ENABLED and not _RUNTIME_STATUS.get(\"installed\"):\n"
            "    print(\"runtime postprocess inactive; continuing\", flush=True)\n"
        ),
    )
    frontier = _replace_once(
        frontier,
        'metrics_path=_FrontierPath("/kaggle/working/'
        'prediction_gate_metrics.json"),',
        'metrics_dir=_FrontierPath("/kaggle/working/'
        'prediction_gate_metrics"),',
        "per-game prediction metrics directory",
    )
    cells[frontier_index]["source"] = lines(frontier)

    epistemic_index = find_unique(
        cells,
        lambda text: "ARC3_EPISTEMIC_CONTROLLER_STATUS" in text,
    )
    epistemic = _make_activation_fail_open(
        source(cells[epistemic_index]),
        strict_count=1,
        raise_block=(
            "if _epistemic_enabled(\"ARC3_EPISTEMIC_CONTROLLER\") and "
            "not _EPISTEMIC_STATUS.get(\"installed\"):\n"
            "    raise RuntimeError(f\"epistemic controller failed to install: "
            "{_EPISTEMIC_STATUS}\")\n"
        ),
        warning_block=(
            "if _epistemic_enabled(\"ARC3_EPISTEMIC_CONTROLLER\") and "
            "not _EPISTEMIC_STATUS.get(\"installed\"):\n"
            "    print(\"epistemic controller inactive; continuing\", flush=True)\n"
        ),
    )
    cells[epistemic_index]["source"] = lines(epistemic)

    goal_index = find_unique(
        cells,
        lambda text: "GOAL_PREDICATE_VERIFIER_STATUS" in text,
    )
    goal = source(cells[goal_index])
    goal = _replace_once(
        goal,
        "        strict=True,",
        "        strict=False,",
        "goal verifier strict activation",
    )
    goal = _replace_once(
        goal,
        "    _GOAL_STATUS_PATH.write_text(\n"
        "        _goal_json.dumps(_GOAL_STATUS, indent=2, sort_keys=True) + \"\\n\",\n"
        "        encoding=\"utf-8\",\n"
        "    )\n"
        "    raise\n",
        "    _GOAL_STATUS_PATH.write_text(\n"
        "        _goal_json.dumps(_GOAL_STATUS, indent=2, sort_keys=True) + \"\\n\",\n"
        "        encoding=\"utf-8\",\n"
        "    )\n"
        "    print(\n"
        "        f\"goal predicate verifier inactive; continuing: {_goal_exc!r}\",\n"
        "        flush=True,\n"
        "    )\n",
        "goal verifier exception fail-open",
    )
    goal = _replace_once(
        goal,
        "if _GOAL_ENABLED and not _GOAL_STATUS.get(\"installed\"):\n"
        "    raise RuntimeError(\n"
        "        f\"goal predicate verifier failed to install: {_GOAL_STATUS}\"\n"
        "    )\n",
        "if _GOAL_ENABLED and not _GOAL_STATUS.get(\"installed\"):\n"
        "    print(\n"
        "        f\"goal predicate verifier inactive; continuing: {_GOAL_STATUS}\",\n"
        "        flush=True,\n"
        "    )\n",
        "goal verifier inactive fail-open",
    )
    cells[goal_index]["source"] = lines(goal)

    current_goal_index = find_unique(
        cells,
        lambda text: "GOAL_PREDICATE_VERIFIER_STATUS" in text,
    )
    tool_limits = calibrated_tool_limits()
    cells.insert(
        current_goal_index + 1,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(
                "# Install risk-controlled abstention for optional tools.\n"
                "import os as _risk_os\n"
                "import sys as _risk_sys\n"
                "from pathlib import Path as _RiskPath\n"
                "_risk_sys.path.insert(0, \"/kaggle\")\n"
                "import arc3_tool_risk_control as _risk\n"
                "from inference.agent import python_tool_sandbox as _risk_sandbox\n"
                "_RISK_ENABLED = _risk_os.environ.get(\n"
                "    \"ARC3_TOOL_RISK_CONTROL\", \"1\"\n"
                ").strip().lower() not in {\"0\", \"false\", \"off\", \"no\"}\n"
                f"_RISK_LIMITS = {tool_limits!r}\n"
                "_RISK_STATUS_PATH = _RiskPath(\n"
                "    \"/kaggle/working/tool_risk_control_status.json\"\n"
                ")\n"
                "if _RISK_ENABLED:\n"
                "    _RISK_STATUS = _risk.install(\n"
                "        _risk_sandbox,\n"
                "        latency_limits=_RISK_LIMITS,\n"
                "        failure_budget=float(_risk_os.environ.get(\n"
                "            \"ARC3_TOOL_RISK_FAILURE_BUDGET\", \"0.1\"\n"
                "        )),\n"
                "        minimum_calls=int(_risk_os.environ.get(\n"
                "            \"ARC3_TOOL_RISK_MIN_CALLS\", \"3\"\n"
                "        )),\n"
                "        drift_window=int(_risk_os.environ.get(\n"
                "            \"ARC3_TOOL_RISK_DRIFT_WINDOW\", \"8\"\n"
                "        )),\n"
                "        drift_fraction=float(_risk_os.environ.get(\n"
                "            \"ARC3_TOOL_RISK_DRIFT_FRACTION\", \"0.8\"\n"
                "        )),\n"
                "        drift_min_calls=int(_risk_os.environ.get(\n"
                "            \"ARC3_TOOL_RISK_DRIFT_MIN_CALLS\", \"5\"\n"
                "        )),\n"
                "        drift_cooldown_seconds=float(_risk_os.environ.get(\n"
                "            \"ARC3_TOOL_RISK_DRIFT_COOLDOWN_SECONDS\", \"120\"\n"
                "        )),\n"
                "        drift_max_cooldown_seconds=float(_risk_os.environ.get(\n"
                "            \"ARC3_TOOL_RISK_DRIFT_MAX_COOLDOWN_SECONDS\", \"600\"\n"
                "        )),\n"
                "        status_path=_RISK_STATUS_PATH,\n"
                "    )\n"
                "else:\n"
                "    _RISK_STATUS = {\n"
                "        \"installed\": False,\n"
                "        \"enabled\": False,\n"
                "        \"reason\": \"disabled_by_config\",\n"
                "    }\n"
                "print(\"ARC3_TOOL_RISK_CONTROL_STATUS\", "
                "_RISK_STATUS, flush=True)\n"
            ),
        },
    )
    tool_risk_index = find_unique(
        cells,
        lambda text: "ARC3_TOOL_RISK_CONTROL_STATUS" in text,
    )
    cells.insert(
        tool_risk_index + 1,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": lines(
                "# Install the final circuit breaker after every optional layer.\n"
                "from pathlib import Path as _cb_Path\n"
                "import arc3_composite_circuit_breaker as _cb\n"
                "import inference.agent.tool_agent as _cb_tool_agent\n"
                "_CB_STATUS = _cb.install(\n"
                "    _cb_tool_agent.ToolAgent,\n"
                "    _CB_BASE_METHODS,\n"
                "    status_path=_cb_Path(\n"
                "        \"/kaggle/working/composite_circuit_breaker_status.json\"\n"
                "    ),\n"
                ")\n"
                "print(\"ARC3_COMPOSITE_CIRCUIT_BREAKER_STATUS\", "
                "_CB_STATUS, flush=True)\n"
            ),
        },
    )

    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict:
    metadata = build_composite_metadata()
    metadata["id"] = (
        "intoxicatinglips/"
        "arc3-nonregressive-memory-composite"
    )
    metadata["title"] = "ARC3 Nonregressive Memory Composite"
    metadata["code_file"] = NOTEBOOK_NAME
    return metadata


def build(output_dir: Path = OUTPUT_DIR, *, force: bool = False) -> dict:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    manifest_path = output_dir / "candidate_manifest.json"
    if not force and any(
        path.exists()
        for path in (notebook_path, metadata_path, manifest_path)
    ):
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    notebook = compress_writefile_cells(build_notebook())
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(
            notebook,
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": metadata["id"],
        "kernel_title": metadata["title"],
        "base_candidate": (
            "candidate_duck_memory_composite_top3_phase_goal_epistemic_lean"
        ),
        "stacked_mechanisms": True,
        "single_variable": False,
        "control_reference": "arc3-memory-attribution-on version 6",
        "scored_reference": "candidate_duck_memory",
        "scored_reference_score": 30.23,
        "default_profile": "safe",
        "profiles": {
            "v3": {
                "purpose": "same-notebook optional-layer-off control",
                "retains": ["solved-level memory"],
                "disables": [
                    "top3 action prior",
                    "hypothesis probe and retry",
                    "prediction gate",
                    "episodic evidence",
                    "runtime postprocess",
                    "phase failure memory",
                    "epistemic tools",
                    "goal predicate verifier",
                ],
            },
            "safe": {
                "purpose": (
                    "default low-disturbance treatment with rule-only memory"
                ),
                "retains": [
                    "rule-only solved-level memory",
                    "posterior-gated success-UCB top3 action prior",
                    "stagnation-gated one-shot retry at 120 with 170 fallback",
                    "runtime postprocess",
                    "phase failure memory",
                ],
                "disables": [
                    "solved-level action transcripts",
                    "solved-level turn reasoning",
                    "episodic evidence injection",
                    "context-drain forced-action checkpoints",
                    "generic no-progress probes",
                    "level-1 early fork",
                    "prediction grammar",
                    "epistemic tools",
                    "goal predicate verifier",
                    "learned effect/click policies",
                    "recovery hints",
                ],
            },
            "merged": {
                "purpose": (
                    "opt-in deterministic merge of safe controls with the "
                    "aggressive candidate's non-learned mechanisms"
                ),
                "retains": [
                    "all safe-profile controls",
                    "family success-UCB top3 prior",
                    "level-1 early fork",
                    "prediction-checked queues",
                    "deterministic epistemic tools",
                    "goal-predicate verifier",
                ],
                "disables": [
                    "learned effect model",
                    "learned click model",
                    "recovery hints",
                ],
            },
            "full": {
                "purpose": "reproduce the aggressive composite",
                "retains": [
                    "every deterministic mechanism in the aggressive composite",
                ],
            },
        },
        "retry_policy": {
            "safe_threshold": 170,
            "safe_early_threshold": 120,
            "safe_early_gate": "noop_hud20 >= 0.25",
            "safe_stagnation_window": 20,
            "safe_checkpoint_semantics": (
                "first model-turn boundary at or after the threshold"
            ),
            "staged_checkpoint_evaluated_once": True,
            "full_threshold": 140,
            "one_shot": True,
            "audit": "research/ARC3_STAGED_RETRY_AUDIT.json",
            "reason": (
                "Use the observed noop/HUD rate at action 120 to enter the "
                "existing one-shot RESET early; otherwise fall back to 170. "
                "The turn-boundary audit selected the same policy in "
                "25 leave-one-game-out folds or its adjacent 0.30 threshold, "
                "with W/L/T 16/0/9, mean proxy delta +0.1530, +0.0781 over "
                "pure 170, and bootstrap lower bound +0.0659."
            ),
        },
        "tool_risk_control": {
            "method": (
                "per-tool calibrated latency limits plus Wilson "
                "lower-confidence failure-rate budget"
            ),
            "failure_budget": 0.1,
            "minimum_calls": 3,
            "drift_window": 8,
            "drift_fraction": 0.8,
            "drift_min_calls": 5,
            "drift_cooldown_seconds": 120.0,
            "drift_max_cooldown_seconds": 600.0,
            "latency_limits_seconds": calibrated_tool_limits(),
            "calibration_source": (
                "research/ARC3_TOOL_CALIBRATION_DECISION_20261025.json"
            ),
            "one_shot_timing_source": (
                "research/ARC3_EPISTEMIC_PERFORMANCE.json"
            ),
            "split_conformal_decision": (
                "research/ARC3_TOOL_CALIBRATION_DECISION_20261025.json"
            ),
            **tool_calibration_summary(),
            "scope": "optional helper tools only",
            "claim_boundary": (
                "This is risk-controlled abstention, not a strict conformal "
                "guarantee; a larger per-tool calibration set is still needed."
            ),
        },
        "posterior_gate": {
            "method": "Dirichlet(alpha=0.5) over five canonical controls",
            "minimum_top3_mass": 0.8,
            "audit": "research/ARC3_TOP3_POSTERIOR_GATE_AUDIT.json",
            "ranker": "Jeffreys Beta(0.5, 0.5) posterior mean + 0.5 SD",
            "ranker_audit": "research/ARC3_TOP3_SUCCESS_UCB_AUDIT.json",
            "evidence_actions_per_level": 30,
            "purpose": (
                "Keep injection eligibility controlled by the unchanged "
                "frequency-mass gate while using success evidence and a "
                "bounded exploration bonus to cover underexplored controls."
            ),
        },
        "beta_phase_gate": {
            "prior": "Jeffreys Beta(0.5, 0.5)",
            "minimum_failure_support": 2,
            "maximum_posterior_success_probability": 0.2,
            "override": "one immediate reissue",
            "audit": "research/ARC3_PHASE_BETA_GATE_AUDIT.json",
            "purpose": (
                "Avoid single-observation phase blocks and abstain when "
                "success evidence raises the posterior success probability."
            ),
        },
        "fail_open": {
            "hypothesis_probe_activation": True,
            "frontier_components": True,
            "epistemic_controller": True,
            "goal_predicate_verifier": True,
            "memory_activation": True,
            "reason": (
                "An optional-layer installation failure is recorded and the "
                "remaining memory-v3-compatible path continues."
            ),
        },
        "gates": {
            "default_profile_is_safe": True,
            "full_profile_opt_in": True,
            "merged_profile_opt_in": True,
            "v3_control_available_from_same_notebook": True,
            "optional_activation_is_fail_open": True,
            "learned_priors_not_default": True,
            "no_kaggle_polling": True,
            "no_remote_dev_or_submission": True,
        },
        "local_evaluation_status": {
            "panels_run": [],
            "screens_passed": [],
            "multi_pass_rhae": None,
            "local_panel_evaluation_performed": False,
            "blocker": (
                "No matched candidate run exists. The non-inferiority gate "
                "requires same-panel v3 and safe-profile run directories."
            ),
        },
        "noninferiority_protocol": {
            "stage0_gate": "src/arc3_nonregressive_stage0_gate.py",
            "stage0_plan": (
                "research/experiments/plans/composite_safe_noprog_stage0.json"
            ),
            "stage0_panel": "dev_default_10",
            "full_gate_plan": (
                "research/experiments/plans/composite_nonregression_8p.json"
            ),
            "control_kernel": (
                "intoxicatinglips/arc3-nonregressive-v3-control"
            ),
            "control_readiness": (
                "research/ARC3_NONREGRESSIVE_V3_CONTROL_READINESS.json"
            ),
            "stage0_status": "ready_waiting_for_dev_approval",
            "noninferiority_evaluated": False,
            "noninferiority_passed": None,
        },
        "files": {
            "notebook": {
                "path": str(notebook_path),
                "sha256": sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path),
                "sha256": sha256(metadata_path),
            },
            "patched_memory_source_sha256": hashlib.sha256(
                posterior_patched_memory_source().encode("utf-8")
            ).hexdigest(),
            "goal_module": {
                "path": str(GOAL_MODULE),
                "sha256": sha256(GOAL_MODULE),
            },
            "epistemic_module": {
                "path": str(EPISTEMIC_MODULE),
                "sha256": sha256(EPISTEMIC_MODULE),
            },
            "memory_module": {
                "path": str(MEMORY_MODULE),
                "sha256": sha256(MEMORY_MODULE),
            },
            "runtime_module": {
                "path": str(RUNTIME_MODULE),
                "sha256": sha256(RUNTIME_MODULE),
            },
            "patched_runtime_source_sha256": hashlib.sha256(
                beta_patched_runtime_source().encode("utf-8")
            ).hexdigest(),
            "harness_patch": {
                "path": str(HARNESS_PATCH),
                "sha256": sha256(HARNESS_PATCH),
            },
            "effect_model": {
                "path": str(EFFECT_MODEL),
                "sha256": sha256(EFFECT_MODEL),
            },
            "click_model": {
                "path": str(CLICK_MODEL),
                "sha256": sha256(CLICK_MODEL),
            },
            "circuit_breaker_module": {
                "path": str(CIRCUIT_MODULE),
                "sha256": sha256(CIRCUIT_MODULE),
            },
            "tool_risk_module": {
                "path": str(TOOL_RISK_MODULE),
                "sha256": sha256(TOOL_RISK_MODULE),
            },
            "top3_success_ucb_audit": {
                "path": str(TOP3_SUCCESS_UCB_AUDIT),
                "sha256": sha256(TOP3_SUCCESS_UCB_AUDIT),
            },
            "staged_retry_audit": {
                "path": str(STAGED_RETRY_AUDIT),
                "sha256": sha256(STAGED_RETRY_AUDIT),
            },
            "stage0_gate": {
                "path": str(STAGE0_GATE),
                "sha256": sha256(STAGE0_GATE),
            },
            "stage0_plan": {
                "path": str(STAGE0_PLAN),
                "sha256": sha256(STAGE0_PLAN),
            },
            "full_gate_plan": {
                "path": str(FULL_GATE_PLAN),
                "sha256": sha256(FULL_GATE_PLAN),
            },
            "v3_control_readiness": {
                "path": str(V3_CONTROL_READINESS),
                "sha256": sha256(V3_CONTROL_READINESS),
            },
        },
        "upload": {
            "notebook_bytes": notebook_path.stat().st_size,
            "limit_bytes": 1_000_000,
            "below_limit": notebook_path.stat().st_size < 1_000_000,
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "claim_boundary": (
            "Risk-reduced local candidate only. Fail-open installation lowers "
            "catastrophic failure risk but does not prove score non-inferiority. "
            "A matched multi-pass gate is still required."
        ),
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build(args.output, force=args.force),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
