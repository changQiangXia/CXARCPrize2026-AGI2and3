# ARC2 lightweight selector and repair rejections

Recorded: `2026-11-01T06:00:00+08:00`

## Tri-ranker vote

Tested a zero-inference selector combining the top-two candidates from:

- KGMon;
- full-probmul;
- beam score.

On the public local candidate pool it produced:

```text
control: 27.778
tri-vote: 26.944
delta: -0.833
```

It gained `7ed72f31_0` but lost the correct incumbent behavior for
`0934a4d8_0` and `36a08778_1`. Reject.

## Near-duplicate diversification

When KGMon top-1/top-2 were near-identical, replacing `attempt_2` with the
next more diverse candidate was tested at fixed pixel-difference caps. No cap
produced a net gain; the `1%` cap lost
`4c3d4a41_1` and `8e5c0c38_1`.

## Structural postprocessors

Global symmetry closure, translation-period closure, local exact-context
lookup, and cell-patch KNN repair all produced no exact gain on the public
panel. Several caused output losses, so none is eligible for candidate
integration.

## Decision

Do not stack these mechanisms onto Koushik v1 + Astra. The only currently
supported lightweight addition is the sparse Astra expert, and its dev must
first complete successfully.

## Vote-first aggregation from the cross-case skill

The AIMO3 skill card reports that vote share should lead and confidence should
be a tie-breaker. The analogous zero-GPU audit was run on both archived NVARC
public seeds and their pooled candidate set.

| Policy | Seed 0 | Seed 1 | Pooled |
| --- | ---: | ---: | ---: |
| incumbent `score_kgmon` | `28.472` | `26.528` | `29.444` |
| count first, augmented-NLL tie-break | `28.056` | `25.556` | `26.806` |
| count first, beam-score tie-break | `27.361` | `23.472` | `24.722` |
| count only | `26.389` | `22.639` | `25.556` |

Count-first loses incumbent exact outputs in every view. For example, seed 0
count/NLL loses `4a21e3da_1` and `d35bdbdc_1`; pooled count/NLL loses those
outputs plus `36a08778_1`, `8e5c0c38_0`, `a6f40cea_0`, and `b5ca7ac4_0`.

Reject vote-first selection. In ARC-AGI-2, the augmented likelihood component
of `score_kgmon` is not merely a noisy confidence tie-breaker; removing its
weight changes which exact candidates survive.

See `/root/autodl-tmp/SKILL_TRANSFER_DEEP_PASS_20261101.md` for the broader
second-pass transfer audit.
