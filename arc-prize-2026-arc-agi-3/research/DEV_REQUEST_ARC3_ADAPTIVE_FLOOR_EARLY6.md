# ARC3 adaptive-floor early6 matched dev request

Prepared at `2026-10-29 03:15 Asia/Shanghai`.

This is a secondary request. Do not combine it with the stable-restore request
unless the user explicitly authorizes two separate matched experiments.

## Requested approval phrase

`批准 ARC3 adaptive-floor v1 vs early6 matched dev，不提交`

## Exact pair

- control: `intoxicatinglips/arc3-memory-v3-adaptive-floor` v1;
- treatment:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-early6` intended v1;
- treatment notebook SHA-256:
  `fcb241507551506d5b3fafac92f9d795af504a52eb06fd7844a494b625fe62ca`;
- treatment notebook bytes: `667347`.

## Treatment

During levels 1-3, image scale cannot fall below 6. From level 4 onward the
original floor of 4 remains available.

## Evidence and risk

Only three current games used image 4 before level 4:

- `r11l`: regression;
- `sc25`: regression;
- `re86`: improvement.

No observed winner used image 4 before level 4. The cohort is small and
post-hoc, and `re86` is a direct counterexample. Fixed-trace replay also
exposed possible effects on `ar25` and `sb26`, both winners.

## Authorized scope if approved

- push the private treatment once;
- run one non-competition-rerun dev pass on the exact ten-game panel;
- monitor at intervals of at least 300 seconds;
- retrieve outputs and compare against adaptive-floor v1.

## Prohibited

- No scoring submission or competition rerun.
- No push of stable-restore under this request.
- No automatic retry while queued or running.
