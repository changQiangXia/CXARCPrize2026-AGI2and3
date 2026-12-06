# ARC3 truncated-reasoning nudge matched dev request

Prepared at `2026-10-29 03:35 Asia/Shanghai`.

## Requested approval phrase

`批准 ARC3 adaptive-floor v1 vs length-nudge matched dev，不提交`

## Exact pair

- control: `intoxicatinglips/arc3-memory-v3-adaptive-floor` v1;
- treatment:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-length-nudge` intended v1;
- treatment notebook SHA-256:
  `c66660ef590e14c1c7169b649fda511b1fd2fd4f45e4b53e636de2b39965706a`;
- treatment notebook bytes: `666168`.

## Treatment

A single source classification changes from:

`truncated_tool_call = False`

to classification by `finish_reason == "length"`.

This sends the existing shorter-reasoning tool-call retry prompt after
reasoning-only output-limit responses, not just malformed truncated tool calls.

## Evidence

- adaptive-floor v1: 5 length-truncated zero-tool responses;
- matched control: 7 length and 2 normal-stop zero-tool responses;
- every truncated response consumed 12,288 completion tokens;
- adaptive-floor `re86` produced two truncated zero-tool responses at separate
  points; both recovered on the next request, but the full dead reasoning was
  retained in context.

## Authorized scope if approved

- push the private treatment once;
- run one non-competition-rerun dev pass on the exact ten-game panel;
- monitor at intervals of at least 300 seconds;
- compare output-cap failures, response sizes, completed levels and score.

## Prohibited

- No scoring submission or competition rerun.
- No automatic retry while queued or running.
- No push of H52/H53/H54/H56 under this request.
