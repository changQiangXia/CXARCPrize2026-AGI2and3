# ARC3 Latest-Evidence Rendering

Recorded: `2026-10-26T10:30:00Z`

## Problem

Verified facts cap displayed evidence references to three IDs, but the previous
renderer took the first three after lexical sorting. For a reinforced fact with
`T000001..T000005`, that displayed the oldest evidence and hid the newest
revalidation evidence.

## Enhancement

Revision 6 keeps stored evidence immutable and changes only prompt rendering:

- numeric evidence IDs are ordered by recency;
- a verified fact displays the latest three IDs;
- the active delta displays the latest two IDs;
- omitted evidence is still summarized as `+N`;
- fact-level evidence remains available through the lossless store.

No fact is rejected, deleted, or rewritten by this renderer change.

## Validation

- a fact supported by `T000001..T000005` renders
  `T000003,T000004,T000005`;
- `T000001/T000002` are omitted from the shown tuple while their count remains
  represented;
- malformed non-`T` tokens do not outrank numeric evidence IDs;
- prompt and delta budgets remain unchanged;
- base and Kaggle Python suites pass `500/500`.

## Kill criteria

- stored evidence changes when only rendering changes;
- older IDs displace newer IDs;
- omitted counts fail to account for hidden IDs;
- prompt length exceeds its configured cap;
- no completed-level directional gain after matched passes.

## Artifacts

Treatment:

- bytes: `650114`;
- SHA-256:
  `095fd4dad56897145a651a86e64fb9d0b31c4237c1988f9279c2210fcb6d45aa`.

Control:

- bytes: `649630`;
- SHA-256:
  `626169d9bcde2d2a85f2febf7d38bfa9323405dbfbb7afa624ba284699db3f26`.

No-op guard candidate:

- bytes: `649892`;
- SHA-256:
  `9b8d2a07a8e6c468c2e386ce825b060d781a181e478247d2710c1c353f2c554e`.

## Claim boundary

This is a deterministic evidence-display quality fix with local tests only. It
has no remote or hidden-score evidence.
