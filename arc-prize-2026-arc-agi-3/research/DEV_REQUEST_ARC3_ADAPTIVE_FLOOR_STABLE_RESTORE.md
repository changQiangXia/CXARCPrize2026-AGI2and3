# ARC3 adaptive-floor stable-restore matched dev request

Prepared at `2026-10-29 03:15 Asia/Shanghai`.

## Requested approval phrase

`批准 ARC3 adaptive-floor v1 vs stable-restore matched dev，不提交`

## Exact pair

Control:

- kernel: `intoxicatinglips/arc3-memory-v3-adaptive-floor`
- version: `1`
- notebook SHA-256:
  `696f82dd71b34a79c4a77317e20ca06f39e13976e7b4e028008bcdc950910c26`

Treatment:

- kernel: `intoxicatinglips/arc3-memory-v3-adaptive-floor-stable-restore`
- intended version: `1`
- notebook SHA-256:
  `cd7bd2dbfe60b9940350617e949796892d9afa3aa4fd303e219b45a9bff295d6`
- notebook bytes: `667600`

The treatment differs from the control by one wrapper: image scale is not
automatically restored at level progress. It is restored only after the normal
prompt/image-share observation proves pressure is safe. Context budget and
image-floor behavior remain unchanged.

## Evidence

Adaptive-floor v1 contains 22 level-progress image restores:

- 18 reversed within five turns;
- 21 reversed within ten turns.

Static validator, embedded-wrapper execution smoke, and the full local test
suite pass. Fixed-trace replay provides limited exposure evidence because the
replayed elapsed-time and action trajectory differ from the live run.

## Authorized scope if approved

- push each private kernel once;
- run one non-competition-rerun dev pass each;
- monitor at intervals of at least 300 seconds;
- retrieve outputs and compare the ten game records.

## Prohibited

- No `kaggle competitions submit`.
- No scoring submission.
- No push of H53 early6 under this request.
- No retry storm if queued or running.
- No claim of score gain before the matched dev completes.

## Promotion gates

- paired mean score delta `>= +1.0`;
- completed levels do not decrease;
- no existing adaptive-floor v1 win becomes a non-win;
- circuit breaker remains untriggered;
- no fatal startup, OOM, or timeout regression;
- restore/downgrade churn is lower than v1;
- the result is not driven by one game.
