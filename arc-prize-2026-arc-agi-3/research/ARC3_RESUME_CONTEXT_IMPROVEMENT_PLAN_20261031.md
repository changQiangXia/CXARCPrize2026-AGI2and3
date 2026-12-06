# ARC3 Resume-Context Improvement Plan

Recorded: `2026-10-31T04:00:00Z`

## Current diagnosis

Safe-arbiter v3's incomplete games are not failing because the adaptive
goal-reset gate missed them. None of the five incomplete last levels met the
stagnation gate. The limiting resource is the 45-minute per-game budget:

- five incomplete games ended near the cap;
- each of the three terminal request timeouts occurred only once, at the end;
- adding a second-timeout action fallback would therefore recover no useful
  work.

The strongest measured inefficiency is repeated resume context. In the three
slowest games, 1,402 tagged resume messages and 1,402 duplicate unchanged board
images were replayed across later requests.

## Ranked hypotheses

| Priority | Change | Expected benefit | Risk | First experiment |
|---:|---|---|---|---|
| 1 | Prune tagged resume control context | Estimated 9.0% fewer prompt tokens; high-token prompts drop from 48 to 20 | Production actions may rely on the recap | Exact request-log replay plus harness preservation audit |
| 2 | Resume with short text and no duplicate image | Similar savings to pruning, often only one extra image per resumed turn | Less state restatement | Compare against prune-only; do not stack before attribution |
| 3 | Shrink persistent tool-output window | Directly reduces the largest text blocks | Can remove evidence needed for planning | Replay tool-result uniqueness before considering |
| 4 | Raise yield-token budget above 2048 | Fewer resume cycles | Can starve other concurrent games | Only if scheduler telemetry proves fairness |
| 5 | Force action after repeated timeout | Keeps a stalled slot moving | Rejected: v3 logs show only terminal timeouts | Do not implement |

## Selected next component

Candidate:

- `kaggle_kernels/arc3_agi_boys_safe_arbiter_resume_prune`;
- kernel:
  `intoxicatinglips/arc3-agi-boys-safe-arbiter-resume-prune`;
- notebook SHA-256:
  `63d87f08f7584b60fa754e28a54a4711ecc0e1c01a5fb3fd53cf9cad6f7e0fc7`;
- one change: `ARC3_PRUNE_CONTROL_CONTEXT=1`.

It is held as `component_validated_not_dev_ready`. No push, dev, or scoring
authorization exists.

The exact harness also trims trailing user openers for alternation repair.
The request-log audit observed 115 such removals, all expected; later
invocations regenerate those openers.

## Evidence

- `research/ARC3_RESUME_CONTEXT_REPLAY_20261031.json`
- `research/ARC3_RESUME_PRUNE_RUNTIME.json`
- `research/ARC3_RESUME_PRUNE_COMPONENT_20261031.md`
- `research/ARC3_RESUME_PRUNE_PUBLIC_EVIDENCE_20261031.md`
- `research/ARC3_SAFE_ARBITER_DEV_V3_FAILURES_20261031.json`

The next gate is action-quality evidence. A token reduction alone must not be
used to request dev.
