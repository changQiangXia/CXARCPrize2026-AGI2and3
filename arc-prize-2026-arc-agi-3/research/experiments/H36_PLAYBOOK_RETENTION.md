# H36: Bounded Playbook Retention

Registered and completed: `2026-10-26`

## Hypothesis

Under a fixed playbook prompt limit, retaining facts by `scope=game`, support
count, level, and recency preserves more durable knowledge than selecting only
the last N inserted facts.

## Control

The previous `CacheSafeEvidencePlaybook` selected the last N active facts in
insertion order within each Verified/Assumed bucket.

## Treatment

The playbook applies deterministic ranking before the same bounded selection:

```text
game-scope priority
  > support_count
  > created_level
  > insertion recency
```

Prompt size, fact caps, evidence validation, level demotion, RESET handling,
action policy, scheduler, model, and serving stack are unchanged.

## Evidence

A synthetic contract with seven verified candidates and three prompt slots
retained:

- one `scope=game` fact;
- one reinforced fact with support count `2`;
- the most recent level fact.

Two selected facts would have been evicted by the old last-N policy.

Both Python 3.10 and isolated Kaggle Python 3.12 pass `497/497` tests.

## Telemetry

- `playbook_fact_ranking_candidates`;
- `playbook_durable_fact_selections`;
- `playbook_fact_ranking_rescues`.

The new Stage-0 gate requires these fields on every evidence-loop metrics file.
It reports whether retention is non-inert but does not require a rescue when the
fact set is below the prompt limit.

## Decision

Keep locally in revision 2 of the cache-safe treatment. Do not claim a score
gain. Remote validation and matched score evidence remain absent.
