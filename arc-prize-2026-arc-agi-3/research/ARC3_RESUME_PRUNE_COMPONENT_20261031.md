# ARC3 Resume-Prune Component

Recorded: `2026-10-31T04:00:00Z`

## Diagnosis

Safe-arbiter v3 completed five of ten dev games. Five games ended incomplete;
three were still issuing normal turns when the 45-minute budget expired and
one terminal transcript per game showed a request timeout at the boundary.
Only one timeout occurred in each affected game, so a timeout retry or forced
fallback cannot recover meaningful work.

The actionable pressure is persistent resume context:

- `r11l`: 82 requests, 24 resumed turns, 724 logged resume messages;
- `re86`: 96 requests, 27 resumed turns, 447 logged resume messages;
- `vc33`: 80 requests, 26 resumed turns, 231 logged resume messages.

Every one of those 1,402 control messages was tagged `resume` and carried a
duplicated unchanged board image. The current resumed request still needs that
message; the issue is that later requests repeatedly replay it.

## Offline replay

`research/ARC3_RESUME_CONTEXT_REPLAY_20261031.json` transforms the three
slow-game request logs:

- 258 requests, 255 paired responses;
- 77 resumed turns;
- 76.6M logged message characters;
- 10.1M characters in resume-control messages (`13.2%`);
- estimated prompt-token reduction `9.0%`;
- prompts above 100k tokens: `48 -> 20`;
- prompts above 80k tokens: `120 -> 89`.
- non-control messages lost: `0`;
- orphan tool results before / after prune: `0 / 0`;
- assistant tool calls retained: `5,012`;
- all 1,402 removed messages were user-role `resume` controls.

Per-game estimated prompt-token reductions:

| Game | Reduction | Prompts >100k |
|---|---:|---:|
| r11l | 15.0% | 20 -> 0 |
| re86 | 7.2% | 14 -> 9 |
| vc33 | 4.7% | 14 -> 11 |

This is request-log transformation evidence, not a model score estimate.

Public evidence independently identifies context length and tokens-per-action
as major throughput constraints. It includes an official Tufa recommendation
for context compaction and controlled reports where longer context reduced
decode throughput and score. Those sources and caveats are summarized in
`research/ARC3_RESUME_PRUNE_PUBLIC_EVIDENCE_20261031.md`.

## Candidate

- directory:
  `kaggle_kernels/arc3_agi_boys_safe_arbiter_resume_prune/`;
- kernel:
  `intoxicatinglips/arc3-agi-boys-safe-arbiter-resume-prune`;
- notebook SHA-256:
  `63d87f08f7584b60fa754e28a54a4711ecc0e1c01a5fb3fd53cf9cad6f7e0fc7`;
- exact control:
  `arc3_agi_boys_tree_effect_safe_arbiter`;
- single change: `ARC3_PRUNE_CONTROL_CONTEXT=1`.

The exact harness still renders each resumed opener for its current request.
At turn commit, it drops internally tagged control messages from persistent
history. The exact harness also removes trailing user openers for conversation
alternation repair; the next invocation regenerates those openers. Across the
258 logged requests this occurred 115 times and every removal matched that
expected shape. Assistant reasoning, tool calls, tool results, executable
history, and earlier user messages remain.

## Decision

Status: `component_validated_not_dev_ready`.

The measured context pressure is large enough to justify keeping this as a
serious component. It is not yet a dev request because the offline replay
cannot prove that the production model makes the same action choices after
pruning. It should be combined with an action-quality check or tested as a
matched treatment after a stronger local comparison exists.
