from __future__ import annotations

from types import SimpleNamespace

from src.score_consensus_probmul import (
    score_consensus_probmul,
    selector_decision,
)


def _scores(top, second):
    return [SimpleNamespace(solution=top), SimpleNamespace(solution=second)]


def test_agreed_top1_preserves_kgmon_order():
    kgmon = _scores("a", "b")
    probmul = _scores("a", "c")
    selected = score_consensus_probmul(
        {},
        score_kgmon=lambda _: kgmon,
        score_full_probmul_3=lambda _: probmul,
    )
    assert selected is kgmon


def test_disagreed_top1_uses_probmul_order():
    kgmon = _scores("a", "b")
    probmul = _scores("b", "a")
    selected = score_consensus_probmul(
        {},
        score_kgmon=lambda _: kgmon,
        score_full_probmul_3=lambda _: probmul,
    )
    assert selected is probmul


def test_empty_rankers_fail_open():
    alternate = _scores("a", "b")
    assert (
        score_consensus_probmul(
            {},
            score_kgmon=lambda _: [],
            score_full_probmul_3=lambda _: alternate,
        )
        is alternate
    )
    assert (
        score_consensus_probmul(
            {},
            score_kgmon=lambda _: alternate,
            score_full_probmul_3=lambda _: [],
        )
        is alternate
    )


def test_decision_reports_selector_agreement():
    decision = selector_decision(
        {},
        score_kgmon=lambda _: _scores("a", "b"),
        score_full_probmul_3=lambda _: _scores("a", "c"),
    )
    assert decision["top1_agree"] is True
    assert decision["chosen"] == "kgmon"

