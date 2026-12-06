# ARC3 H85 current-state effect table

Recorded:

- UTC: `2026-10-29T17:24:24Z`
- UTC+8: `2026-10-30T01:24:24+08:00`

## Position in the candidate sequence

H84 remains the primary finalist. H85 is the next single-variable ablation:

- control: H84 `intoxicatinglips/arc3-adaptive-toolkit-click-guard`;
- treatment:
  `intoxicatinglips/arc3-adaptive-toolkit-effect-table`;
- H85 SHA-256:
  `aa068fd83b590aa23a0474baf52f8bbf2de402b508ff677e3abee9cc8602b11a`.

H85 preserves H84 exactly except for:

1. appending the read-only `effect_table()` helper to the planning tool source;
2. adding a compact system-prompt instruction to consult it on repeated states;
3. binding the helper to the current sandbox state and printing its activation
   status.

## Helper contract

`effect_table(history=None, valid_actions=None, current_frame=None,
window=96)`:

- uses the latest 96 same-level history entries;
- finds entries whose pre-action visible board exactly equals the current
  board;
- classifies each observed action as:
  - `noop`;
  - `border_only`;
  - `gameplay_change`;
  - `level_completed`;
  - `game_over`;
  - `run_complete` / `done`;
  - `reset`;
- groups effects by action with occurrence counts;
- returns valid actions absent from the matching observed set;
- explicitly marks hidden-state dependence as a caveat;
- never calls `action()`.

This addresses a repeated model failure mode: reimplementing transition
analysis in ad-hoc Python, sometimes with wrong history indexing or board
comparison. The helper makes that evidence deterministic while remaining
advisory.

## Runtime verification

Real patched `ToolAgent` sandbox:

- installation succeeds;
- helper is present in the generated sandbox bootstrap;
- repeated visible state returns:

```json
{
  "status": "repeat",
  "observed_actions": {
    "UP": {"count": 1, "effects": ["noop"]}
  },
  "untried_valid_actions": ["DOWN", "LEFT", "RIGHT", "SPACE"]
}
```

- novel visible state returns `status=novel` and all valid actions untried;
- the fake action host receives zero calls;
- the scoring prompt remains present;
- the H84 no-op, repeat-state and click-coordinate guards remain active.

## Gates

- full project regression: `658 passed, 6 subtests passed`;
- H85 package validator: 48/48;
- effect-table sandbox audit: 9/9;
- deployment audit: H66-H85 all pass;
- matched-dev dry-run: H84 control and H85 treatment both valid.

No kernel has been pushed, no remote dev has been run, and no scoring
submission has been made.

## Ablation plan

`research/experiments/plans/arc3_click_guard_vs_effect_table_dev_1p.json`

Promote the helper only if:

- it is actually called in traces;
- adoption on repeated states is non-trivial;
- completed levels/RHAE are non-inferior;
- no full win is lost;
- no game loses two levels;
- token overhead does not erase the completion benefit.

Approval phrase:

`批准 ARC3 click-guard vs effect-table matched dev，不提交`
