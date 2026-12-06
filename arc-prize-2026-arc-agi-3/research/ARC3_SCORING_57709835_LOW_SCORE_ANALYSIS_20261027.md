# ARC3 Submission 57709835 Low-Score Analysis

Recorded: `2026-10-27T18:10:01Z`

## Confirmed result

- submission ref: `57709835`
- kernel version: 14
- status: `COMPLETE`
- public score: `19.63`
- previous v13: `0.00`
- best observed online score: `30.23`
- previous safe-v3 score: `27.83`

The startup hardening succeeded in moving the submission from systemic
`0.00` to a scored result. It did not produce a competitive score.

## Dev-to-online calibration

| Candidate | Dev mean | Online |
| --- | ---: | ---: |
| memory-v3 | 49.28 | 30.23 |
| safe-v3 | 54.72 | 27.83 |
| v14 startup hardening | 72.26 | 19.63 |

The historical gap is already large, but v14's gap is materially outside the
previous pattern:

- memory-v3: `-19.05`
- safe-v3: `-26.89`
- v14: `-52.63`

This is evidence that the current ten-game dev panel is not merely noisy. It
has poor rank fidelity for this hidden population and cannot be used as the
primary score selector.

## What succeeded

- RTX admission and model startup;
- KA warmup/keep-alive installation;
- GW gateway, game-list, and start-RESET retry installation;
- valid scored output;
- complete dev telemetry.

## What failed

The candidate policy did not transfer. Likely contributors, in priority order:

1. ten-game public-dev overfitting;
2. scoring-mode concurrency/scheduling behavior not represented in dev;
3. evidence-loop and prompt additions failing to improve hidden games;
4. high same-family run variance;
5. a scoring low-tail draw.

The evidence loop was inert in v14 dev, so it has no positive evidence for
promotion. The no-op guard also remains inert.

## Decision

- keep the KA/GW startup hardening;
- stop treating the 10-game dev mean as a score proxy;
- return to the strongest observed online lineage (`memory-v3`, `30.23`) for
  the next candidate;
- transfer only the startup hardening into that lineage;
- require a larger public panel, such as all 25 bundled environments, and
  completion-rate/low-tail metrics before another scoring request;
- no additional scoring until a new candidate is frozen.
