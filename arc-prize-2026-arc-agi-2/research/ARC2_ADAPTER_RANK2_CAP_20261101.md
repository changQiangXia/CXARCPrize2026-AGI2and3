# ARC2 adapter novelty rank-2 cap

Recorded:

- UTC: `2026-11-01T06:16:29Z`
- UTC+8: `2026-11-01T14:16:29+08:00`

Status: `shadow_passed_constrained_candidate_rebuilt_confirmation_pending`

## Mechanism

The anchored adapter selector already requires:

1. the baseline `attempt_1` equals primary A top-1;
2. support on the complete A+B pool is at least 75%;
3. adapter top-1 equals the same primary answer;
4. a shape-compatible adapter grid is absent from the complete base pool;
5. only `attempt_2` may change.

The two observed adapter gains, `31f7f899_0` and `8f3a5a89_0`, both use the
novel grid at adapter rank 2. The previous rule would accept the first novel
grid at any lower rank. The new default caps novelty at rank 2, so an adapter
rank-3+ surprise cannot consume the second attempt merely because its top-1
matches the incumbent.

The candidate finalizer also freezes outputs whose pinned primary top-1 has
support equal to the complete observed view count. This avoids unnecessary
attempt-2 churn on a fully supported, already-solved output. The known pilot
and eval16 gains have support `12/16` and `15/16`, so the gate preserves both.

## Replay evidence

On the two fixed development panels, the cap preserves both gains and both
zero-loss results:

| Panel | Control | Rank-2 capped | Gains | Losses |
| --- | ---: | ---: | --- | --- |
| pilot 8 | `2.8333/8` | `3.8333/8` | `31f7f899_0` | none |
| eval16 | `5.0000/16` | `6.0000/16` | `8f3a5a89_0` | none |

On independent NVARC source pools used as adapter proxies against the local
base/control, the cap reduces output churn without changing the solved set:

| Proxy | Unrestricted changes | Rank-2 changes | Gain | Loss |
| --- | ---: | ---: | --- | --- |
| seed0 | 9 | 5 | none | none |
| seed1 | 12 | 2 | `8f3a5a89_0` | none |

This is a precision/risk improvement, not an independent hidden-score claim.
The 24-task D4 confirmation remains the next required gate.

## Rejected extension: two-vote support floor

A further candidate was a minimum of two exact adapter-C votes for the novel
grid. It looked safer on the independent seed proxies, but it failed the
development replay:

- `31f7f899_0` has only `1` adapter-C vote (the earlier `4` included adapter-B
  tail samples, which are not part of the C decision pool);
- the two-vote floor therefore suppresses a known gain.

The support floor was reverted. The rank-2 cap does not rely on cross-pass
support amplification.

## Artifact

- selector: `src/arc2_anchored_diversity_selector.py`;
- candidate builder: `src/build_arc2_anchored_diversity_candidate.py`;
- candidate:
  `kaggle_kernels/candidate_arc2_d4_adapter_anchored_astra/`;
- notebook SHA-256:
  `a8851465f73b2d6e24d1fd6d62257f5b7bdcdc712861c446d08410a2650355e7`;
- machine replay:
  `research/ARC2_ANCHORED_RANK2_SHADOW_20261101.json`.

No Kaggle push, dev run, dataset upload, or scoring submission was performed.
