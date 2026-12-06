# ARC3 Playbook Retention Enhancement

Recorded: `2026-10-26T09:25:00Z`

## Enhancement

The cache-safe evidence playbook previously kept the last N active facts in
insertion order. A long-running game could therefore evict:

- an earlier `scope=game` fact that remains valid across levels;
- a repeatedly reinforced fact that has more support than newer one-off facts.

Revision 2 replaces last-N selection with deterministic bounded ranking:

```text
game-scope priority
  > support_count
  > created_level
  > insertion recency
```

The prompt limit is unchanged. This changes which facts survive truncation, not
the number of facts injected or the action interface.

## Why this is safe

- no new action constraint;
- no new tool;
- no scheduler or serving change;
- no model or training change;
- the same maximum prompt characters and fact counts are retained;
- level-local facts still demote on level/RESET boundaries;
- unsupported `VERIFIED` facts are still rejected;
- retracted facts remain inactive.

## Telemetry

Each evidence-loop metrics file now records:

- `playbook_fact_ranking_candidates`;
- `playbook_durable_fact_selections`;
- `playbook_fact_ranking_rescues`.

A ranking rescue means that a selected fact would have been excluded by the old
last-N policy. This distinguishes an active retention policy from an inert one.

## Falsification and kill criteria

The mechanism is considered non-inert only when a remote or replay run reports:

- at least one ranking candidate beyond the prompt limit;
- at least one durable or supported fact retained beyond the old last-N set.

Kill the retention change if:

- durable facts crowd out the current plan or more recent contradicting facts;
- ranking rescues increase prompt fallbacks or malformed playbooks;
- a stable control loses a level;
- there is no completed-level directional gain after matched passes.

The first and second facts remain observable from Stage-0 telemetry. The score
criteria require matched passes and cannot be inferred from one run.

## Artifacts

Retention revision treatment:

- bytes: `647614`;
- SHA-256:
  `6edf266eb2e8ada3c77697386590b9acffb5b40ce09cc0ff9bdc4294007f9cb6`.

Retention revision control:

- bytes: `647130`;
- SHA-256:
  `befd49a54e5f19b3d559eb574df612ed1bbf60f408bfa77c5443fc9ce2d2255a`.

Retention revision no-op guard branch:

- bytes: `647392`;
- SHA-256:
  `5fc22b9ba39d6c7a66c47522b906ff4326e886304bab62b79c4d6a5e1a636946`.

The treatment and control still differ only in cells `[0, 30]`. The guard
branch changes only the no-op guard switch relative to the treatment profile.

## Claim boundary

This is a locally validated retention-policy improvement. It has no remote dev
result or hidden-score evidence.
