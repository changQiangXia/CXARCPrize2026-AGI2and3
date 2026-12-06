"""Small, source-attributed prompt additions used by ARC experiments."""

from __future__ import annotations


COMPETITION_SCORING_AND_PACING_PROMPT = (
    "Competition scoring and pacing:\n"
    "- Completed levels score approximately "
    "`(human_baseline_actions / your_actions)^2 * 100`, capped at 115; "
    "later levels are weighted more heavily. RESET also consumes one action.\n"
    "- Probe only until the mechanic is identified. Then commit to the shortest "
    "reliable sequence and batch steps whose effects you can verify.\n"
    "- Use `time_remaining_seconds` when present to pace the per-game wall-clock "
    "budget. If several distinct hypotheses have failed, change the hypothesis "
    "class instead of repeating near-identical attempts.\n"
)
