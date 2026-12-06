# ARC-AGI-2 Submission 57568963 Post-Score Analysis

Checked at:

- UTC: `2026-10-24T14:49:14Z`
- UTC+8: `2026-10-24T22:49:14+08:00`

## Receipt

- Competition: `arc-prize-2026-arc-agi-2`
- Submission ref: `57568963`
- Kernel: `intoxicatinglips/arc2-nvarc-adaptive-candidate`
- Kernel version: `3`
- Status: `COMPLETE`
- Public score: **`29.03`**
- Public rank: **`1667 / 3269`**, approximately top `51.0%`
- Private score: not yet available

Leaderboard snapshot:

`research/leaderboard_snapshots/arc-prize-2026-arc-agi-2-publicleaderboard-2026-10-24T14:49:27.csv`

## What the score means

The score is exactly the public leaderboard median (`29.03`). Thirty-three
other teams have the same displayed score, so this is a common plateau rather
than a differentiated result.

Current public score cutoffs:

| Band | Score | Gap from 29.03 |
|---|---:|---:|
| Top 25% | 30.97 | +1.94 |
| Top 10% | 31.81 | +2.78 |
| Top 5% | 32.64 | +3.61 |
| Top 2% | 40.56 | +11.53 |
| Top 1% | 57.22 | +28.19 |
| Best | 88.06 | +59.03 |

The result is functional but not competitive for the stated silver target.
The distance to the top 10% is not enormous, but the top public scores show
that later solutions moved far beyond the 33.89 lineage used as our starting
point.

In particular, the `mikelou1` account now appears at rank `12` with `69.72`.
That is not the same result as the old `33.89` notebook family. Treating our
candidate as a small extension of `33.89` is no longer a sufficient strategy.

## Comparison with local evidence

The complete local 120-task A+B replay selected `32.333` task units, or
`26.944%`, with `164/172` selected candidate coverage.

The public score is `+2.086` points above the local replay. This does not
establish a public gain because the local evaluation tasks and hidden public
test tasks differ. It does show that the submission was structurally valid and
not a fallback-zero result.

The two archived seed passes were:

- seed0 top-2: `28.472%`;
- seed1 top-2: `26.528%`;
- local gated rank fusion: `30.556%`.

The public `29.03` is close to the seed0 result and below the local rank-fusion
estimate. A reasonable, still unproven, interpretation is that the public
run behaved more like a single-pass/partial adaptive allocation than the full
idealized local two-pass fusion.

## Main failure hypotheses

1. **The starting solution is stale.** The 33.89 notebook is not near the
   current frontier; the same author now reaches 69.72.
2. **The rank-fusion gain is local-only.** Its local `+0.833` has bootstrap
   95% CI `[0, 2.083]`, so even locally it is not strongly separated from
   noise. Hidden transfer is not established.
3. **Adaptive scheduling may not cover enough tasks.** The official rerun has a
   fixed wall-clock budget; cheaper-first scheduling can leave expensive or
   weakly covered tasks on explicit fallbacks. Hidden allocation logs are not
   exposed.
4. **Per-task TTT may not transfer uniformly.** Hidden tasks can differ in
   required adaptation and enough training signal may not be available within
   the selected per-task budget.
5. **The common 29.03 plateau may be baseline-dominated.** Exact ties across
   many teams are consistent with a widely shared base pipeline rather than
   our adaptive selection being fully differentiated.

## Decision

Do not resubmit this candidate or spend the next slot on another small selector
threshold change.

The next ARC2 candidate must:

- use a current high-score public architecture rather than the stale 33.89
  lineage;
- preserve a strict exact-source control;
- improve hidden-run task coverage before adding another postprocessor;
- use per-task TTA/rank fusion only when its local paired evidence is robust;
- target at least the top-10% public cutoff as an intermediate milestone, not
  only local replay improvement.

No per-task hidden diagnostics are currently available, so the exact share of
fallback, skipped, or undertrained hidden tasks cannot be claimed.

