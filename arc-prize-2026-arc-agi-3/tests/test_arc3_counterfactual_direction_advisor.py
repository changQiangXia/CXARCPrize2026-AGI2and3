from __future__ import annotations

from types import SimpleNamespace

from src.arc3_counterfactual_direction_advisor import (
    CounterfactualDirectionAdvisor,
)


def _frame(text: str, step: int) -> SimpleNamespace:
    return SimpleNamespace(ascii=text, step=step, level=1)


def _noop_history() -> list[SimpleNamespace]:
    same = "WWW\nWBW\nWWW"
    return [
        SimpleNamespace(frame=_frame(same, 0), action="", result={}),
        SimpleNamespace(
            frame=_frame(same, 1),
            action="UP",
            result={"gameplay_changed": False},
        ),
    ]


def _advisor(
    tmp_path,
    actions: list[str],
    margin: float,
) -> CounterfactualDirectionAdvisor:
    advisor = CounterfactualDirectionAdvisor(
        str(tmp_path / "model"),
        min_interval_seconds=0,
        min_margin=0.01,
    )
    advisor._load = lambda: True
    advisor._rank = lambda prompt, valid: (
        actions,
        {action: 1.0 / len(actions) for action in actions},
        margin,
    )
    return advisor


def _run(advisor, tmp_path, monkeypatch):
    monkeypatch.setenv(
        "ARC3_COUNTERFACTUAL_ADVISOR_STATUS_PATH",
        str(tmp_path / "status.json"),
    )
    monkeypatch.setenv(
        "ARC3_COUNTERFACTUAL_ADVISOR_METRICS_ROOT",
        str(tmp_path / "metrics"),
    )
    history = _noop_history()
    return advisor.advise(
        game="g",
        current_frame=history[-1].frame,
        entries=history,
        valid_actions=["UP", "DOWN", "LEFT", "RIGHT"],
    )


def test_accepts_top_two_safe_actions(tmp_path, monkeypatch):
    advisor = _advisor(tmp_path, ["LEFT", "DOWN", "UP", "RIGHT"], 0.2)
    result = _run(advisor, tmp_path, monkeypatch)
    assert result["status"] == "accepted"
    assert result["actions"] == ["LEFT", "DOWN"]


def test_low_margin_is_refused(tmp_path, monkeypatch):
    advisor = _advisor(tmp_path, ["LEFT", "DOWN", "UP", "RIGHT"], 0.005)
    result = _run(advisor, tmp_path, monkeypatch)
    assert result["status"] == "refused"
    assert advisor._status["confidence_rejected"] == 1


def test_known_noop_is_filtered(tmp_path, monkeypatch):
    advisor = _advisor(tmp_path, ["UP", "LEFT", "DOWN", "RIGHT"], 0.2)
    result = _run(advisor, tmp_path, monkeypatch)
    assert result["status"] == "accepted"
    assert result["actions"] == ["LEFT", "DOWN"]
