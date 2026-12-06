# ARC3 Fact-Utility Shadow Ranking

Recorded: `2026-10-26T11:40:00Z`

## Purpose

The per-fact utility table exposed citations and downstream effects, but did not
produce a candidate ranking. This enhancement computes a shadow ranking while
explicitly keeping the live playbook order unchanged.

## Treatment

Only fact IDs that exist in the playbook are admitted into utility accounting.
For each known fact:

```text
positive_turns = turns with gameplay change or level completion
negative_turns = turns with no-op or HUD-only effect
smoothed_success_rate = (positive_turns + 1) / (positive + negative + 2)
eligible_for_future_ranking =
  citations >= 3 and observed_effect_turns >= 2
```

Every shadow entry includes:

- `smoothed_success_rate`;
- `observed_effect_turns`;
- `eligible_for_future_ranking`;
- `behavior_change_applied: false`.

Unknown/hallucinated `PBxxxx` references are counted separately and do not enter
the utility table.

## Safety

- live prompt order is unchanged;
- no fact is promoted or demoted;
- no action is constrained;
- low-sample facts are not eligible;
- Stage-0 rejects shadow entries that claim a behavior change.

## Validation

- one known citation produces a score but is not eligible;
- three positive citations make the shadow fact eligible;
- `behavior_change_applied` remains false;
- an unknown `PB9999` reference increments `unknown_fact_refs` without entering
  `fact_usage`;
- base and Kaggle Python suites pass `503/503`.

## Artifacts

Treatment:

- bytes: `653078`;
- SHA-256:
  `8b46fb85f69eda05a6a1980e7704d76d743244e3e49de4dd17f42867c9ad26ef`.

Control:

- bytes: `652594`;
- SHA-256:
  `b7e8fa1a78b3ce2022945b89c061896eddf3d1fc23a67ecb6a458a0c0fe979d5`.

No-op guard candidate:

- bytes: `652856`;
- SHA-256:
  `e4dd8e890f4f89675b57f5076dfaf7a1ef2d0768e08d1d0504327efd9d2d5694`.

## Claim boundary

This is shadow telemetry only. No live ranking change or score claim exists.
