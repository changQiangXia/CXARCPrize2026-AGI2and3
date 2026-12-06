# ARC3 adaptive-floor attribution after matched dev

Recorded at `2026-10-29 03:10 Asia/Shanghai`.

## Inputs

- Control: `arc3-memory-v3-startup-hardened` v1
- Treatment: `arc3-memory-v3-adaptive-floor` v1
- Scoring submission of treatment: ref `57746633`
- Scoring result reported by the user: **`0.00`**

## Headline matched result

| Metric | Control | Adaptive floor | Delta |
| --- | ---: | ---: | ---: |
| Mean score | 67.49 | 77.80 | +10.31 |
| Completed levels | 58 | 63 | +5 |
| Full wins | 3 | 6 | +3 |
| Total actions | 2317 | 2234 | -83 |
| Total completion tokens | 1,543,773 | 1,417,793 | -125,980 |

The adaptive controller and both image/drain hooks installed. The circuit
breaker remained untriggered. Both arms completed all ten game records without
fatal runtime markers.

## Regression cases

| Game | Score delta | Levels | Adaptive wallclock | Distinctive behavior |
| --- | ---: | ---: | ---: | --- |
| `tu93-0768757b` | -22.08 | 7 -> 5 | 2700.5s | 157 actions but 195,874 completion tokens |
| `r11l-495a7899` | -29.17 | 5 -> 4 | 2700.3s | 112 actions, 200,721 completion tokens |
| `sc25-635fd71a` | -20.05 | 4 -> 4 | 2700.4s | 366 actions, 172,762 completion tokens |

All three stopped near the per-game 2700-second wall-clock boundary. This makes
time/action starvation a plausible contributor; it is not evidence that a
single image scale directly caused the score loss.

## Image-scale findings

Adaptive-floor v1 made 22 level-progress image restores:

- 18 were reversed to a lower scale within five agent turns;
- 21 were reversed within ten agent turns.

This is direct telemetry evidence of 4 -> 6 -> 4 churn. The restore happens
before the next prompt proves that the larger image fits the context budget.

Only three games spent any level-1-through-3 records at image scale 4:

- `r11l`: 19 records, score regression;
- `sc25`: 30 records, score regression;
- `re86`: 7 records, score improvement.

Every observed full win first reached image scale 4 at level 4 or later, or
never reached 4. This is a useful but small and post-hoc cohort; fixed-trace
replay also exposed possible effects on `ar25` and `sb26`, both winners.

## Request-level evidence

Completion-token cumulative streams align exactly with adaptive telemetry for
all ten games. At the same observed level, image scale 4 sometimes increases
and sometimes decreases mean completion length:

- `tu93`, level 4: +716 mean completion tokens at scale 4;
- `sc25`, level 1: +412;
- `lp85`, level 5: +344;
- `vc33`, level 4: -75;
- `ar25`, level 5: -224;
- `tr87`, level 5: -241.

The direction is game- and level-dependent. A global "4 is bad" or "4 is good"
claim would be unsupported.

## Experiment branches

### First choice: H52 pressure-validated image restore

Candidate:
`kaggle_kernels/arc3_adaptive_floor_stable_restore/`

- Removes unconditional image restoration at level progress.
- Keeps image floor 4.
- Keeps context budget and drain behavior unchanged.
- Uses the existing `observe_prompt` path to restore only after pressure is
  observed.
- Notebook SHA-256:
  `cd7bd2dbfe60b9940350617e949796892d9afa3aa4fd303e219b45a9bff295d6`

This is the narrower, mechanism-led treatment.

### Second choice: H53 early-level image floor 6

Candidate: `kaggle_kernels/arc3_adaptive_floor_early6/`

- Levels 1-3 cannot use image scale below 6.
- Level 4 onward is unchanged, including the original floor of 4.
- Notebook SHA-256:
  `fcb241507551506d5b3fafac92f9d795af504a52eb06fd7844a494b625fe62ca`

This is more outcome-targeted and post-hoc. It protects early visual detail but
has less causal isolation and a counterexample (`re86` improved with early
image 4).

## Validation

- Full project suite: `547 passed, 6 subtests passed`.
- Both candidate validators pass.
- Both pre-registered plans load through `python -m src.arc3_lab plan status`.
- Adaptive-floor v1 notebook hash remains unchanged after both experiment
  branches were built.

## Next decision

The online result is `0.00`. Adaptive-floor v1 is rejected despite the matched
dev gain. H52/H53 and all later H63/H64 descendants inherit this base and must
not be pushed unchanged.

The next safe construction is a de-adapted candidate:

- startup-hardened memory-v3 policy base;
- adaptive context, dynamic drain, and dynamic image scaling disabled;
- optional summary/handoff/current layers tested only on that base.
