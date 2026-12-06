# ARC3 adaptive-floor v1 online score 23.40

Recorded at `2026-10-30 00:33 Asia/Shanghai`.

## Authoritative receipt

- submission ref: `57746633`
- candidate: `intoxicatinglips/arc3-memory-v3-adaptive-floor`
- notebook SHA-256:
  `696f82dd71b34a79c4a77317e20ca06f39e13976e7b4e028008bcdc950910c26`
- submitted: `2026-10-28 19:05:12.770 UTC`
- status: `COMPLETE`
- public score: **23.40**

Earlier project records conflated this result with a separate zero-score
submission. The authoritative identities are:

- `57676764`, v13 evidence-loop trimfix: **0.00**;
- `57746633`, adaptive-floor v1: **23.40**.

The two failures must be analyzed separately.

## Comparison

| Candidate | Public score | Delta vs best |
|---|---:|---:|
| memory-v3 `57567132` | **30.23** | 0.00 |
| safe-v3 `57641741` | 27.83 | -2.40 |
| D-prime `57514138` | 25.78 | -4.45 |
| **adaptive-floor v1 `57746633`** | **23.40** | **-6.83** |
| v14 `57709835` | 19.63 | -10.60 |
| v13 `57676764` | 0.00 | -30.23 |

The adaptive score is materially below the best observed submission, but the
online comparison is not a matched pair: only adaptive-floor was rescored on
this run.

## Local result mismatch

Recorded local `dev_default_10`:

- startup control: `67.493` mean, 58 levels, 3 full wins;
- adaptive-floor: `77.801` mean, 63 levels, 6 full wins;
- treatment-control RHAE: `+10.309`;
- treatment-control levels: `+0.5` per-game mean, `+5` total;
- game W/T/L: `4/3/3`;
- game-cluster bootstrap 95% CI: `[-7.394, +29.813]`;
- evaluator verdict: `inconclusive`.

The local gain was already statistically weak. Online moved in the opposite
direction, so this candidate is a concrete sign-reversal example for the local
proxy, not a reason to reinterpret the local result as a pass.

## What actually activated

Local dev telemetry confirms that adaptive-floor was behaviorally active:

- adaptive controller installed and vision/drain patches applied;
- circuit breaker did not trigger;
- of 573 comparable recorded requests, 511 selected a budget below the static
  ceiling;
- 92 selected an image scale below 10x;
- all ten games emitted adaptive telemetry;
- the minimum selected context budget was `65,536` tokens.

Therefore this was not a passive sizing layer.

## Likely failure contributors

The hidden rerun logs and per-game scores are unavailable. In descending order
of confidence:

1. **Ten-game public overfitting.** The local improvement was concentrated in
   a few games and the game-cluster interval crossed zero.
2. **Behavior-changing context compaction.** Lower budgets and drain windows
   change what evidence remains visible; they can alter future actions and
   cannot be evaluated as if the original trajectory were preserved.
3. **Image-resolution loss.** Runtime downscaling from 10x to as low as 4x can
   remove small HUD, icon, click-target, or animation details in dense games.
4. **Different hidden scheduling pressure.** The hidden run starts the full
   game set with a fixed aggregate budget; dynamic per-game allocation can
   starve games that the ten-game dev panel never stresses.
5. **Single-run hidden variance.** The candidate is below 30.23 by 6.83, but
   one scoring draw is still noisy; this uncertainty does not justify another
   scoring attempt with the same mechanism.

## Decision

Adaptive-floor v1 is **online-rejected** as a finalist.

- Do not submit its adaptive descendants unchanged.
- Keep H70/H71's de-adapted, startup-hardened memory-v3 path as the low-risk
  rescue lineage.
- Test H77 rule-only memory before stacking dynamic context or extra guards.
- H80's exact no-op guard is low priority because its actionable scope starts
  at level 2 and cannot address level-1 zero-score runs.
- H79 remains deferred until H77/H73/H74 pass independently.

The next useful information must come from a matched de-adapted branch, not
from another unpaired scoring submission.
