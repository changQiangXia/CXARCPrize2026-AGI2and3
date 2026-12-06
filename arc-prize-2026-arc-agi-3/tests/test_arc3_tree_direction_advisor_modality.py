from types import SimpleNamespace

from src.arc3_tree_direction_advisor_modality import TreeDirectionAdvisor


def _frame(text: str, step: int) -> SimpleNamespace:
    return SimpleNamespace(ascii=text, step=step, level=1)


def _history(action: str) -> list[SimpleNamespace]:
    same = "WWW\nWBW\nWWW"
    return [
        SimpleNamespace(frame=_frame(same, 0), action="", result={}),
        SimpleNamespace(
            frame=_frame(same, 1),
            action=action,
            result={"gameplay_changed": False},
        ),
    ]


def _advisor(
    tmp_path,
    *,
    skip_mouse_repeat: bool,
    prefer_non_space_second: bool = False,
) -> TreeDirectionAdvisor:
    advisor = TreeDirectionAdvisor(
        str(tmp_path / "model.json"),
        min_interval_seconds=0,
        min_margin=0.1,
        skip_mouse_repeat=skip_mouse_repeat,
        prefer_non_space_second=prefer_non_space_second,
    )
    advisor._load = lambda: True
    advisor._predict = lambda rows: [0.1, 0.5, 0.2, 0.1, 0.1]
    return advisor


def _advise(advisor, history, tmp_path, monkeypatch):
    monkeypatch.setenv(
        "ARC3_TREE_ADVISOR_STATUS_PATH",
        str(tmp_path / "status.json"),
    )
    monkeypatch.setenv(
        "ARC3_TREE_ADVISOR_METRICS_ROOT",
        str(tmp_path / "metrics"),
    )
    return advisor.advise(
        game="g",
        current_frame=history[-1].frame,
        entries=history,
        valid_actions=["UP", "DOWN", "LEFT", "RIGHT", "SPACE"],
    )


def test_mouse_last_noop_is_skipped_without_inference(tmp_path, monkeypatch):
    advisor = _advisor(tmp_path, skip_mouse_repeat=True)
    result = _advise(
        advisor,
        _history("MOUSE(ROW=1, COL=1)"),
        tmp_path,
        monkeypatch,
    )

    assert result["status"] == "modality_skipped"
    assert advisor._status["modality_skipped"] == 1
    assert advisor._status["inferences"] == 0


def test_control_noop_still_gets_tree_advice(tmp_path, monkeypatch):
    advisor = _advisor(tmp_path, skip_mouse_repeat=True)
    result = _advise(
        advisor,
        _history("UP"),
        tmp_path,
        monkeypatch,
    )

    assert result["status"] == "accepted"
    assert result["actions"] == ["DOWN", "LEFT"]


def test_non_space_second_choice_is_promoted(tmp_path, monkeypatch):
    advisor = _advisor(
        tmp_path,
        skip_mouse_repeat=True,
        prefer_non_space_second=True,
    )
    advisor._predict = lambda rows: [0.1, 0.1, 0.1, 0.4, 0.6]
    result = _advise(
        advisor,
        _history("UP"),
        tmp_path,
        monkeypatch,
    )

    assert result["status"] == "accepted"
    assert result["actions"] == ["RIGHT", "SPACE"]
    assert advisor._status["space_reordered"] == 1
