# ARC2 anchored adapter novelty

Recorded:

- UTC: `2026-11-01T05:14:00Z`
- UTC+8: `2026-11-01T13:14:00+08:00`

Status: `two_case_replay_passed_independent_panel_pending`

## Mechanism

The original adapter-diversity selector trusts the first lower-ranked adapter
grid that is absent from the complete base pool whenever the primary top-1 is
sufficiently supported. It does not check how the adapter's own top-1 relates
to that primary answer.

Both successful development cases share a stronger structure:

1. adapter top-1 exactly equals primary A top-1;
2. adapter rank 2 is a novel grid absent from the base pool;
3. adapter rank 2 is the exact truth.

| Output | Adapter top-1 | Truth adapter rank | Outcome |
|---|---|---:|---|
| `31f7f899_0` | equals primary top-1 | `2` | gain |
| `8f3a5a89_0` | equals primary top-1 | `2` | gain |

The anchored gate therefore requires model agreement on the incumbent anchor
before spending attempt 2 on model diversity.

## Replay

The anchored selector was replayed on both existing fixed adapter panels:

| Panel | Control task score | Anchored score | Delta | Gains | Losses |
|---|---:|---:|---:|---|---|
| pilot 8 | `2.8333/8` | `3.8333/8` | `+1.0000` | `31f7f899_0` | none |
| confirmation 16 | `5.0000/16` | `6.0000/16` | `+1.0000` | `8f3a5a89_0` | none |

Both panels changed exactly one output and preserved every known exact output.
The two development gains are reproduced by the anchored rule.

As an additional source-level stress, the independently generated NVARC seed
pools were used as adapter proxies against the local base pool:

- seed 0: zero output losses, zero gains;
- seed 1: zero losses, gained `8f3a5a89_0`.

Before the primary-support binding fix, the same proxy changed `36a08778_1`
and lost an exact attempt 2. The fixed selector now binds the 75% support gate
to the primary A top-1 that the finalizer actually pins, eliminating that
regression.

## Claim boundary

These panels were already used during adapter development, so this replay
proves rule preservation, not independent generalization. The next gate is the
fixed public 16-task eligibility panel:

`research/arc2_adapter_tail_public16/panel_manifest.json`

It requires at least one exact gain outside `31f7f899_0` and `8f3a5a89_0`,
zero known losses, unchanged attempt 1, complete task coverage and no timeout.

## Artifacts

- selector implementation:
  `src/arc2_anchored_diversity_selector.py`;
- replay:
  `src/audit_arc2_anchored_adapter_novelty.py`;
- machine report:
  `research/ARC2_ANCHORED_ADAPTER_NOVELTY_20261101.json`;
- candidate shell:
  `kaggle_kernels/candidate_arc2_d4_adapter_anchored_astra/`;
- candidate authorization:
  push/dev/scoring all false.
