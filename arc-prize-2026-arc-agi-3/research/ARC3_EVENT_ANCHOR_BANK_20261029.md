# ARC3 Tufa event-anchor bank

Recorded at `2026-10-29 10:39 Asia/Shanghai`.

## Result

The public Tufa reference corpus has been converted from 500 complete action
histories into a replayable decision-anchor bank:

- 25 game clusters;
- 20 passes per game, 500 runs;
- up to 12 anchors per run;
- **5,998 raw anchors**;
- 4,080 tune anchors over 17 games;
- 1,918 holdout anchors over 8 games;
- 25 runs with aligned rich action-event logs;
- 475 runs with compact benchmark histories.

Machine artifact:

`research/ARC3_TUFA_EVENT_ANCHOR_BANK_20261029.json`

SHA-256:

`90b0f3a01264d5a6e93f54b005d47a871803edd5a35463ed922fec7e74c752cc`

Builder:

`python -m src.build_arc3_event_anchor_bank`

Validator:

`python -m src.validate_arc3_event_anchor_bank`

The validator confirms 20 passes per game, a disjoint 17/8 split, unique and
bounded anchors, at most 12 anchors per run, the six mandatory anchor types in
every run, and complete alignment for all 25 rich event logs.

Audit:

`research/ARC3_EVENT_ANCHOR_BANK_AUDIT_20261029.json`

## Exact state replay

The 5,998 anchors were replayed against the exact public environments:

- 500/500 runs completed;
- 5,998/5,998 state hashes captured;
- 4,069 unique states;
- 1,929 repeated rows;
- 0 level mismatches;
- 300/300 rich-event states matched exactly;
- no state hash crossed the 17/8 split.

Report:

`research/ARC3_ANCHOR_STATE_REPLAY_20261029.md`

Machine artifact:

`research/ARC3_EVENT_ANCHOR_STATE_REPLAY_ALL_20261029.json`

The bank stores `game_id`, pass index, action-history index, level, action,
token/latency values, split, event reasons, and source hashes. It intentionally
does not duplicate six million board cells; exact boards are recovered by
replaying the action prefix against the public environment.

## Selection

Six anchors per run are always reserved:

- start;
- pre-terminal state;
- four fixed trajectory quantiles (`20/40/60/80%`).

The remaining slots rotate across:

- level boundaries and level-completion events;
- no-change actions;
- multi-action plans;
- high generated-token states;
- high wall-clock states;
- high uncached-input states;
- action switches.

Coverage is concentrated where decisions and failure risk differ from an
evenly spaced temporal sample. Every action index is unique within a run.

## Why this is useful

The bank increases local decision-point coverage without pretending that the
5,998 anchors are independent samples. It supports:

- exact-environment state replay;
- prompt/planner evaluation on game-disjoint tune/holdout splits;
- scheduler and stopping-policy simulation;
- rare-event and cost-tail analysis;
- selecting a smaller fixed panel before expensive local model runs;
- checking whether a change only affects common online states or the hard
  level-transition/plan/repair tail.

## Variance calibration

The 500 public runs provide a same-model repeat reference:

- mean within-game score SD: `1.370817`;
- median within-game score SD: `0.833333`;
- mean within-game completed-level SD: `0.392741`;
- median within-game completed-level SD: `0.4`.

This is much smaller than the roughly `11.38` within-game score SD in the
earlier heterogeneous public four-pass aggregate. The difference reinforces
that repeated passes and model identity must be recorded separately; neither
number can be treated as a hidden-score standard error.

## Claim boundary

These are public Qwen3.6 reference histories, not production Flash-Next runs.
Only pass 0 has the rich event/transcript logs; the other 475 histories expose
actions, tokens, latency, levels, and score but not `board_changed` or
`batch_size`. Event-triggered coverage outside pass 0 therefore requires exact
environment replay before it can be used as visual/effect evidence.

The corpus is a local evaluation and decision-resolution instrument, not a
hidden leaderboard estimator. All inference and split summaries must continue
to cluster by the 25 game ids.
