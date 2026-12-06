# ARC3 prefer-tools matched dev request

Prepared at `2026-10-29 03:34 Asia/Shanghai`.

## Requested approval phrase

`批准 ARC3 adaptive-floor v1 vs prefer-tools matched dev，不提交`

## Exact pair

- control: `intoxicatinglips/arc3-memory-v3-adaptive-floor` v1;
- treatment:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-prefer-tools` intended v1;
- treatment notebook SHA-256:
  `c0081cc06335b67c65da9a17f5fe555339896deef481269d31f858a12986c1c7`;
- treatment notebook bytes: `665226`.

## Treatment

Set the existing `ARC3_PREFER_TOOL_CALLS=1` switch. This inserts one prompt
line telling the model that code checks are cheaper than extended silent
reasoning and that only `action()` consumes the in-game action budget.

## Evidence

- adaptive-floor v1: 5 length-truncated zero-tool responses;
- control: 7 such responses;
- one observed response spent 35,783 reasoning characters and emitted no tool
  call.

The frozen patched harness was executed locally with the flag and produced the
new prompt line exactly once.

## Authorized scope if approved

- push the private treatment once;
- run one non-competition-rerun dev pass on the exact ten-game panel;
- monitor at intervals of at least 300 seconds;
- compare response allocation and game outcomes with the control.

## Prohibited

- No scoring submission or competition rerun.
- No automatic retry while queued or running.
- No push of H52/H53/H54 under this request.
