# ARC3 Prompt Budget Enhancement

Recorded: `2026-10-26T10:05:00Z`

## Problem

The cache-safe playbook had a fixed prompt budget, but rendered facts before the
current plan. When fact claims and evidence references filled the budget, the
old blind truncation could remove the plan entirely.

A synthetic reproducer with six long verified facts and one critical plan under
a 900-character block produced a 899-character output that contained no plan.
The footer remained present, so the loss was otherwise silent.

## Enhancement

Revision 4 changes prompt assembly without changing the prompt cap:

- current plan is emitted immediately after the fixed instructions;
- ranked facts are emitted highest priority first;
- each verified fact displays at most three evidence IDs, followed by a
  `+N` omitted count;
- a fact line is emitted only if the full section plus footer fits;
- low-priority facts are dropped explicitly rather than truncating the plan;
- the footer is always preserved;
- the trim-time effect digest is added only when space remains.

The action interface, action policy, scheduler, model, and serving stack are
unchanged.

## Telemetry

Evidence-loop metrics now record:

- `playbook_fact_prompt_lines_rendered`;
- `playbook_fact_prompt_lines_dropped`;
- `playbook_fact_prompt_evidence_refs_omitted`.

Stage-0 requires the schema and reports the counts. A dropped line is now an
observable compaction decision, not an untracked truncation side effect.

## Kill criteria

- the plan is still absent from a rendered playbook;
- footer preservation fails;
- rendered playbook size exceeds the configured cap;
- stable game-scope or supported facts are dropped ahead of lower-priority
  facts;
- prompt drops rise without a completed-level directional gain.

## Artifacts

Treatment:

- bytes: `649386`;
- SHA-256:
  `d74cd0f80d765cc0c84c484cdaf033916e20d7143c4d9320a541973c34272a4e`.

Control:

- bytes: `648902`;
- SHA-256:
  `d4dc882c5a690fce2ea37546607b8a383567727423e27bf327e382cca44bb6d6`.

No-op guard candidate:

- bytes: `649164`;
- SHA-256:
  `828872b16d0675cf3232fdc0fe3a378592981e875f2be82da94d6d68531e347a`.

## Claim boundary

This is a deterministic prompt-integrity fix with local tests only. It has no
remote dev result or hidden-score evidence.
