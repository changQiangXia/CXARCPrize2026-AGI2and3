# ARC3 H84 completion and loop-safety stack

Recorded:

- UTC: `2026-10-29T17:20:07Z`
- UTC+8: `2026-10-30T01:20:07+08:00`
- Competition: `arc-prize-2026-arc-agi-3`

## Candidate

- kernel: `intoxicatinglips/arc3-adaptive-toolkit-click-guard`;
- notebook SHA-256:
  `4f0f63d39b6365de61ec36f253310e8645f76915cc454aaf98028f114c5ab8ee`;
- bytes: `654,727`;
- matched control:
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt`;
- plan:
  `research/experiments/plans/arc3_scoring_prompt_vs_adaptive_toolkit_click_guard_dev_1p.json`.

H84 preserves the original scored-memory/harness/gameplay identity and adds:

1. the v2 `31.21` planning toolkit: component geometry, persistent notes,
   BFS, A*/UCS, XOR toggle solving, model checking and a first-mismatch
   verified executor;
2. an overridable level-1 exact no-op cycle breaker;
3. a per-snippet exact repeat-state guard;
4. a per-snippet repeated-MOUSE-coordinate guard with cap 10.

## Why the loop guards are bounded

The guards are observation checkpoints, not permanent blacklists.

- The no-op guard uses exact whole-frame state/action identity and allows an
  immediate re-issue.
- The repeat-state guard is scoped to one Python snippet.
- The click guard is scoped to one Python snippet and one exact
  `MOUSE(row,col)`.
- The click count starts from zero in the next snippet.
- The click guard wraps both ordinary `action()` calls and the toolkit's
  verified executor.

This lets the model continue an intentional long click sequence after
observing the updated board, while stopping code that blindly loops against a
stale plan.

## Local evidence

### Level-1 repeated no-op

Exact replay of 500 public histories, 68,682 actions, zero replay errors:

- 1,885 level-1 repeated no-op state/action pairs (`2.74%`);
- 107/500 runs exposed;
- zero-score cohort: 1,735 actions (`4.57%`), 94/248 runs;
- positive cohort: 150 actions (`0.49%`), 13/252 runs.

### Repeated state/action inside recorded turns

Ten-game model logs:

- startup-hardened: 395 analysis-step action groups, 54 repeated
  state/action occurrences, 5 groups with a first repeat;
- 146 actions occur after the first repeated state/action position, an upper
  bound on what the snippet guard could prevent;
- adaptive-floor: 0 repeated occurrences.

The 146-action signal is concentrated in `re86`, where one successful but
expensive tail contains repeated RIGHT/LEFT code loops.

### Repeated click coordinates

Ten-game MOUSE logs:

| Cap | Run | Groups hit | Affected games | Actions after first over-cap | Hit groups containing later completion |
|---:|---|---:|---:|---:|---:|
| 6 | startup | 5 | 2 | 22 | 3 |
| 6 | adaptive | 8 | 2 | 48 | 3 |
| 10 | startup | 1 | 1 | 5 | 0 |
| 10 | adaptive | 2 | 1 | 2 | 0 |

Cap 6 can interrupt existing successful batches, so it was rejected. Cap 10
only catches clear long-tail loops in the current logs; none of its hit groups
contains an imminent level completion.

### Death-repeat guard: rejected

Exact 500-history replay:

- 744 deaths;
- 58 repeated fatal state/action executions (`0.084%` of actions);
- 33 affected runs;
- zero-score cohort: only 6 repeated fatal actions;
- positive cohort: 52.

This is too small and too concentrated in already-positive runs to justify
another guard in H84.

## Public evidence

### Exact v2 source

The exact `31.21` v2 notebook was archived:

- notebook SHA-256:
  `7b7f3f45271cc94bc0794ae555c226d87a6d8d064cefa5379d9eed9c46039090`;
- all 32 cell source strings are identical to the `28.09` v3 notebook.

The score spread therefore reinforces run variance and the need for matched
controls.

### Completion versus efficiency

The public cosmorin 100-run calibration reports:

- mean public benchmark `47.39`;
- completion loss about `50.30` points;
- maximum efficiency loss `2.30` points;
- 25.6% of actions spent on levels that were never completed.

This changes the design priority:

- search, model checking and verification are the high-upside mechanisms;
- no-op/repeat/click guards are safety nets to reclaim time for unfinished
  levels, not the main score engine.

## Verification

- full project regression: `658 passed, 6 subtests passed`;
- H84 package validator: 52/52 checks;
- real sandbox click guard: 7/7 checks;
- 10 same-coordinate clicks execute and the 11th is refused;
- next snippet clears counts;
- an 11-click batch is rejected before the host receives an action;
- scoring prompt occurs once after toolkit installation;
- deployment audit: H66-H84 all pass;
- matched-dev launcher dry-run: both arms pass.

No kernel was pushed, no remote dev was run, and no scoring submission was
made.

## Approval phrase

`批准 ARC3 scoring-prompt vs adaptive-toolkit-click-guard matched dev，不提交`
