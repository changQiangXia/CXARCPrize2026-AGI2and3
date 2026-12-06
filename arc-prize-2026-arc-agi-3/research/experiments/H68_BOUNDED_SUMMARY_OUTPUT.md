# H68: Bounded Summary Output

Registered at `2026-10-29 05:35 Asia/Shanghai`.

## Candidate

- Directory:
  `kaggle_kernels/arc3_pure_summary_current_bounded/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-pure-summary-current-bounded`
- Control: H66 pure summary/current
- Notebook SHA-256:
  `2af8ddac66135d6924cc9ea4031cad2a90927703eb95e67e8ef8747a4e4badc6`
- Notebook bytes: `628,833`

H68 changes only:

`ARC3_SUMMARY_MAX_GEN=12288 -> 4096`

Summary replacement, interval, prompt, CURRENT repair, and the hidden
memory-v3 policy remain exact.

## Rationale

Across 65 recorded H63 surrogate summaries, completion length never exceeded
the local 384-token generation cap:

- dev mean `220.7`, max `384`;
- holdout mean `215.9`, max `384`.

Important correction (`2026-10-29 09:36 Asia/Shanghai`): hitting the
384-token evaluation cap was not evidence that generation naturally ended
there. The four cap-hit checkpoints were rerun with a 1024-token cap:

- handoff had no cap hits and a measured maximum of 407 tokens;
- compact still hit 1024 on two cases and produced 2399/2492 characters.

The 4,096-token cap therefore has almost 10x headroom on the local surrogate
and also stops compact rambling. Production Flash-Next remains unmeasured.
Public discussion `752191` reports one earlier cap-related empty-summary
failure, so this remains a dev risk rather than a proven production bound.

On 40 additional startup-hardened checkpoints, H63 also improved fact recall
`+10.99pp` and field coverage `+37.50pp` over H62, confirming prompt transfer
on the exact policy base used by H68.

A 4,096-token ceiling remains far above the 900-character summary contract
while reducing the worst-case summary generation from 12,288 tokens.

## Risks

- production Flash-Next may be more verbose than the 1.7B proxy;
- a cap too low can truncate summaries and trigger the incomplete-summary
  marker;
- the summary request's prompt prefill is unchanged, so this does not fix all
  summary wall-clock cost.

## Matched evaluation

Control:
`intoxicatinglips/arc3-memory-v3-pure-summary-current`

Treatment:
`intoxicatinglips/arc3-memory-v3-pure-summary-current-bounded`

Measure summary truncation, summary latency, action starvation, score, levels,
and wins over the exact ten-game panel.

## Status

Builder and 30 fail-closed checks pass. The patched fake-agent runtime test
also exercises the 4,096-token branch and confirms summary replacement plus
CURRENT repair. The shared deployment audit confirms exact competition,
dataset, model, RTX, GPU, private, offline, and pinned-BYOD metadata. No remote
dev or score exists.
