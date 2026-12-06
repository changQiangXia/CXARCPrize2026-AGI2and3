# ARC3 tree untried-action gate audit

Recorded:

- UTC: `2026-10-30T12:54:15Z`
- UTC+8: `2026-10-30T20:54:15+08:00`

## Hypothesis

An action previously observed from the same visible board can be excluded
from the tree advisor's top-two candidates. If true, the advisor would spend
less of the deployed model's exploration budget on repeated no-op actions.

The decision rule was nondegradation on the same 134-state denominator: the
gate must preserve both top-one hits and top-two hits. Losing any top-two hit
is a kill, because the production interface supplies two candidates and the
tree model's main safety property is complete top-two recall.

## Method

- Source records:
  `datasets/arc3_public_noop_direction_v1/records.jsonl`;
- 134 exact no-op states from 6 official-public games;
- source events:
  `external/tufa_duck_example_run/events`;
- tree OOF:
  `research/ARC3_COUNTERFACTUAL_DIRECTION_EFFECT_TREES_V4_CV.json`;
- tried actions were reconstructed separately for every
  `(level, exact visible board)` from earlier action events;
- the action that produced the current no-op is included in the tried set;
- every record's event board matched the dataset board exactly;
- `attempt_1` and the production candidate were not modified.

The audit compares:

1. full tree top-two advice;
2. abstain when the full top-two set contains only previously tried actions;
3. filter the displayed top-two set down to previously untried actions;
4. accept advice only when the tree top-one action was previously untried.

## Result

| Policy | Accepted | Top-1 hits | Top-2 hits | Same-denominator conclusion |
|---|---:|---:|---:|---|
| full tree | 134 | 122/134 | 134/134 | control |
| abstain on empty intersection | 132 | 121/134 | 132/134 | loses 2 top-two hits |
| filter to untried actions | 132 | 121/134 | 126/134 | loses 8 top-two hits |
| top-one-untried gate | 116 | not comparable* | 116/134 | rejects 18 beneficial states |

`*` The top-one-untried conditional accuracy is `105/116`, but rejecting a
state is not a valid top-one success for the same-denominator comparison.

The filter loses top-two hits in `ar25` (4), `m0r0` (2), and `wa30` (2).
Examples include `SPACE`, which was observed and tried at the same visible
board earlier but was still a positive control action later. This falsifies
the assumption that equal visible boards imply equal hidden state.

## Decision

Reject the gate. Keep the v4 top-two advisor unchanged.

This is a useful transferable lesson: exact visible-state history is evidence
of what happened, not a proof that the same action will remain ineffective.
The gate should not be reintroduced merely to reduce activation frequency.

## Artifacts

- `src/audit_arc3_tree_untried_gate.py`
- `tests/test_audit_arc3_tree_untried_gate.py`
- `research/ARC3_TREE_UNTRIED_GATE_AUDIT_20261030.json`
- `research/experiments/arc3_tree_untried_gate_ledger.json`

No Kaggle dev push, kernel run, or scoring submission was performed.
