# ARC3 Playbook Update Hygiene

Recorded: `2026-10-26T10:40:00Z`

## Problem

Playbook updates had three avoidable normalization issues:

- claims differing only by case could create duplicate active facts;
- newly stored evidence IDs could contain duplicates;
- retracting an already inactive fact was counted again as accepted instead of
  redundant.

These issues could waste prompt slots, inflate support counts, and make
adoption telemetry misleading.

## Enhancement

Revision 7 normalizes the update path:

- whitespace is collapsed before claim comparison;
- active-fact deduplication is case-insensitive within the same scope;
- evidence IDs are uppercased, trimmed, and deduplicated before storage;
- empty claims are rejected defensively;
- an active retraction counts once as accepted;
- repeated retraction counts as redundant and does not create a new update;
- the existing `redundant`, `reinforced`, and `rejected` counters now account
  for all update branches consistently.

No action, scheduler, model, or serving behavior changes.

## Validation

- `stable rule` and `STABLE   RULE` merge into one fact;
- the merged fact remains verified and increases `support_count`;
- duplicate evidence IDs are stored once;
- second retraction of the same fact reports `accepted=0`, `redundant=1`;
- full base and Kaggle Python suites pass `500/500`.

## Kill criteria

- two active facts differ only by claim case and scope;
- duplicated evidence IDs persist for a new fact;
- a repeated retraction is counted as a new accepted transition;
- rejected/redundant telemetry disagrees with returned update counts;
- stable facts regress under normalization.

## Artifacts

Treatment:

- bytes: `650266`;
- SHA-256:
  `595b950bb1f7507f58531965f1c1a2089c59dbca8143ca97ed9a7495d6ba164c`.

Control:

- bytes: `649782`;
- SHA-256:
  `f6bdbff2d6a956c3823ffcdb11bf514f0af083707f944c4ca32d58f9846990c8`.

No-op guard candidate:

- bytes: `650044`;
- SHA-256:
  `1fc95ef50e5b3908fd3578fb591faab707587973ba6422276e29a19c3abc520e`.

## Claim boundary

This is a deterministic update-normalization and telemetry fix with local tests
only. It has no remote or hidden-score evidence.
