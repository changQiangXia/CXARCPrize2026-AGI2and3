# ARC3 H87 Qwen Advisor Safe Gate

Recorded: `2026-10-31T04:35:00Z`

## Why revisit H87

H87 is the only existing treatment in the current worktree with remotely
observed advisor activity:

- control mean RHAE: `65.144`;
- H87 v7 mean RHAE: `77.183`;
- paired mean delta: `+12.038`;
- score outcomes: `5 wins / 4 ties / 1 loss`;
- completed levels: `60 -> 61`;
- 498 advisor calls, 43 triggers, 27 inferences, 23 injected including cache;
- 0 advisor errors.

The run failed the hard gate because `tu93` fell `8 -> 5` levels.

## Attribution from logged decisions

The v7 artifact log collapsed every game into
`qwen_action_advisor/artifacts.jsonl`, so the first task was retrospective
state matching.

Exact evidence, level, last-action, visual-repeat, and context matching mapped
`21 / 27` artifact decisions, including `13` accepted decisions:

- `tu93`: 6;
- `sb26`: 6;
- `sc25`: 1.

One accepted decision remained unmatched. The key tu93 decisions were:

| Level | Recommendation | Reproduced margin | Prior action effect |
|---:|---|---:|---|
| 2 | UP | 0.000 | gameplay_change |
| 3 | UP | 0.308 | gameplay_change / level_completed |
| 4 | RIGHT | 0.133 | gameplay_change / level_completed / **game_over** |
| 5 | LEFT | 0.157 | gameplay_change / level_completed / **game_over** |
| 6 | UP | 0.118 | gameplay_change |
| 6 | RIGHT | 0.072 | gameplay_change |

Two tu93 recommendations proposed an action already observed to cause
`game_over` in the same evidence window. The v7 source did not contain the
later evidence veto. A current-model rerun reproduced all six actions.

At a `0.3` margin gate, single-control skip, and the no-op/game-over evidence
veto:

- 2 of 13 exact-matched accepts remain;
- all 6 sb26 single-control decisions are skipped as non-actionable;
- the sc25 positive decision remains;
- only the early tu93 level-3 decision remains;
- both game-over repeats are vetoed, along with three low-margin decisions.

Behavioral follow-through sharpens the result:

- 6 of the 13 exact accepted recommendations appear in the model's next
  analysis batch;
- the other 7 recommendations were not followed, so removing them has no
  direct action-level effect;
- at margin `0.3` plus single-control skip and evidence veto, one followed
  recommendation remains: the early tu93 level-3 action;
- both followed tu93 game-over repeats are blocked.

This is retrospective mechanism evidence, not a counterfactual score.

## Additional runtime defects

Two concrete bugs explain why prior telemetry and gates were unreliable:

1. `_game_key` returned the runtime state's parent directory, usually
   `artifacts`, instead of the game ID in the state filename. Per-game calls,
   budgets, cooldowns, cache state, and metrics were therefore shared.
2. The advisor cache key omitted the game ID, so identical boards in different
   games could reuse another game's recommendation.

Both are fixed in the candidate:

- game IDs are extracted from names such as
  `ar25-0c556536_p0_tool_runtime_state.json`;
- cache keys include `game`;
- metric files are separate per game.

## Candidate

- candidate directory:
  `kaggle_kernels/arc3_qwen_advisor_safe_gate/`;
- kernel:
  `intoxicatinglips/arc3-qwen-advisor-safe-gate`;
- notebook SHA-256:
  `e7346cdf50799fdcd15c803fe0a00acac1abff52c3427b714d4550fc33961608`;
- advisor source SHA-256:
  `48967c816c558f7d7338821a684fb0ef0eb48ceab36ac6a8946b4e12c092d577`;
- first-token margin threshold: `0.3`;
- single-control states are skipped as non-actionable;
- evidence vetoes: `noop`, `game_over`;
- max calls: 3 per game, 2 per level, 12-second cooldown;
- current runtime identity and cache isolation fixes included.

Static candidate validation passes. Advisor tests pass, including cross-game
metric separation and single-control skipping.

## Decision

Status: `rejected_attribution_no_behavioral_divergence`.

This is materially stronger than a cosmetic prompt change: it revisits an
active treatment with a positive remote mean, identifies the specific negative
tail, and fixes both the behavioral gate and the telemetry identity bugs.

The later behavioral-effect audit is decisive:

- 6 accepted decisions have a matching H84 control board/level;
- 5 are comparable to a known next batch;
- in all 5, v7's first action equals the control's first action;
- all 4 followed comparable recommendations were already the control's first
  action;
- causal action divergences are 0.

Therefore v7's aggregate gain cannot be attributed to Qwen. The candidate is
rejected as a dev justification.

Evidence: `research/ARC3_QWEN_BEHAVIORAL_EFFECT_20261031.json`.
