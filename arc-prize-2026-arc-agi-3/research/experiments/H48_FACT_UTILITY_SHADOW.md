# H48: Fact-Utility Shadow Ranking

Registered and completed: `2026-10-26`

## Hypothesis

Per-fact downstream effects can eventually support more nuanced retention, but
the current sample is too small to change live fact ordering.

## Shadow policy

- count only known `PBxxxx` facts;
- positive: gameplay change or level completion;
- negative: no-op or HUD-only;
- smoothed rate `(positive+1)/(positive+negative+2)`;
- eligibility: at least 3 citations and 2 observed effect turns;
- always mark `behavior_change_applied=false`.

## Verification

- unknown fact IDs are excluded and counted separately;
- one citation gives a shadow score but no eligibility;
- three positive citations make the fact eligible;
- live ranking remains unchanged;
- base and Kaggle Python suites pass `503/503`.

## Decision

Keep as observation-only revision-13 telemetry. No remote or score claim exists.
