# ARC3 scoring-prompt matched dev request

Prepared at `2026-10-29 03:23 Asia/Shanghai`.

## Requested approval phrase

`批准 ARC3 adaptive-floor v1 vs scoring-prompt matched dev，不提交`

## Exact pair

Control:

- `intoxicatinglips/arc3-memory-v3-adaptive-floor` v1
- SHA-256:
  `696f82dd71b34a79c4a77317e20ca06f39e13976e7b4e028008bcdc950910c26`

Treatment:

- `intoxicatinglips/arc3-memory-v3-adaptive-floor-scoring-prompt` intended v1
- SHA-256:
  `7d18e97d490173ba2f22661980d251a26302aea8944a2b16374ff01aff032ac9`

The treatment only sets the existing `ARC3_SYSTEM_PROMPT_PREFIX` hook with a
550-character scoring/pacing addendum. No code, model, scheduler, memory,
image, or output-cap change is included.

## Evidence

- Public discussion `743060`: source-claimed single hidden run `1.12 -> 1.43`.
- Public discussion `739801`: identical 25-game configuration varied
  `2.85 -> 4.75`.
- Public discussion `750885`: same Franzen M2 code varied `47.30 -> 48.92`.

The evidence is sufficiently promising to test and sufficiently noisy that a
single small delta is not promotion evidence.

## Authorized scope if approved

- push the private treatment once;
- run one non-competition-rerun dev pass on the exact ten-game panel;
- monitor at intervals of at least 300 seconds;
- download and compare both arms.

## Prohibited

- No scoring submission or competition rerun.
- No automatic retry while queued or running.
- No push of H52/H53 under this request.
