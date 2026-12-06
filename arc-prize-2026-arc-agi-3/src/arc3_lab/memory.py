"""Controller-owned, falsifiable memory for ARC-AGI-3 agents."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping


class MemoryError(ValueError):
    """An invalid memory transition or reference."""


@dataclass
class Fact:
    fact_id: str
    text: str
    scope: str
    status: str
    evidence: list[str] = field(default_factory=list)
    level_created: int | None = None

    def __post_init__(self) -> None:
        if self.scope not in {"game", "level"}:
            raise MemoryError(f"invalid fact scope: {self.scope}")
        if self.status not in {"verified", "assumed", "refuted"}:
            raise MemoryError(f"invalid fact status: {self.status}")
        if self.status == "verified" and not self.evidence:
            raise MemoryError("verified fact requires at least one evidence id")


@dataclass
class Hypothesis:
    hypothesis_id: str
    text: str
    predictions: dict[str, str] = field(default_factory=dict)
    evidence_for: list[str] = field(default_factory=list)
    evidence_against: list[str] = field(default_factory=list)

    @property
    def status(self) -> str:
        if self.evidence_against:
            return "refuted"
        if self.evidence_for:
            return "supported"
        return "open"


class LayeredMemory:
    """Verifiable game rules, current-level facts, hypotheses, and plan."""

    def __init__(
        self,
        game_id: str,
        *,
        current_level: int = 1,
    ) -> None:
        self.game_id = str(game_id)
        self.current_level = max(1, int(current_level))
        self.rules: list[Fact] = []
        self.level_facts: list[Fact] = []
        self.hypotheses: list[Hypothesis] = []
        self.plan: list[str] = []
        self.archived_levels: list[dict[str, Any]] = []

    def _find_fact(self, fact_id: str) -> Fact:
        for fact in self.rules + self.level_facts:
            if fact.fact_id == fact_id:
                return fact
        raise MemoryError(f"fact {fact_id!r} not found")

    def _find_hypothesis(self, hypothesis_id: str) -> Hypothesis:
        for hypothesis in self.hypotheses:
            if hypothesis.hypothesis_id == hypothesis_id:
                return hypothesis
        raise MemoryError(f"hypothesis {hypothesis_id!r} not found")

    def add_fact(
        self,
        fact_id: str,
        text: str,
        *,
        scope: str,
        status: str,
        evidence: Iterable[str] = (),
    ) -> Fact:
        if any(
            fact.fact_id == fact_id for fact in self.rules + self.level_facts
        ):
            raise MemoryError(f"duplicate fact id: {fact_id}")
        fact = Fact(
            fact_id=fact_id,
            text=" ".join(str(text).split()),
            scope=scope,
            status=status,
            evidence=[str(item) for item in evidence],
            level_created=self.current_level if scope == "level" else None,
        )
        (self.rules if scope == "game" else self.level_facts).append(fact)
        return fact

    def add_verified_fact(
        self,
        fact_id: str,
        text: str,
        *,
        scope: str,
        evidence: Iterable[str],
    ) -> Fact:
        return self.add_fact(
            fact_id,
            text,
            scope=scope,
            status="verified",
            evidence=evidence,
        )

    def add_assumed_fact(self, fact_id: str, text: str, *, scope: str) -> Fact:
        return self.add_fact(
            fact_id,
            text,
            scope=scope,
            status="assumed",
        )

    def record_fact_evidence(
        self,
        fact_id: str,
        evidence_id: str,
        *,
        supports: bool,
    ) -> Fact:
        fact = self._find_fact(fact_id)
        evidence_id = str(evidence_id)
        if not evidence_id:
            raise MemoryError("evidence id must not be empty")
        if supports:
            if evidence_id not in fact.evidence:
                fact.evidence.append(evidence_id)
            fact.status = "verified"
        else:
            fact.status = "refuted"
        return fact

    def add_hypothesis(
        self,
        hypothesis_id: str,
        text: str,
        *,
        predictions: Mapping[str, str] | None = None,
    ) -> Hypothesis:
        if any(
            item.hypothesis_id == hypothesis_id
            for item in self.hypotheses
        ):
            raise MemoryError(f"duplicate hypothesis id: {hypothesis_id}")
        hypothesis = Hypothesis(
            hypothesis_id=str(hypothesis_id),
            text=" ".join(str(text).split()),
            predictions={
                str(action): str(prediction)
                for action, prediction in (predictions or {}).items()
            },
        )
        self.hypotheses.append(hypothesis)
        return hypothesis

    def record_hypothesis_evidence(
        self,
        hypothesis_id: str,
        evidence_id: str,
        *,
        supports: bool,
    ) -> Hypothesis:
        hypothesis = self._find_hypothesis(hypothesis_id)
        evidence_id = str(evidence_id)
        target = (
            hypothesis.evidence_for
            if supports
            else hypothesis.evidence_against
        )
        if evidence_id not in target:
            target.append(evidence_id)
        return hypothesis

    def rank_probes(
        self,
        actions: Iterable[str] | None = None,
        *,
        unresolved_only: bool = True,
    ) -> list[dict[str, Any]]:
        active = [
            item
            for item in self.hypotheses
            if not unresolved_only or item.status != "refuted"
        ]
        if not active:
            return []
        candidates = (
            {str(action) for item in active for action in item.predictions}
            if actions is None
            else {str(action) for action in actions}
        )
        ranked: list[dict[str, Any]] = []
        for action in candidates:
            observed = {
                item.hypothesis_id: item.predictions[action]
                for item in active
                if action in item.predictions
            }
            outcomes: dict[str, list[str]] = {}
            for hypothesis_id, prediction in observed.items():
                outcomes.setdefault(prediction, []).append(hypothesis_id)
            if not observed:
                continue
            split = len(outcomes)
            largest_bucket = max(len(ids) for ids in outcomes.values())
            balance = 1.0 - (
                largest_bucket - 1
            ) / max(1, len(observed) - 1)
            score = split + max(0.0, balance)
            ranked.append(
                {
                    "action": action,
                    "score": score,
                    "distinct_outcomes": split,
                    "balance": balance,
                    "outcomes": outcomes,
                }
            )
        ranked.sort(
            key=lambda item: (
                -item["score"],
                -item["distinct_outcomes"],
                item["action"],
            )
        )
        return ranked

    def set_plan(self, steps: Iterable[str]) -> None:
        self.plan = [" ".join(str(step).split()) for step in steps if str(step).strip()]

    def on_level_change(self, new_level: int) -> None:
        new_level = int(new_level)
        if new_level <= self.current_level:
            raise MemoryError(
                f"new level {new_level} must exceed current level {self.current_level}"
            )
        self.archived_levels.append(
            {
                "level": self.current_level,
                "facts": [asdict(fact) for fact in self.level_facts],
                "hypotheses": [asdict(item) for item in self.hypotheses],
                "plan": list(self.plan),
            }
        )
        self.current_level = new_level
        self.level_facts.clear()
        self.hypotheses.clear()
        self.plan.clear()
        for fact in self.rules:
            if fact.status == "verified":
                fact.status = "assumed"

    def render_markdown(self) -> str:
        lines = [
            f"# GAME {self.game_id}",
            "",
            "## Verified game rules",
        ]
        self._render_facts(
            lines,
            [fact for fact in self.rules if fact.status == "verified"],
        )
        lines.extend(["", "## Assumed game rules"])
        self._render_facts(
            lines,
            [fact for fact in self.rules if fact.status == "assumed"],
        )
        lines.extend(["", "## Refuted game rules"])
        self._render_facts(
            lines,
            [fact for fact in self.rules if fact.status == "refuted"],
        )
        lines.extend(["", f"## Level {self.current_level} facts"])
        self._render_facts(lines, self.level_facts)
        lines.extend(["", f"## Level {self.current_level} hypotheses"])
        if not self.hypotheses:
            lines.append("- none")
        for item in self.hypotheses:
            lines.append(
                f"- `{item.hypothesis_id}` [{item.status}] {item.text}"
            )
            if item.predictions:
                joined = "; ".join(
                    f"{action} => {prediction}"
                    for action, prediction in sorted(item.predictions.items())
                )
                lines.append(f"  - predictions: {joined}")
            if item.evidence_for:
                lines.append(
                    "  - evidence for: " + ", ".join(item.evidence_for)
                )
            if item.evidence_against:
                lines.append(
                    "  - evidence against: " + ", ".join(item.evidence_against)
                )
        lines.extend(["", "## Plan"])
        lines.extend(
            [f"{index + 1}. {step}" for index, step in enumerate(self.plan)]
            or ["- none"]
        )
        return "\n".join(lines).rstrip() + "\n"

    @staticmethod
    def _render_facts(lines: list[str], facts: Iterable[Fact]) -> None:
        facts = list(facts)
        if not facts:
            lines.append("- none")
            return
        for fact in facts:
            evidence = (
                " [" + ", ".join(fact.evidence) + "]"
                if fact.evidence
                else ""
            )
            lines.append(
                f"- `{fact.fact_id}` {fact.text}{evidence}"
            )

    def save(self, path: Path) -> None:
        payload = {
            "schema_version": 1,
            "game_id": self.game_id,
            "current_level": self.current_level,
            "rules": [asdict(fact) for fact in self.rules],
            "level_facts": [asdict(fact) for fact in self.level_facts],
            "hypotheses": [asdict(item) for item in self.hypotheses],
            "plan": list(self.plan),
            "archived_levels": self.archived_levels,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(payload, indent=2) + "\n",
            encoding="utf-8",
        )

    @classmethod
    def load(cls, path: Path) -> "LayeredMemory":
        payload = json.loads(path.read_text(encoding="utf-8"))
        memory = cls(
            str(payload["game_id"]),
            current_level=int(payload.get("current_level") or 1),
        )
        memory.rules = [Fact(**item) for item in payload.get("rules", [])]
        memory.level_facts = [
            Fact(**item) for item in payload.get("level_facts", [])
        ]
        memory.hypotheses = [
            Hypothesis(**item) for item in payload.get("hypotheses", [])
        ]
        memory.plan = [str(item) for item in payload.get("plan", [])]
        memory.archived_levels = list(payload.get("archived_levels", []))
        return memory
