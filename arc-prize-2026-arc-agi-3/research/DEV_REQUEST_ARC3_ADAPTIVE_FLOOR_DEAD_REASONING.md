# ARC3 dead-reasoning context stub matched dev request

Prepared at `2026-10-29 03:50 Asia/Shanghai`.

## Requested approval phrase

`批准 ARC3 length-nudge vs dead-reasoning matched dev，不提交`

## Exact pair

- control:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-length-nudge`;
- control notebook SHA-256:
  `c66660ef590e14c1c7169b649fda511b1fd2fd4f45e4b53e636de2b39965706a`;
- treatment:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-dead-reasoning`;
- treatment notebook SHA-256:
  `e07a151ab2138daf804983db82ae61e3d82e1f66bd0f01445a99b77a3162c80e`;
- treatment notebook bytes: `666707`.

## Treatment

The treatment preserves H57's `finish_reason=length` retry classifier and
enables the existing `ARC3_STUB_DEAD_REASONING=1` harness switch.

The failed reasoning remains available in transcripts but is replaced by a
short stub in subsequent request context.

## Evidence

- adaptive-floor v1 had 5 length-terminated zero-tool responses;
- each consumed 12,288 completion tokens;
- two `re86` retry prompts grew by 12,927 and 12,959 tokens;
- the matched startup-hardened control had 7 `length` and 2 normal-`stop`
  zero-tool responses;
- public one-pass Tufa data had 1 `length` and 7 normal-`stop` zero-tool
  responses;
- public discussion `743319` documents no-action collapse when failed turns
  remain in the recent context.

## Authorized scope if approved

- push the private treatment once;
- run one non-competition-rerun dev pass on the exact ten-game panel;
- monitor at intervals of at least 300 seconds;
- compare retry prompt growth, output-cap failures, tool correctness, completed
  levels, and score.

## Prohibited

- No scoring submission or competition rerun.
- No automatic retry while queued or running.
- No additional candidate kernel under this request.
