# ARC3 Production Action-Twin Gate Decision

Recorded:

- UTC: `2026-10-31T05:57:00Z`
- UTC+8: `2026-10-31T13:57:00+08:00`

## Purpose

Before training a Qwen behavioral twin for local counterfactual evaluation,
test whether a strong tabular model can predict the production agent's next
keyboard action from pre-action observations.

## Dataset

- 231 archived public production event files;
- 14,009 raw eligible keyboard states;
- 10,452 unique state signatures after deterministic deduplication;
- 221 signatures had conflicting targets; majority target retained;
- 14 games survived game-disjoint evaluation.

Features were strictly pre-action:

- current board object, color, size, border and symmetry summaries;
- previous observed transition;
- action frequencies and diversity from prior steps;
- score, level and valid-action mask.

## Game-disjoint result

| Metric | Result |
|---|---:|
| Model top-1 | 47.21% |
| Repeat-last | **63.93%** |
| Mean game delta | -11.90pp |
| Game W/T/L | 1 / 0 / 13 |
| Game-cluster 95% CI | [-31.87pp, -3.34pp] |

The single positive game was `sb26`; the other 13 games regressed. This is a
systematic negative result, not noise.

## Decision

Reject the production behavioral-twin line for the current data.

- Do not train a Qwen LoRA behavioral twin.
- Do not use a learned action classifier as a local counterfactual policy.
- Do not infer hidden score from these traces.
- Do not create or request a dev candidate.

The production action policy depends on information not recoverable from the
available board/history projection, or on reasoning dynamics that a simple
state classifier cannot clone. The current pre-action logs are insufficient
for a credible local policy surrogate.

Evidence:

- `research/ARC3_PRODUCTION_ACTION_TWIN_GATE_20261031.md`
- `research/ARC3_PRODUCTION_ACTION_TWIN_GATE_20261031.json`
- `research/experiments/plans/arc3_production_action_twin_gate_prereg.json`
