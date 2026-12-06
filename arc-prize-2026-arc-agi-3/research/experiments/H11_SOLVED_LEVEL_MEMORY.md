# H11: Solved-Level Memory

Registered:

- UTC: `2026-10-22T19:10:00Z`
- Ledger: `research/experiments/solved_memory_ledger.json`
- A/B plan: `research/experiments/plans/memory_ab_8p.json`

## Hypothesis

On the exact `dfranzen` v1 base, a cache-safe solved-level memory raises paired
mean RHAE by at least `1.0` without reducing completed levels or successful-game
coverage.

## Change

- Control: `ARC3_SOLVED_LEVEL_MEMORY=0`
- Treatment: `ARC3_SOLVED_LEVEL_MEMORY=1`
- All scheduler, model, serving, prompt, context, and concurrency settings are
  otherwise identical.

Treatment records a compact rule, winning action tail, and reasoning tail after
each completed level. It rewrites the system prompt only when the conversation
is drained, preserving prefix-cache behavior between drains.

## Evidence

- Exact base: `dfranzen` v1, public score `34.30`.
- Public memory-only fork: `lalalia9` v1, score `31.46`; v2 has identical
  executable code and a current terminal score of `26.70`.
- Public 100-trajectory audit: 75 runs completed at least two levels and 324
  level transitions create opportunities for memory.
- Real v9 `g50t` trace: level 1 produced a 17-action record and a 519-character
  memory block under an 8,000-character cap.
- A public repeated-run audit shows large run variance: two identical
  exact-base runs had offline means `47.30` and `48.92`.

Evidence grade: E3 public trajectory plus public notebook. A gain is not yet
established.

## Evaluation

Primary metric: paired mean RHAE.

1. Static gate: builder, exact-base diff, patch hooks, notebook schema, and
   fail-open controls.
2. Screening: fixed 25-game panel, at least 8 interleaved passes per arm.
3. Confirmation: extend to 16-20 passes if the screening interval intersects
   the MDE.
4. Report completed levels, game coverage, actions, generated tokens, context
   trims, memory activation, and tokens per completed level.

Wall-clock-censored games remain censored. They must not be silently averaged
as normal completions.

## Decision and kill

Keep only if:

- paired mean RHAE improves by at least `1.0`, or treatment completes at least
  two additional levels;
- the game-cluster bootstrap direction is positive or at least four of five
  game folds agree;
- the effect is not driven by one game/pass;
- always-solved and hard-tail coverage do not regress;
- memory status reports active and at least one real trim receives the block.

Reject if paired mean RHAE falls by more than `0.5`, game coverage drops,
memory is inactive, or tokens per completed level worsen by more than 10%
without more completions.

## Current status

- Candidate built and statically validated.
- Local unit/integration gate passes.
- No remote dev or competition submission has been run.
- One dev run can validate activation only; it cannot decide H11.
