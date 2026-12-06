# ARC3 H86 automatic repeated-state evidence

Recorded:

- UTC: `2026-10-29T17:26:22Z`
- UTC+8: `2026-10-30T01:26:22+08:00`

## Candidate

- kernel: `intoxicatinglips/arc3-adaptive-toolkit-auto-evidence`;
- SHA-256:
  `7f3dfd49d9ee75b8923d65322dd6fbc367e0d46e6010ffaedfe482c1a64c4014`;
- control: H85 `intoxicatinglips/arc3-adaptive-toolkit-effect-table`;
- plan:
  `research/experiments/plans/arc3_effect_table_vs_auto_evidence_dev_1p.json`.

H86 keeps H85's on-demand `effect_table()` helper and adds automatic evidence
injection at the host prompt boundary.

## Trigger and rendering

The host analyzes the latest 96 same-level history entries. Evidence is added
only when a pre-action visible board exactly equals the current board.

Injected line:

```text
Exact visible-state action evidence (provisional if hidden state differs):
UP=noopx1. Untried valid actions: DOWN, LEFT, RIGHT.
```

The line is inserted immediately before the tool instructions, adjacent to
the current valid-actions line. A novel visible state receives no extra text.

The rendering layer:

- does not call `action()`;
- does not select an action;
- does not mutate game state;
- changes only the user prompt, not the fixed system prompt;
- caps observed actions at five and untried actions at eight.

## Why this is stronger than an optional helper

Public evidence shows that merely offering a new view does not guarantee the
model uses it. H85 therefore can be inert. H86 guarantees that repeated-state
evidence is actually present at the decision point.

The trigger is intentionally narrow:

- exact full visible board;
- same level;
- trimmed recent history only;
- no permanent state table;
- hidden-state dependence is stated explicitly.

## Real ToolAgent verification

Using the actual patched `ToolAgent` class and prompt-rendering method:

- repeated state adds the evidence line;
- `UP=noopx1` is reproduced exactly;
- untried actions `DOWN, LEFT, RIGHT` are exact;
- novel state adds nothing;
- system guidance is present;
- scoring prompt prefix is preserved;
- all H84 loop guards and H85 effect-table binding remain active.

## Gates

- H86 package validator: 49/49;
- automatic-evidence host rendering: 7/7;
- deployment audit: H66-H86 all pass;
- matched-dev dry-run: H85 control and H86 treatment both valid.

No kernel has been pushed, no remote dev has been run, and no scoring
submission has been made.

## Promotion conditions

Promote automatic evidence only if:

- injections occur on repeated-state turns;
- completed levels/RHAE are non-inferior;
- no full win is lost;
- no game loses two levels;
- prompt overhead remains bounded;
- the model does not overfit the evidence line or repeat known actions to
  trigger it.

Approval phrase:

`批准 ARC3 effect-table vs auto-evidence matched dev，不提交`
