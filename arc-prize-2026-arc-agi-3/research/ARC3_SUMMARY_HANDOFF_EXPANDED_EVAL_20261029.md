# ARC3 handoff-summary expanded evaluation

Recorded at `2026-10-29 05:01 Asia/Shanghai`.

## Scope

This expands the earlier four controlled summary histories into two
game-clustered panels:

- development: four checkpoints from each of the ten games in the successful
  adaptive-floor matched dev run, for 40 cases;
- holdout: one checkpoint from each of the 25 public Tufa transcripts.

The same local `Qwen/Qwen3-1.7B` instruction model was used for all prompts.
Generation was greedy with a 384-token output cap. No model training and no
Kaggle request occurred.

## Development panel

| Prompt | Fact recall | Field coverage | Mean chars |
|---|---:|---:|---:|
| generic | 22.56% | 48.57% | 1140.7 |
| H62 compact | 35.78% | 53.57% | 779.2 |
| H63 handoff | **47.10%** | **85.71%** | **611.0** |

H63 minus H62:

- game-macro fact recall `+11.31pp`, 95% game-cluster bootstrap
  `[+4.56pp, +18.80pp]`;
- game-macro field coverage `+32.14pp`, 95% interval
  `[+24.64pp, +39.29pp]`;
- mean summary length ratio `0.784`;
- fixed-label coverage `91.43%`;
- 900-character pass rate `97.5%`;
- board-dump cases `0`.

## Public transcript holdout

| Prompt | Fact recall | Field coverage | Mean chars |
|---|---:|---:|---:|
| generic | 20.08% | 38.86% | 1164.1 |
| H62 compact | 44.28% | 40.00% | 707.2 |
| H63 handoff | **56.54%** | **84.57%** | **697.8** |

H63 minus H62:

- game-macro fact recall `+12.27pp`, 95% game-cluster bootstrap
  `[+4.93pp, +20.47pp]`;
- game-macro field coverage `+44.57pp`, 95% interval
  `[+37.14pp, +51.43pp]`;
- mean summary length ratio `0.987`;
- fixed-label coverage `92.0%`;
- 900-character pass rate `92.0%`;
- board-dump cases `0`.

## H63 prompt

The handoff contract asks for exactly seven labeled bullets:

1. `CURRENT`: level/action, latest call, and progress/reset/no-op/failure;
2. `VERIFIED`: mechanics established by explicit action evidence;
3. `REFUTED`: rejected, blocked, unsafe, or no-op alternatives;
4. `OPEN`: unresolved competing hypotheses;
5. `PLAN`: the next 1-3 probes or actions and expected effect;
6. `BUDGET`: time/action budget, cooldowns, and irreversible state;
7. `LIMITS`: observation versus assumption, excluding board dumps.

## Rejected stricter variants

Two additional prompt contracts were evaluated after H63:

- `strict` required an exact
  `level=..., action=..., status=..., last=...` CURRENT syntax.
  It raised dev field coverage by `5.00pp`, but reduced exact-fact recall by
  `26.09pp` with interval `[-30.81pp, -21.68pp]`. On the holdout it also
  reduced fact recall by `26.43pp`. The rigid syntax displaced important
  mechanics and was rejected.
- `handoff_status` kept H63 but added one sentence requiring CURRENT to copy
  level, action number, and progress only from the newest update. Dev fact
  recall fell `4.36pp` with interval `[-8.94pp, -0.06pp]`; an automated
  progress-consistency audit found 9 contradictions versus 4 for H63.
  Holdout fact recall was effectively flat (`-0.56pp`). This variant was
  rejected.

The raw negative results are:

- `research/ARC3_STRICT_HANDOFF_DEV_20261029.json`
- `research/ARC3_STRICT_HANDOFF_HOLDOUT_20261029.json`
- `research/ARC3_HANDOFF_STATUS_DEV_20261029.json`
- `research/ARC3_HANDOFF_STATUS_HOLDOUT_20261029.json`

## Deterministic CURRENT repair

H64 keeps the H63 model output, then repairs only CURRENT metadata using the
harness's authoritative runtime summary. Applied to the recorded H63 outputs:

| Panel | Fact recall delta | Bootstrap 95% | Length delta |
|---|---:|---:|---:|
| dev 10x4 | **+1.95pp** | `[+0.59pp, +3.40pp]` | `+15.9` chars |
| holdout 25x1 | **+5.33pp** | `[+1.00pp, +11.00pp]` | `+18.8` chars |

Field coverage does not decrease and the 900-character pass rate is unchanged.
The exact runtime level, end-action number, progress status, and latest action
are copied from `_last_step_summary`; stale summaries are ignored. This is a
deterministic simulation on recorded outputs, not score evidence. The repair
also removes all automatically detected missing CURRENT level/step fields and
progress-status contradictions from both panels.

Simulation artifact:

`research/ARC3_SUMMARY_CURRENT_NORMALIZER_SIMULATION_20261029.json`

## Raw artifacts

- development cases:
  `research/ARC3_SUMMARY_CHECKPOINT_CASES_20261029.json`
- development result:
  `research/ARC3_SUMMARY_PROMPT_LOCAL_EVAL_CHECKPOINTS_20261029.json`
- holdout cases:
  `research/ARC3_SUMMARY_TRANSCRIPT_HOLDOUT_CASES_20261029.json`
- holdout result:
  `research/ARC3_SUMMARY_PROMPT_TRANSCRIPT_HOLDOUT_20261029.json`

## Claim boundary

The 1.7B surrogate is not the production Flash-Next model. Contexts were
trimmed to at most 12,000 characters, facts use deterministic exact-string
recall, and repeated development checkpoints are correlated within games.
The positive game-clustered holdout supports the prompt contract, not a hidden
leaderboard score.
