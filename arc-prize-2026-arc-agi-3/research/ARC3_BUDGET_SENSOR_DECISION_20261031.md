# ARC3 budget-sensor decision

Recorded:

- UTC: `2026-10-31T07:05:00Z`
- UTC+8: `2026-10-31T15:05:00+08:00`
- Competition: `arc-prize-2026-arc-agi-3`

## Mechanism

A visible border gauge can be identified without a game id by finding a
contiguous same-colour run in the outer eight rows/columns whose longest
contiguous length shrinks approximately linearly with actions.

The sensor is read-only and consumes only:

- frame pixels;
- actions observed in the current level attempt.

It does not receive game ids, mechanic source, reference solutions, or scorer
baselines.

## Parametric validation

Command:

```bash
external/arc-agi-parametric-25/.venv/bin/python \
  -m src.audit_arc3_budget_sensor --seeds 10000 10001 10002
```

Results across 75 game-seed units:

- 54 route counters detected;
- 53 confirmed by same-level repeated-action depletion to `GAME_OVER`;
- the only unconfirmed case is a `2d8d` variant whose gauge bottoms out at a
  stable 10-pixel floor rather than zero;
- no route-counter game was a pure visual false positive;
- 1,502 prefix estimates;
- mean per-game MAE `0.799`;
- `96.15%` within one action and `97.98%` within two actions overall;
- with confidence `>=0.75`, 1,291 estimates, mean per-game MAE `0.663`,
  `98.65%` within one and `99.42%` within two.

This establishes that, when the gauge is visible and has been observed for
several actions, it is usually an action meter and its remaining-action slope
is measurable.

Full report:
`research/ARC3_BUDGET_SENSOR_AUDIT_20261031.md`.

## Public prospective exposure

The same detector, restricted to the first 12 frames of an attempt, was run
retrospectively over 231 recorded public event files:

- 1,186 attempts with at least five frames;
- 61 first low-budget triggers (`5.14%`);
- trigger definition: estimate `<=10`, confidence `>=0.75`;
- 31 triggered attempts subsequently ended in `GAME_OVER`;
- median `9` actions remained after the first trigger;
- mean post-trigger adjacent-action exact repeat rate `0.509`;
- four triggers underpredicted the remaining horizon by more than two actions.

The detector fires on the real public gauges in `ar25`, `sc25`, `tu93`,
`vc33`, `wa30`, and binary games `sp80`/`tn36`. It does not fire throughout
the public runs of `re86`, `sb26`, or `tr87`.

Full report:
`research/ARC3_BUDGET_SENSOR_PUBLIC_20261031.md`.

## Exact low-budget decision dataset

Recorded public events were replayed against the exact official-public
environments. At high-confidence low-budget states, primitive controls were
counterfactually probed from copied engine states.

- event files scanned from trigger set: 43;
- low-budget states seen: 393;
- unique exact states retained: 188;
- games: `ar25`, `ls20`, `sc25`, `sp80`, `tu93`, `wa30`;
- replay errors: 0;
- probe errors: 0;
- training allowed: false.

Dataset:
`datasets/arc3_public_low_budget_v1/`.

## Closed-loop prompt pilot

Eighteen states were selected: high, middle, and low positive budget for each
of six game-level combinations. Four arms used the same checkpoint, greedy
decoder, parser, fallback, state, and environment:

- `base`;
- `neutral` prompt-length control;
- `budget_fact`;
- `budget_urgent`.

### Base Qwen3-1.7B

| Arm | Completions |
|---|---:|
| base | `0/18` |
| neutral | `0/18` |
| budget_fact | `1/18` |
| budget_urgent | `0/18` |

The only success was `ar25` level 6 at an estimated six remaining actions:

- base/neutral chose six `UP` actions and exhausted the budget;
- budget-fact chose `DOWN, DOWN, DOWN` and completed level 6;
- the recorded continuation at that exact state was also `DOWN, DOWN, DOWN`.

This is a useful qualitative example, but one isolated state cannot support a
candidate.

### Fine-tuned local action advisor

The same 18 states were repeated with
`models/arc3_qwen3_1_7b_action_advisor_final_merged`.

| Arm | Completions |
|---|---:|
| base | `2/18` |
| neutral | `2/18` |
| budget_fact | `2/18` |
| budget_urgent | `2/18` |

All four arms produced identical trajectories. The budget line therefore had
zero behavioral effect on the action model that is most relevant among the
available local proxies.

Artifacts:

- `research/ARC3_BUDGET_ROLLOUT_QWEN_20261031.md`
- `research/ARC3_BUDGET_ROLLOUT_ADVISOR_QWEN_20261031.md`

## Decision

1. The visual budget sensor is technically real and sufficiently accurate for
   observational use.
2. A **static prompt-only budget reminder** is rejected:
   - one weak base-model success;
   - zero divergence on the fine-tuned action advisor;
   - only `5.14%` prospective public trigger rate;
   - do not create a candidate from this prompt, and do not request dev.
3. Preserve the sensor only as a component for a future active policy.
   Promotion requires a matched multi-step rule that:
   - changes at least one behavior beyond logging;
   - improves level completions rather than only predicting death;
   - does not regress non-budget games or low-tail games;
   - is evaluated on a larger low-budget panel.
4. A nonzero gauge floor is legitimate. Do not hard-code `zero == failure`;
   confirmation must compare against the observed terminal plateau.

## Claim boundary

Parametric-25 is evaluation-only and was not used for training. The closed-loop
rollout is a Qwen3-1.7B local proxy, not the production Flash-Next model. The
results establish detector behavior and prompt inertness on this local panel;
they do not estimate hidden-leaderboard gain.
