# H2D: Frequency-Gated Success-UCB Top3 Prior

Recorded:

- UTC: `2026-10-25T13:14:14Z`
- UTC+8: `2026-10-25T21:14:14+08:00`

## Status

Exploratory trace experiment. Integrated only into the default `safe`
candidate profile. No remote dev, push, submission, polling, or training was
performed.

This experiment was not preregistered with an independent MDE before the
formula sweep. The selected `z=0.5` is therefore subject to selection risk and
is reported as directional evidence rather than confirmatory proof.

## Hypothesis

The historical top3 prior ranks controls by frequency. That can preserve an
action that recurred during no-op or HUD-only loops while omitting a control
with fewer attempts but a better observed gameplay-change rate.

Use a Jeffreys Beta posterior for each canonical control:

```text
alpha = successes + 0.5
beta  = failures + 0.5
score = alpha / (alpha + beta)
      + 0.5 * sqrt(alpha * beta /
                   ((alpha + beta)^2 * (alpha + beta + 1)))
```

Only `gameplay_change` and `level_completed` count as successes. A shape
change, no-op, HUD-only change, or unknown effect does not.

## Safety contract

- eligibility is unchanged: the frequency-ranked top3 must still have
  Dirichlet(alpha=0.5) posterior mass at least `0.8`;
- the evidence window is the same latest 30 actions per completed level as the
  runtime memory tail;
- all five canonical controls remain eligible for the emitted UCB top3,
  including controls with no prior attempt;
- `full` keeps the historical frequency ranker;
- `v3` keeps the top3 prior disabled;
- any memory-ranking exception remains fail-open.

## Data

| Dataset | Runs | Games | Transitions |
|---|---:|---:|---:|
| public Tufa | 25 | 25 | 3,720 |
| memory-off v1 | 10 | 10 | 1,474 |
| memory-on v6 | 10 | 10 | 1,500 |

The primary comparison uses the actual 30-action-per-level tail. Additional
15-action and all-retained-history slices are robustness checks.

## Result

Primary 30-action slice:

| Dataset | Gated injections | Frequency hits | UCB hits | Delta | Effective delta |
|---|---:|---:|---:|---:|---:|
| public Tufa | 3 | 2 | 2 | +0 | +0 |
| memory-off v1 | 12 | 8 | 8 | +0 | +0 |
| memory-on v6 | 13 | 10 | 11 | +1 | +1 |

Across all three datasets and all three tail slices, no top3 or effective-hit
regression was observed. The memory-on 30-action slice has paired-game
W/L/T `1/0/9`; its game-cluster bootstrap lower bound is `0.000`.

The all-retained-history slice is neutral at aggregate level, which is why the
runtime evidence window intentionally remains at 30 rather than silently
widening the previous behavior.

## Decision

- integrate the success-UCB ranker in `safe`;
- retain the original frequency-mass injection gate;
- retain frequency ranking in `full`;
- retain the disabled prior in `v3`;
- do not claim complete-game or hidden-score improvement.

Full audit:

- `research/ARC3_TOP3_SUCCESS_UCB_AUDIT.json`
- `research/ARC3_TOP3_SUCCESS_UCB_AUDIT.md`

## Claim boundary

The labels come from recorded public and memory-dev frame transitions.
Reconstructing the next control is not evidence that the model would adopt or
benefit from the prior. The paired bootstrap lower bound is zero, and model
selection was exploratory.
