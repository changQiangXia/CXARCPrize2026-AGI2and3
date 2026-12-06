# ARC3 H57 public25 matched evaluation request

Prepared at `2026-10-29 03:40 Asia/Shanghai`.

## Requested approval phrase

`批准 ARC3 H57 public25 matched eval，不提交`

## Exact pair

Control:

- `intoxicatinglips/arc3-v1-public25-eval`
- SHA-256:
  `b29d75af43e84a87001473b35fdbaed704acb120bfe3c755f7047a6eb4bb97ba`

Treatment:

- `intoxicatinglips/arc3-h57-public25-eval`
- SHA-256:
  `cce8f2d9d7f1e452842cbba436b5bbd3fc2e6903af5cf95bde2aa0b4524796bf`

Both kernels:

- include all 25 public games;
- use 10 outer streams;
- use one pass;
- use 45 minutes per game;
- preserve the competition branch byte-for-byte;
- are evaluation-only and must never be submitted.

## Purpose

The current 10-game dev panel cannot resolve small prompt/retry changes under
observed harness noise. This pair expands the matched sample to the full 25
public games.

Expected cost: approximately 2.2 hours per arm. The arms may run concurrently
if the platform admits both without queueing.

The paired output auditor is:

`python -m src.audit_arc3_h57_public25_eval --control <dir> --treatment <dir> --output <json>`

It checks 25-game completeness, lost wins, completed levels, mean score,
game-cluster bootstrap CI, output-limit zero-tool responses, malformed tool
calls, and request/transcript coverage.

## Authorized scope if approved

- push each private evaluation kernel once;
- run one non-competition pass each;
- monitor at intervals of at least 300 seconds;
- download and compare both outputs.

## Prohibited

- No scoring submission.
- No use of either 25-game kernel as a finalist.
- No automatic retry while queued.
- No additional candidate kernel under this request.
