# ARC2 Koushik V1 Astra Expert Version 4 score analysis

Recorded:

- UTC: `2026-11-02T05:07:54Z`
- UTC+8: `2026-11-02T13:07:54+08:00`

## Observed result

`ARC2 Koushik V1 Astra Expert - Version 4` scored `28.47`.

- submission ref: `57851955`;
- kernel:
  `intoxicatinglips/arc2-koushik-v1-astra-expert`;
- kernel version: `4`;
- notebook SHA-256:
  `57561747776f4ab647b53a741a38fbaf7fbe18a9222012e05fdc925126272afd`;
- public-source control: `33.89`;
- observed drop versus the control: `-5.42`.

## What the result means

The score does not support the source control's `33.89` as an expected value.
It matches the independent seed-0 local measurement almost exactly:

| Arm | Score |
|---|---:|
| Version 4 online | 28.47 |
| local NVARC seed 0, KGMoN top-2 | 28.4722 |
| public repeated original-family observations | 28.47, 28.47, 28.89, 29.72, 30.56 |
| public source maximum, single draw | 33.89 |

The most defensible interpretation is:

1. `33.89` was an unusually favorable seed/runtime draw.
2. The scoring run reproduced a typical original-family draw around `28.5`.
3. Astra's replicated public-evaluation `+0.833` was not visible in this
   hidden scoring run.
4. The result is consistent with prior public evidence: Astra-enabled V21
   tied its pre-Astra V20 observation at `32.64`, so the expert gain is sparse
   and can be dwarfed by model-seed and runtime variance.
5. Dual-pass families remain more stable in public observations, but their
   observed scores still center near `31-32`, not `33.89`.

## Candidate implications

This run increases the value of postprocessors that add information outside
the stochastic neural candidate pool. The newly audited connector-assembly
expert is independent of TTT seed, model confidence and KGMoN ranking.

On the frozen full public replay:

| Arm | Percentage |
|---|---:|
| pre-connector submission | 28.1944 |
| connector attempt-2 override | 29.0278 |
| paired delta | **+0.8333** |

The connector expert changed only `cbebaa4b:0` and `cbebaa4b:1`; both old
`attempt_2` grids were wrong and both replacements were exact. Existing
`attempt_1` values changed on zero outputs.

## Score-variance conclusion

Further optimization should not treat a single `33.89` lineage score as the
expected hidden score. Candidate selection should combine:

- a stable neural family around the observed `28-32` range;
- sparse deterministic experts that are exact on all demonstrations;
- matched local A/B replay with attempt-1 preservation;
- remote dev only as a final integration check, not as a high-resolution
  model-selection surface.
