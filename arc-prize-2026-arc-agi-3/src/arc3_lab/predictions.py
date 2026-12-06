"""Strict, code-graded action predictions for ARC-AGI-3 experiments."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np


class PredictionError(ValueError):
    """A prediction cannot be executed safely."""


@dataclass(frozen=True)
class Claim:
    kind: str
    text: str
    params: Mapping[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Transition:
    """One paid environment action and its settled consequence."""

    action: str
    before: np.ndarray
    after: np.ndarray
    level_before: int
    level_after: int
    state_before: str = "playing"
    state_after: str = "playing"
    metadata: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ClaimResult:
    claim: Claim
    ok: bool
    actual: str


@dataclass(frozen=True)
class Step:
    action: str
    prediction: str
    because: str = ""
    hypothesis_id: str | None = None


@dataclass(frozen=True)
class StepResult:
    index: int
    step: Step
    claims: tuple[Claim, ...]
    transition: Transition | None
    grades: tuple[ClaimResult, ...]
    ok: bool
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "action": self.step.action,
            "prediction": self.step.prediction,
            "because": self.step.because,
            "hypothesis_id": self.step.hypothesis_id,
            "claims": [
                {"kind": claim.kind, "text": claim.text, "params": dict(claim.params)}
                for claim in self.claims
            ],
            "ok": self.ok,
            "error": self.error,
            "grades": [
                {
                    "kind": grade.claim.kind,
                    "text": grade.claim.text,
                    "ok": grade.ok,
                    "actual": grade.actual,
                }
                for grade in self.grades
            ],
            "transition": (
                {
                    "level_before": self.transition.level_before,
                    "level_after": self.transition.level_after,
                    "state_before": self.transition.state_before,
                    "state_after": self.transition.state_after,
                    "metadata": dict(self.transition.metadata),
                }
                if self.transition is not None
                else None
            ),
        }


@dataclass(frozen=True)
class PlanResult:
    steps: tuple[StepResult, ...]
    stopped_reason: str
    discarded_steps: int
    executed_actions: int

    @property
    def ok(self) -> bool:
        return not self.stopped_reason or self.stopped_reason in {
            "level_complete",
            "win",
            "completed",
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "stopped_reason": self.stopped_reason,
            "discarded_steps": self.discarded_steps,
            "executed_actions": self.executed_actions,
            "steps": [step.to_dict() for step in self.steps],
        }


_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("noop", re.compile(r"^noop$", re.IGNORECASE)),
    ("change", re.compile(r"^change$", re.IGNORECASE)),
    ("win", re.compile(r"^win$", re.IGNORECASE)),
    ("level_up", re.compile(r"^level\s*\+\s*1$", re.IGNORECASE)),
    (
        "cell",
        re.compile(r"^cell\s+(\d+)\s*,\s*(\d+)\s*=\s*([0-9a-fA-F])$", re.IGNORECASE),
    ),
    (
        "move",
        re.compile(
            r"^move\s+(\d+)\s*,\s*(\d+)\s+([+-]?\d+)\s*,\s*([+-]?\d+)$",
            re.IGNORECASE,
        ),
    ),
    ("vanish", re.compile(r"^vanish\s+(\d+)\s*,\s*(\d+)$", re.IGNORECASE)),
    (
        "region",
        re.compile(
            r"^region\s+(\d+)\s*:\s*(\d+)\s*,\s*(\d+)\s*:\s*(\d+)$",
            re.IGNORECASE,
        ),
    ),
)


def parse_prediction(text: str) -> tuple[Claim, ...]:
    """Parse one or more structured predictions.

    Coordinates use x=column and y=row, matching ACTION6. Free text is not a
    prediction in this platform; every action must carry at least one claim
    that can be checked against the settled frame.
    """

    if not isinstance(text, str) or not text.strip():
        raise PredictionError("prediction must not be empty")
    claims: list[Claim] = []
    for raw in text.split(";"):
        part = " ".join(raw.split())
        if not part:
            continue
        matched = False
        for kind, pattern in _PATTERNS:
            found = pattern.match(part)
            if not found:
                continue
            params: dict[str, int] = {}
            if kind == "cell":
                params.update(
                    x=int(found.group(1)),
                    y=int(found.group(2)),
                    value=int(found.group(3), 16),
                )
            elif kind == "move":
                params.update(
                    x=int(found.group(1)),
                    y=int(found.group(2)),
                    dx=int(found.group(3)),
                    dy=int(found.group(4)),
                )
            elif kind == "vanish":
                params.update(x=int(found.group(1)), y=int(found.group(2)))
            elif kind == "region":
                params.update(
                    x0=int(found.group(1)),
                    x1=int(found.group(2)),
                    y0=int(found.group(3)),
                    y1=int(found.group(4)),
                )
                if params["x1"] <= params["x0"] or params["y1"] <= params["y0"]:
                    raise PredictionError(
                        f"empty or reversed region in prediction: {part!r}"
                    )
            claims.append(Claim(kind=kind, text=part, params=params))
            matched = True
            break
        if not matched:
            raise PredictionError(
                f"unsupported prediction {part!r}; use noop, change, "
                "cell X,Y=V, move X,Y DX,DY, vanish X,Y, "
                "region X0:X1,Y0:Y1, level+1, or win"
            )
    if not claims:
        raise PredictionError("prediction contains no gradable claim")
    return tuple(claims)


def _board(value: Any) -> np.ndarray:
    board = np.asarray(value)
    if board.ndim != 2 or not board.size:
        raise PredictionError(f"expected a non-empty 2-D board, got {board.shape}")
    return board


def _flood(board: np.ndarray, x: int, y: int) -> tuple[int, set[tuple[int, int]]]:
    if not (0 <= y < board.shape[0] and 0 <= x < board.shape[1]):
        raise PredictionError(f"coordinate ({x},{y}) is outside the board")
    color = int(board[y, x])
    cells = {(y, x)}
    stack = [(y, x)]
    while stack:
        row, col = stack.pop()
        for nr, nc in (
            (row - 1, col),
            (row + 1, col),
            (row, col - 1),
            (row, col + 1),
        ):
            if (
                0 <= nr < board.shape[0]
                and 0 <= nc < board.shape[1]
                and (nr, nc) not in cells
                and int(board[nr, nc]) == color
            ):
                cells.add((nr, nc))
                stack.append((nr, nc))
    return color, cells


def grade_prediction(
    claims: Sequence[Claim],
    transition: Transition,
) -> tuple[ClaimResult, ...]:
    """Grade every claim against one settled transition."""

    before = _board(transition.before)
    after = _board(transition.after)
    same_shape = before.shape == after.shape
    changed = int(np.count_nonzero(before != after)) if same_shape else None
    level_advanced = int(transition.level_after) > int(transition.level_before)
    results: list[ClaimResult] = []

    for claim in claims:
        ok = False
        actual = ""
        kind = claim.kind
        p = claim.params
        if kind == "noop":
            ok = same_shape and changed == 0 and not level_advanced
            actual = (
                "no visible change"
                if ok
                else (
                    "board size changed"
                    if not same_shape
                    else f"{changed} cells changed"
                    if changed
                    else "level advanced"
                )
            )
        elif kind == "change":
            ok = (not same_shape) or bool(changed) or level_advanced
            actual = (
                f"{changed} cells changed"
                if same_shape
                else "board size changed"
                if ok
                else "no visible change"
            )
        elif kind == "level_up":
            ok = level_advanced
            actual = (
                f"level advanced to {transition.level_after}"
                if ok
                else "level did not advance"
            )
        elif kind == "win":
            ok = str(transition.state_after).upper() == "WIN"
            actual = f"state {transition.state_after}"
        elif kind == "cell":
            x, y, expected = int(p["x"]), int(p["y"]), int(p["value"])
            if not (same_shape and 0 <= y < after.shape[0] and 0 <= x < after.shape[1]):
                actual = "coordinates out of bounds or board size changed"
            else:
                actual_value = int(after[y, x])
                ok = actual_value == expected
                actual = f"cell ({x},{y}) is {actual_value:x}"
        elif kind == "vanish":
            x, y = int(p["x"]), int(p["y"])
            if not same_shape:
                actual = "board size changed"
            else:
                try:
                    color, cells = _flood(before, x, y)
                except PredictionError as exc:
                    actual = str(exc)
                else:
                    remaining = sum(
                        int(after[row, col]) == color for row, col in cells
                    )
                    ok = remaining == 0
                    actual = (
                        f"object of color {color:x} vanished"
                        if ok
                        else f"{remaining}/{len(cells)} object cells remain color {color:x}"
                    )
        elif kind == "move":
            x, y = int(p["x"]), int(p["y"])
            dx, dy = int(p["dx"]), int(p["dy"])
            if not same_shape:
                actual = "board size changed"
            else:
                try:
                    color, cells = _flood(before, x, y)
                except PredictionError as exc:
                    actual = str(exc)
                else:
                    shifted = {(row + dy, col + dx) for row, col in cells}
                    if not all(
                        0 <= row < after.shape[0] and 0 <= col < after.shape[1]
                        for row, col in shifted
                    ):
                        actual = "shifted object would leave the board"
                    else:
                        arrived = all(
                            int(after[row, col]) == color for row, col in shifted
                        )
                        vacated = all(
                            int(after[row, col]) != color
                            for row, col in cells - shifted
                        )
                        ok = arrived and vacated
                        if ok:
                            actual = f"object moved by ({dx:+d},{dy:+d})"
                        elif not arrived:
                            actual = f"target cells are not color {color:x}"
                        else:
                            actual = "old object cells were not vacated"
        elif kind == "region":
            x0, x1 = int(p["x0"]), int(p["x1"])
            y0, y1 = int(p["y0"]), int(p["y1"])
            if not same_shape:
                actual = "board size changed"
            elif not changed:
                actual = "no visible change"
            else:
                outside = [
                    (int(col), int(row))
                    for row, col in np.argwhere(before != after)
                    if not (x0 <= col < x1 and y0 <= row < y1)
                ]
                ok = not outside
                actual = (
                    f"all {changed} changes inside the requested region"
                    if ok
                    else f"{len(outside)} changes outside, e.g. (x,y) {outside[0]}"
                )
        else:
            actual = f"unsupported claim kind {kind!r}"
        results.append(ClaimResult(claim=claim, ok=ok, actual=actual))
    return tuple(results)


def execute_plan(
    steps: Sequence[Step],
    execute: Callable[[str], Transition],
    *,
    on_result: Callable[[StepResult], None] | None = None,
) -> PlanResult:
    """Execute a plan and stop at the first prediction miss.

    Every prediction is parsed before the first paid action. A malformed
    prediction therefore cannot consume an environment action. Execution
    errors are also fail-closed and reported with any earlier completed steps.
    """

    if not steps:
        raise PredictionError("plan must contain at least one step")
    parsed: list[tuple[Claim, ...]] = []
    for step in steps:
        parsed.append(parse_prediction(step.prediction))

    results: list[StepResult] = []
    stopped_reason = "completed"
    for index, (step, claims) in enumerate(zip(steps, parsed, strict=True)):
        try:
            transition = execute(step.action)
        except Exception as exc:
            step_result = StepResult(
                index=index,
                step=step,
                claims=claims,
                transition=None,
                grades=(),
                ok=False,
                error=f"{type(exc).__name__}: {exc}",
            )
            results.append(step_result)
            if on_result is not None:
                on_result(step_result)
            stopped_reason = "execution_error"
            break
        grades = grade_prediction(claims, transition)
        ok = all(item.ok for item in grades)
        step_result = StepResult(
            index=index,
            step=step,
            claims=claims,
            transition=transition,
            grades=grades,
            ok=ok,
        )
        results.append(step_result)
        if on_result is not None:
            on_result(step_result)
        if not ok:
            stopped_reason = "prediction_mismatch"
            break
        if str(transition.state_after).upper() == "WIN":
            stopped_reason = "win"
            break
        if int(transition.level_after) > int(transition.level_before):
            stopped_reason = "level_complete"
            break

    executed = len(results)
    return PlanResult(
        steps=tuple(results),
        stopped_reason=stopped_reason,
        discarded_steps=max(0, len(steps) - executed),
        executed_actions=executed,
    )
