# H60: Summary-Replaces-History Loss Policy

Registered at `2026-10-29 Asia/Shanghai`.

## Public implementation evidence

The public `persistgym` code corresponding to discussion `752191` was reviewed
at commit `a1d0e6195b64003b6554bffd68f3c88cb0ac9143`.

The rolling-summary profile uses:

- `MAX_CONTEXT_LENGTH=1,048,576`;
- summary trigger `175,000` provider tokens;
- `summary_keep_recent_tokens=0`;
- a usable summary replaces the earlier transcript with a bridge message;
- no oldest-turn trim is allowed while rolling summaries are active.

The trigger/context ratio is `0.166893`. The counted S1 runs made 120
compactions over 758 steps, one every 6.3 steps. This is much more aggressive
than a one-off context rescue.

The four-game public means were:

| Configuration | Mean RHAE |
|---|---:|
| direct truncation | 9.24 |
| summary replacement | 63.08 |

Evidence remains one counted run per game/configuration and uses Gemini 3.8
Flash, not our Qwen stack.

The counted S1/S2 runs also mix an earlier 8,192 summary cap with the final
65,536 cap after replacements. This does not change the loss-policy contrast,
but it adds variance to the public means.

## Candidate

- Directory:
  `kaggle_kernels/arc3_adaptive_floor_semantic_replacement/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-semantic-replacement`
- Notebook SHA-256:
  `cd49f7231af26aece2735dcb0f089795fbc8bcc4ecd6d75b66d71542c008edcf`
- Control: H59 semantic-compaction
- Single additive treatment: `ARC3_SUMMARY_REPLACES_HISTORY=1`

H59's 8,192-token schedule, dead-reasoning stub, adaptive context controller,
model, scheduler, image policy, memory, and gameplay policy remain exact.

Summary thinking is disabled and the summary output cap remains the frozen
action cap of 12,288 tokens. The public study needed 65,536 tokens because its
high-thinking Gemini summaries counted reasoning against an 8,192 cap and
failed empty. Its final S4 summary attempts never exceeded 3,073 output tokens,
so our thinking-disabled 12,288 cap has measured headroom and does not exceed
the server envelope.

## Why 8,192

The public S1 runs made 120 compactions over 758 actions, one every 6.3
actions. Our 10-game adaptive run executed 2,234 actions. Applying the
historical new-context growth proxy at an 8,192 interval gives about 267
attempts, or 26.7 per game, close to the public rate of 30 per game.

This interval is also below the controller's minimum 24,576-token drain, so
several summary checkpoints can exist inside a drain window.

## Pre-registered evaluation

- Exact ten-game H59 control.
- Primary process metrics:
  - accepted, salvaged, rejected, empty, and truncated summaries;
  - history length immediately after every accepted summary;
  - actions and wall-clock per completed level;
  - prompt-token peak and compaction frequency.
- Primary outcome metric: paired mean official per-game score.
- Hard gates:
  - accepted summary reduces history to the summary request/reply pair;
  - no existing full win becomes a non-win;
  - completed levels do not decrease;
  - summary failures and fatal logs do not increase;
  - compaction does not starve actions or exceed the per-game clock.

## Kill rule

Reject if summaries are mostly unusable, history is not replaced, completed
levels regress, actions or wall-clock starve, or a near miss requires post-hoc
changes to the trigger.

## Status

Deterministic builder, package validator, and actual replacement-branch runtime
test pass. The paired output auditor can additionally require a bounded
summary request/reply history in the request logs. The candidate is 668,114
bytes. No kernel push, remote dev, or competition submission exists.
