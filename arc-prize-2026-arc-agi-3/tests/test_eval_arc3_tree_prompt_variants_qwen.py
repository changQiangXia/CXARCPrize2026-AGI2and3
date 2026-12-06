from __future__ import annotations

from src.eval_arc3_tree_prompt_variants_qwen import (
    _safe_top2_reordered,
    arm_metrics,
    build_prompt_arms,
)


def _record(prompt: str = "Body.\n\nReturn only JSON: {\"action\":\"UP|DOWN|LEFT|RIGHT|SPACE\"}") -> dict:
    return {
        "recent_actions": ["RIGHT"],
        "valid_actions": ["UP", "DOWN", "LEFT", "RIGHT", "SPACE"],
        "prompt": prompt,
    }


def test_non_space_second_is_reordered() -> None:
    row = {
        "probabilities": {
            "UP": 0.1,
            "DOWN": 0.2,
            "LEFT": 0.3,
            "RIGHT": 0.9,
            "SPACE": 0.8,
        }
    }
    assert _safe_top2_reordered(_record(), row) == ["LEFT", "SPACE"]


def test_prompt_variants_preserve_output_format_boundary() -> None:
    record = _record()
    actions = ["LEFT", "SPACE"]
    user_prompts, system_prompts = build_prompt_arms(record, actions)
    assert set(user_prompts) == set(system_prompts)
    assert user_prompts["base"].count("Return only JSON:") == 1
    assert user_prompts["json_enum"].endswith(
        'Return only JSON: {"action":"LEFT|SPACE"}'
    )
    prior = "Private candidate set: LEFT, SPACE."
    assert prior in user_prompts["explicit_choice"]
    assert prior not in user_prompts["system_prior"]
    assert (
        "A private runtime prior ranks LEFT, then SPACE."
        in system_prompts["system_prior"]
    )
    assert (
        "avoid repeating the previous action"
        in system_prompts["system_narrow"]
    )
    assert "test one before repeating" in system_prompts["system_effect"]
    assert "ranks LEFT, then SPACE" in system_prompts["system_effect_narrow"]
    assert "candidate set is {LEFT, SPACE}" in (
        system_prompts["system_effect_unordered"]
    )
    assert "LEFT=0.00, SPACE=0.00" in (
        system_prompts["system_effect_scored"]
    )
    assert "Test one before repeating" in system_prompts["system_effect_short"]
    assert "choose LEFT" in system_prompts["system_effect_top1"]
    assert "{LEFT, SPACE}" in system_prompts["system_unordered"]

    _, low_margin = build_prompt_arms(record, actions, margin=0.05)
    _, high_margin = build_prompt_arms(record, actions, margin=0.2)
    assert "private runtime prior" not in low_margin["system_highmargin_015"].lower()
    assert "private runtime prior" in high_margin["system_highmargin_015"].lower()


def test_arm_metrics_uses_game_balanced_accuracy() -> None:
    rows = [
        {
            "game": "a",
            "positive_actions": ["UP"],
            "advice_actions": ["UP", "DOWN"],
            "base_action": "UP",
            "treatment_action": "UP",
        },
        {
            "game": "a",
            "positive_actions": ["UP"],
            "advice_actions": ["UP", "DOWN"],
            "base_action": "DOWN",
            "treatment_action": "UP",
        },
        {
            "game": "b",
            "positive_actions": ["LEFT"],
            "advice_actions": ["LEFT", "RIGHT"],
            "base_action": "LEFT",
            "treatment_action": "RIGHT",
        },
    ]
    base = arm_metrics(rows, "base")
    treatment = arm_metrics(rows, "treatment")
    assert base["sample_accuracy"] == 2 / 3
    assert treatment["sample_accuracy"] == 2 / 3
    assert treatment["game_macro_accuracy"] == 0.5
    assert treatment["adherence"] == 1.0
