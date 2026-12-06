# ARC3 adaptive-floor online zero: transfer failure

Recorded at `2026-10-29 05:22 Asia/Shanghai`.

## Authoritative observation

Scoring submission:

- ref: `57746633`;
- kernel: `intoxicatinglips/arc3-memory-v3-adaptive-floor`;
- version: `1`;
- status: user-confirmed completed;
- public score: **`0.00`**.

The user supplied the score. No Kaggle polling or hidden-log access was used to
create this record.

## Matched-dev result that failed to transfer

| Metric | Startup-hardened control | Adaptive floor |
|---|---:|---:|
| mean dev score | 67.49 | 77.80 |
| completed levels | 58 | 63 |
| full wins | 3 | 6 |
| completion tokens | 1,543,773 | 1,417,793 |

All ten games completed in both arms. The adaptive controller installed, the
circuit breaker never triggered, and no local OOM or traceback was observed.

## What the zero proves

- The ten-game dev panel did not predict the scoring population.
- A six-win ten-game dev result is insufficient for promotion.
- The adaptive-floor package cannot remain the current champion.
- The best observed online score remains memory-v3 `30.23`.

## What the zero does not prove

No hidden scoring logs expose per-game records, so the zero cannot yet be
assigned causally to one component. Remaining possibilities include:

1. scoring startup or shared-scorecard failure despite startup hardening;
2. adaptive context/drain behavior;
3. dynamic image-scale behavior;
4. hidden concurrency and scheduler pressure;
5. a systemic interaction between multiple inherited mechanisms;
6. an extreme hidden low-tail.

The result still changes the next action: no descendant of adaptive-floor v1
should be sent to scoring without removing or isolating the adaptive
controller.

## Corrective route

1. Restore the policy base to startup-hardened memory-v3.
2. Keep startup admission and scorecard protections.
3. Disable adaptive context, dynamic drain, and dynamic image scaling.
4. Treat summary compaction, handoff prompt, and CURRENT repair as optional
   layers that must be tested on the de-adapted base.
5. Do not use the adaptive-floor matched-dev result as promotion evidence.
6. Do not push H63/H64 unchanged; both inherit adaptive-floor v1.

## Decision

Adaptive-floor v1 is **online-rejected**. Its matched-dev gain is retained as a
negative transfer example, not as a candidate result.
