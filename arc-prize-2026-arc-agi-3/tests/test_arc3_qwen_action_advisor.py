from __future__ import annotations

from types import SimpleNamespace

from src.arc3_qwen_action_advisor import (
    QwenActionAdvisor,
    _confidence_blocked,
    _game_key,
)


def _frame(text: str, step: int) -> SimpleNamespace:
    return SimpleNamespace(ascii=text, step=step, level=1)


def _noop_history() -> list[SimpleNamespace]:
    same = "WWW\nWBW\nWWW"
    return [
        SimpleNamespace(
            frame=_frame(same, 0),
            action="",
            result={},
        ),
        SimpleNamespace(
            frame=_frame(same, 1),
            action="UP",
            result={"gameplay_changed": False},
        ),
    ]


def _advisor(
    tmp_path,
    action: str,
    margin: float,
    *,
    min_margin: float = 0.5,
) -> QwenActionAdvisor:
    advisor = QwenActionAdvisor(
        str(tmp_path / "model"),
        device="cpu",
        min_interval_seconds=0,
        min_margin=min_margin,
        max_calls_per_game=6,
        max_calls_per_level=2,
    )
    advisor._load = lambda: True
    advisor._infer = lambda prompt, valid: (action, "{}", margin)
    return advisor


def test_low_margin_is_refused(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "ARC3_QWEN_ADVISOR_STATUS_PATH",
        str(tmp_path / "status.json"),
    )
    monkeypatch.setenv(
        "ARC3_QWEN_ADVISOR_METRICS_ROOT",
        str(tmp_path / "metrics"),
    )
    advisor = _advisor(tmp_path, "LEFT", 0.2)
    history = _noop_history()
    result = advisor.advise(
        game="g",
        current_frame=history[-1].frame,
        entries=history,
        valid_actions=["UP", "DOWN", "LEFT", "RIGHT"],
    )
    assert result["status"] == "refused"
    assert advisor._status["confidence_rejected"] == 1
    assert advisor._status["injected"] == 0


def test_known_noop_is_refused(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "ARC3_QWEN_ADVISOR_STATUS_PATH",
        str(tmp_path / "status.json"),
    )
    monkeypatch.setenv(
        "ARC3_QWEN_ADVISOR_METRICS_ROOT",
        str(tmp_path / "metrics"),
    )
    advisor = _advisor(tmp_path, "UP", 0.9)
    history = _noop_history()
    result = advisor.advise(
        game="g",
        current_frame=history[-1].frame,
        entries=history,
        valid_actions=["UP", "DOWN", "LEFT", "RIGHT"],
    )
    assert result["status"] == "refused"
    assert advisor._status["evidence_rejected"] == 1
    assert advisor._status["injected"] == 0


def test_confident_untried_action_is_adopted(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "ARC3_QWEN_ADVISOR_STATUS_PATH",
        str(tmp_path / "status.json"),
    )
    monkeypatch.setenv(
        "ARC3_QWEN_ADVISOR_METRICS_ROOT",
        str(tmp_path / "metrics"),
    )
    advisor = _advisor(tmp_path, "LEFT", 0.9)
    history = _noop_history()
    result = advisor.advise(
        game="g",
        current_frame=history[-1].frame,
        entries=history,
        valid_actions=["UP", "DOWN", "LEFT", "RIGHT"],
    )
    assert result["status"] == "accepted"
    assert advisor._status["injected"] == 1
    assert advisor._status["errors"] == 0


def test_single_control_does_not_need_a_pairwise_margin():
    assert _confidence_blocked(0.0, 0.3, 1) is False
    assert _confidence_blocked(0.0, 0.3, 4) is True


def test_game_key_uses_runtime_state_filename():
    assert (
        _game_key(
            SimpleNamespace(),
            "/tmp/artifacts/ar25-0c556536_p0_tool_runtime_state.json",
        )
        == "ar25-0c556536"
    )


def test_single_control_can_be_skipped(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "ARC3_QWEN_ADVISOR_STATUS_PATH",
        str(tmp_path / "status.json"),
    )
    monkeypatch.setenv(
        "ARC3_QWEN_ADVISOR_METRICS_ROOT",
        str(tmp_path / "metrics"),
    )
    advisor = _advisor(
        tmp_path,
        "SPACE",
        0.0,
        min_margin=0.3,
    )
    advisor.skip_single_control = True
    history = _noop_history()
    result = advisor.advise(
        game="sb26-7fbdac44",
        current_frame=history[-1].frame,
        entries=history,
        valid_actions=["SPACE"],
    )
    assert result["status"] == "single_control_skip"
    assert advisor._status["single_control_skips"] == 1
    assert advisor._status["inferences"] == 0


def test_advisor_metrics_are_separate_per_game(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "ARC3_QWEN_ADVISOR_STATUS_PATH",
        str(tmp_path / "status.json"),
    )
    monkeypatch.setenv(
        "ARC3_QWEN_ADVISOR_METRICS_ROOT",
        str(tmp_path / "metrics"),
    )
    advisor = _advisor(
        tmp_path,
        "LEFT",
        0.9,
        min_margin=0.3,
    )
    history = _noop_history()
    for game in ("ar25-0c556536", "tr87-cd924810"):
        result = advisor.advise(
            game=game,
            current_frame=history[-1].frame,
            entries=history,
            valid_actions=["UP", "DOWN", "LEFT", "RIGHT"],
        )
        assert result["status"] == "accepted"
    assert (tmp_path / "metrics" / "ar25-0c556536.jsonl").is_file()
    assert (tmp_path / "metrics" / "tr87-cd924810.jsonl").is_file()


def test_high_confidence_tree_advice_skips_qwen(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "ARC3_QWEN_ADVISOR_STATUS_PATH",
        str(tmp_path / "status.json"),
    )
    monkeypatch.setenv(
        "ARC3_QWEN_ADVISOR_METRICS_ROOT",
        str(tmp_path / "metrics"),
    )
    advisor = _advisor(
        tmp_path,
        "LEFT",
        0.9,
        min_margin=0.3,
    )
    advisor.tree_skip_margin = 0.25
    history = _noop_history()
    result = advisor.advise(
        game="ar25-0c556536",
        current_frame=history[-1].frame,
        entries=history,
        valid_actions=["UP", "DOWN", "LEFT", "RIGHT"],
        tree_margin=0.3,
    )
    assert result["status"] == "tree_confidence_skip"
    assert advisor._status["inferences"] == 0
    assert advisor._status["tree_confidence_skips"] == 1
