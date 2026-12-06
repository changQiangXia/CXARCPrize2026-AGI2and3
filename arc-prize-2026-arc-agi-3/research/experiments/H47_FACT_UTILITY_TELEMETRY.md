# H47: Per-Fact Utility Telemetry

Registered and completed: `2026-10-26`

## Hypothesis

Fact-level citation/effect counters will identify which playbook entries
actually help before any adaptive fact-ranking policy is enabled.

## Treatment

Record citations and downstream action, transition, gameplay, level-complete,
and no-op/HUD outcomes for each `PBxxxx`, bounded to the 64 most recently cited
facts.

## Non-goals

- no fact ranking change;
- no automatic retraction from observed failures;
- no action constraint;
- no score claim from an empty or small sample.

## Verification

- `PB0001` citation with one gameplay change increments the expected counters;
- no level completion leaves that counter at zero;
- Stage-0 requires the `fact_usage` object;
- empty fact usage remains valid;
- base and Kaggle Python suites pass `503/503`.

## Decision

Keep as observation-only revision-12 telemetry. No remote or score claim exists.
