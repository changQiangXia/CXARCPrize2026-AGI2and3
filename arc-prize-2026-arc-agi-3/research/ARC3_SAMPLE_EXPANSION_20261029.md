# ARC3 local sample expansion

Recorded at `2026-10-29 09:40 Asia/Shanghai`.

Updated at `2026-10-29 10:39 Asia/Shanghai` with the machine-readable Tufa
event-anchor bank.

## Goal

Increase local decision resolution without treating repeated, correlated
samples as independent evidence.

The expanded samples are split into four layers:

1. rare response windows for length, context, and reset failures;
2. prompt/checkpoint cases across games, levels, and transcript positions;
3. exact-engine counterfactual branches for action operators;
4. complete-game passes for score and completion gates.

## Rare response bank

Source: startup-hardened ten-game control, 830 recorded responses.

Machine artifact:

`research/ARC3_LENGTH_RISK_BANK_20261029.json`

Method report:

`research/ARC3_LENGTH_RISK_BANK_20261029.md`

The bank retains all seven output-limit positives and selects up to two matched
non-length controls per positive from the same game. It records near-limit,
high-context, and post-trim windows separately. It is for mechanism verification,
not hidden-score estimation.

## Expanded summary checkpoints

Source: 25 public Tufa pass-0 transcripts.

Machine artifact:

`research/ARC3_SUMMARY_TRANSCRIPT_EXPANDED_CASES_20261029.json`

Selection:

- 25 games;
- four fixed transcript positions per game: `0.10`, `0.35`, `0.60`, `0.85`;
- 100 informative checkpoints total;
- game-hash split fixed before evaluation;
- 17 tune games / 68 cases;
- 8 holdout games / 32 cases.

Repeated checkpoints within a game remain one cluster. Reported confidence
intervals must bootstrap by game.

The local Qwen3-1.7B surrogate evaluated `compact` versus `handoff` serially.
The initial 384-token sweep found nearly identical conclusions on tune and
locked holdout:

- handoff fact recall `+17.93pp` overall;
- handoff field coverage `+41.57pp` overall;
- holdout fact recall `+18.78pp`, W/T/L `8/0/0`;
- holdout field coverage `+40.18pp`, W/T/L `8/0/0`.

Four checkpoints hit the initial cap and were rerun at 1024 tokens. Handoff had
no cap hits and a measured maximum of 407 tokens. Compact still hit 1024 on two
cases and produced 2399/2492 characters. The 4096 production cap therefore has
strong local headroom while also bounding compact rambling.

Outputs:

- `research/ARC3_SUMMARY_TRANSCRIPT_EXPANDED_EVAL_20261029.json`
- `research/ARC3_SUMMARY_TRANSCRIPT_EXPANDED_AUDIT_20261029.json`
- `research/ARC3_SUMMARY_TRANSCRIPT_CAP_CASES_20261029.json`
- `research/ARC3_SUMMARY_TRANSCRIPT_CAP_HIGHCAP_EVAL_20261029.json`
- `research/ARC3_SUMMARY_TRANSCRIPT_EXPANDED_RESULTS_20261029.md`

## Full-history event anchors

The Tufa benchmark's 500 complete action histories now produce a replayable
game-clustered anchor bank:

- 25 games x 20 passes;
- 5,998 raw anchors;
- 17-game / 4,080-anchor tune split;
- 8-game / 1,918-anchor holdout split;
- 12 anchors per run selected from start/terminal/quantile/event strata.

Artifact:

`research/ARC3_TUFA_EVENT_ANCHOR_BANK_20261029.json`

Method and limitations:

`research/ARC3_EVENT_ANCHOR_BANK_20261029.md`

This is the first state bank large enough to support meaningful tail and
mechanism analysis without duplicating board data. State restoration remains a
separate exact-environment step.

That exact replay is now complete: all 5,998 anchors have board-state hashes,
map to 4,069 unique states, and the 300 rich-event states match exactly.

`research/ARC3_ANCHOR_STATE_REPLAY_20261029.md`

## Counterfactual and full-game layers

Existing exact-engine and route datasets remain available:

- 500 public first-level histories;
- 623 successful-route checkpoints over 24 games;
- 1,298 mixed click/control windows;
- 701 confirmed MOUSE windows;
- 11 Skyfall generated games with five validated layout seeds each.

These artifacts should be used to expand decision-point coverage, not reported
as independent hidden games.

## Evaluation rule

No augmentation, repeated pass, or adjacent checkpoint is counted as a new
game cluster. A promotion decision must report:

- game-macro effect;
- game-cluster bootstrap interval;
- coverage by level depth;
- completed-level safety;
- worst-game regression;
- token/action cost;
- generation-cap hits;
- the fixed tune/holdout split used.
