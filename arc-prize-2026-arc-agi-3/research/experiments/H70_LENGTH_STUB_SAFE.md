# H70: Length Retry and Dead-Reasoning Stub Only

Registered at `2026-10-29 06:02 Asia/Shanghai`.

## Candidate

- Directory:
  `kaggle_kernels/arc3_length_stub_safe/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-length-stub-safe`
- Policy base: startup-hardened memory-v3
- Notebook SHA-256:
  `6f18fa265630cea0d500a52f4877ceb8e1399609f30409530bc40c220fb4b3a4`
- Notebook bytes: `619,900`

H70 adds only:

1. H57 length-response retry classification;
2. H58 dead-reasoning context stub.

Summary is not enabled. Handoff prompt, CURRENT repair, adaptive context,
dynamic image scale, adaptive module, and circuit breaker are absent.

## Evidence

- five zero-tool responses consumed the 12,288-token completion limit in the
  earlier adaptive run;
- two immediate retries retained about 12.9k dead reasoning tokens;
- public discussion `743319` documents no-action collapse from failed replies
  remaining in recent history;
- the high-scoring AGI Boys v83 source keeps summary disabled and uses the
  base history/context drain configuration.

On the startup-hardened control:

- `7/830` responses hit the output limit with no tool call;
- those replies consumed `86,016` completion tokens;
- all `7/7` immediate retries recovered with tool calls;
- retry prompt delta median was `+13,272` tokens.

## Validation

All 27 startup-hardened base cells are preserved except the title. H70 has 29
cells, with extras at indexes `[7, 22]`.

Checks confirm:

- length patch unique;
- dead-reasoning stub enabled once;
- summary interval and prompt absent;
- CURRENT normalizer absent;
- adaptive module/controller absent;
- `setup_env` block is byte-exact with public AGI Boys v83;
- solved memory, harness patch, and gameplay policy exact;
- GPU/private/offline/RTX/pinned-BYOD metadata exact.

The shared deployment audit also verifies the scoring-start chain remains:

- gateway wait `3600s`;
- game-list retry `5`;
- start-RESET retry `4`;
- keepalive `540s`;
- server startup allowance `3300s`.

## Matched evaluation

Control: startup-hardened memory-v3.

Treatment: H70.

This is the lowest-risk process-only candidate and should be evaluated before
or alongside the higher-upside summary branch.

## Status

Builder and 29 fail-closed checks pass. No remote dev or score exists.
