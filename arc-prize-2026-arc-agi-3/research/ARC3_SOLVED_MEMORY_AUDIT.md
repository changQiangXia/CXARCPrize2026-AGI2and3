# ARC3 Solved-Level Memory Audit

Recorded:

- UTC: `2026-10-22T19:10:45Z`
- UTC+8: `2026-10-23T03:10:45+08:00`

## Candidate

The first next-candidate is the exact public `dfranzen` v1 base
(`34.30` public observation) plus one mechanism only:

- cache-safe solved-level memory;
- no D-prime priority replacement;
- no stagnation re-grounding;
- no level-1 priority floor;
- no additional vision or prompt layer.

The generated candidate is:

- `kaggle_kernels/candidate_duck_memory/`
- notebook SHA-256:
  `7aec70b7e32ba81d1cd69c85f3facad8ab158676b79fe1e034f487aa4b7f0faf`
- validation:
  `research/ARC3_MEMORY_CANDIDATE_READINESS.json`
- pre-registered ledger:
  `research/experiments/solved_memory_ledger.json`

## Why one level matters

The public 100-trajectory audit contains 25 games x 4 passes:

- 75/100 runs completed at least 2 levels;
- 67/100 runs completed at least 3 levels;
- 324 completed-level transitions could create a preserved memory record;
- 7/100 runs completed no level, where this mechanism cannot help.

The mechanism therefore has many opportunities to act. Opportunity count is
not evidence of score gain; the public memory-only observation was `31.46`,
below the base's best `34.30`; the next public version has identical executable
code and currently scores `26.70`.

## Exact-trace smoke

The completed local v9 `g50t` event trace was replayed through the action
extractor. Its first level used 17 actions:

```text
RIGHT, RIGHT, RIGHT, RIGHT, SPACE, DOWN, DOWN, DOWN, DOWN, DOWN,
DOWN, DOWN, RIGHT, RIGHT, RIGHT, RIGHT, RIGHT
```

With the default limits, the rendered level-1 memory block was 519
characters. The production hard cap is 8,000 characters.

This proves action extraction, winning-attempt reset handling, and block
rendering on a real event trace. It does not prove an RHAE gain.

## Hardening relative to the public memory-only fork

- memory is disabled immediately when `ARC3_SOLVED_LEVEL_MEMORY=0`;
- the launcher uses the v9-proven GPU driver symlink and clean-sitecustomize
  hardening;
- missing internal hooks fail open to the exact base and emit a status file;
- each action/reasoning/rule field has an explicit cap;
- the whole memory block has an 8,000-character cap;
- system-prompt mutation occurs only when history is actually drained;
- a repeated unchanged block does not rewrite the prompt;
- malformed rule extraction or state loading cannot terminate a game turn.

## Public and external evidence

- Public memory-only source: `lalalia9/arc3-franzen-v19` v1, score `31.46`.
- Exact base source: `dfranzen/arc-agi-3-milestone-2-solution` v1, score
  `34.30`.
- Repeated public copies show wide score variance, so a single online A/B
  result remains weak evidence.
- A recent controlled harness study found most failures begin with early goal
  judgement, while successful and stuck traces often cover the relevant action
  types. Memory can preserve mechanics but cannot by itself correct a false
  goal.
- A public two-run audit of the exact base on 25 games x 2 passes reported
  means `47.30` and `48.92`, with per-game difference SD `24.0`; even offline,
  differences below roughly 10 points are not reliable from one run per arm.
- Online reports for copies of the same notebook had mean about `25.77` and
  SD about `3.93`.

## Decision gate

Primary metric: paired mean RHAE.

- Promotion margin: at least `+1.0` mean RHAE. Completed-level gains are
  supporting evidence, not an alternate score gate.
- Confirmation: at least two winning folds/game clusters and the locked
  hard-tail must not regress.
- Kill if mean RHAE drops by more than `0.5`, successful-game coverage drops,
  the memory layer is inactive in the status artifact, or memory-token growth
  occurs without a completion gain.
- A single remote dev run may validate integration and activity markers only.
  It cannot establish a score gain.
- A `+1.0` memory effect cannot be resolved by one online submission or one
  25-game pass. Use repeated paired passes, with the base control and memory
  arm interleaved on the same server profile.

## Current status

- Candidate generated from the exact frozen base.
- Harness patch applies and exposes all required hooks in an isolated copy.
- Installer patches the actual imported `ToolAgent` after the frozen harness
  patch and reports `installed=True`.
- 15 memory/candidate tests pass.
- Notebook schema validates.
- No remote dev run or competition submission has been made.
