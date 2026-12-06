# ARC-AGI-3 Memory-v3 Submission Post-Score Analysis

Checked at:

- UTC: `2026-10-24T14:49:14Z`
- UTC+8: `2026-10-24T22:49:14+08:00`

## Receipt

- Competition: `arc-prize-2026-arc-agi-3`
- Submission ref: `57567132`
- Kernel: `intoxicatinglips/arc3-franzen-memory-candidate`
- Kernel version: `3`
- Status: `COMPLETE`
- Public score: **`30.23`**
- Public rank: **`650 / 4770`**, approximately top `13.63%`
- Private score: not yet available

Leaderboard snapshot:

`research/leaderboard_snapshots/arc-prize-2026-arc-agi-3-publicleaderboard-2026-10-24T14:49:28.csv`

## Improvement over the prior candidate

The prior D-prime submission `57514138` scored `25.78`. Memory-v3 improves by
**`+4.45` points**.

This is a substantive improvement and confirms that the exact Franzen base +
solved-level memory is materially healthier than the previous D-prime run.
However, the two submissions differ by more than memory alone:

- D-prime scheduler removed;
- solved-level memory added;
- launcher/runtime differences;
- different stochastic run.

The score therefore does not isolate the causal memory uplift.

## Comparison with the memory family

Public same-family observations:

- `lalalia9` memory-only v1: `31.46`;
- `lalalia9` v2, with byte-identical executable cells: `26.70`;
- this candidate: `30.23`.

The three-run range is `26.70-31.46`, mean `29.46`. Our result is above that
small sample mean, but well within its spread.

Against the broader exact-patch archive:

- selected best versions: mean `31.961`, population SD `1.530`;
- repeated copies: mean `25.77`, SD `3.93`.

`30.23` is on the high side of the repeated-copy distribution and below the
selected-best mean. It is a credible good draw from the exact Franzen family,
but not yet evidence of a stable mechanism gain.

## Leaderboard position

The public leaderboard is highly bottom-heavy:

- median: `1.23`;
- top 25% cutoff: `28.06`;
- top 10% cutoff: `30.89`;
- top 5% cutoff: `32.21`;
- top 2% cutoff: `33.55`;
- top 1% cutoff: `35.62`;
- best: `68.91`.

This score is close to the top-10% boundary:

- to top 10%: `+0.66`;
- to top 5%: `+1.98`;
- to top 2%: `+3.32`.

Given same-code score variance of several points, a `+0.66` gap cannot be
treated as a precise development target. We should aim for roughly `+2` points
or a completion-level gain large enough to survive hidden-run noise.

## Why local dev was not a score estimator

The 10-game non-submission dev averaged `49.28`, won one game, used `1,246`
actions, and exercised the memory layer:

- 47 solved levels recorded;
- 48 memory queries;
- 46 rules captured;
- 13 context-trim injections.

The public score is `30.23`, about `19.05` points lower than the dev mean.
That does not indicate a bug: dev used an easier selected 10-game public
subset and short slices, while the submission used the hidden game set and
full scheduling. Dev remains valid for integration, not score prediction.

## Supported conclusions

1. The memory layer installed and remained active.
2. The submission completed normally and produced a real score.
3. The exact Franzen/memory path is clearly better than our previous D-prime
   run.
4. The result is strong enough to be a useful base but not yet a medal-safe
   result.
5. Memory-specific causal gain remains unproven because memory-off control and
   score-level repeats are absent.

## Main risks

- Hidden run variance is larger than the remaining gap to the top 10%.
- The public leaderboard uses only half the hidden games.
- Removing D-prime and adding memory were combined, so attribution is mixed.
- Equality at `30.23` is shared by several teams, indicating a common plateau.
- Dev mean must not be used as a hidden-score expectation.

## Next experiment

Keep memory-v3 frozen as the current best base. The next controlled candidate
should change only one variable:

1. upscale 10 -> 4 with image-token telemetry; or
2. exact base control versus memory-only on the same paired panel;
3. a soft prediction ledger only after the visual-token branch is settled.

Do not combine memory, upscale, and prediction gating in one candidate. A
single 30.23 result is not enough to decide among them.

