# ARC3 expanded summary-checkpoint results

Recorded at `2026-10-29 09:36 Asia/Shanghai`.

## Design

The evaluation expands the prior 25-transcript/one-position check into:

- 25 public games;
- four fixed transcript positions per game (`0.10`, `0.35`, `0.60`, `0.85`);
- 100 informative checkpoints;
- a game-hash split fixed before evaluation:
  - tune: 17 games / 68 cases;
  - holdout: 8 games / 32 cases.

Model: local `Qwen/Qwen3-1.7B`.

Generation: greedy, initial cap 384 tokens, serial, no training.

## Primary result at the 384-token cap

| Prompt | Fact recall | Field coverage | Mean chars | Tokens | Seven-label coverage |
|---|---:|---:|---:|---:|---:|
| compact | 43.28% | 45.86% | 642.3 | 185.3 | 2.14% |
| handoff | **61.21%** | **87.43%** | 677.2 | 203.7 | **94.71%** |

Handoff minus compact, game-macro:

- fact recall **+17.93pp**;
- game-cluster bootstrap 95%
  `[+13.80pp, +21.99pp]`;
- field coverage **+41.57pp**;
- game-cluster bootstrap 95%
  `[+36.71pp, +46.57pp]`;
- summary length ratio `1.054`;
- no board dumps in either arm.

### Tune 17 games

| Prompt | Fact recall | Field coverage |
|---|---:|---:|
| compact | 43.54% | 44.75% |
| handoff | **61.06%** | **86.97%** |

Fact recall delta `+17.53pp`, W/T/L `16/0/1`.
Field coverage delta `+42.23pp`, W/T/L `17/0/0`.

### Locked holdout 8 games

| Prompt | Fact recall | Field coverage |
|---|---:|---:|
| compact | 42.73% | 48.21% |
| handoff | **61.51%** | **88.39%** |

Fact recall delta `+18.78pp`, W/T/L `8/0/0`, bootstrap
`[+13.18pp, +23.11pp]`.

Field coverage delta `+40.18pp`, W/T/L `8/0/0`, bootstrap
`[+32.59pp, +48.66pp]`.

## Generation-cap audit

Four checkpoints hit the 384-token cap in at least one arm. They were rerun
serially with a 1024-token cap:

`research/ARC3_SUMMARY_TRANSCRIPT_CAP_HIGHCAP_EVAL_20261029.json`

Handoff:

- no cap hits at 1024;
- mean completion `326.5` tokens;
- maximum completion **407 tokens**;
- game-macro fact recall `51.25%`;
- game-macro field coverage `78.57%`.

Compact:

- two of four cases still hit 1024 tokens and produced `2399` and `2492`
  characters;
- the compact prompt therefore degenerates into rambling on difficult
  histories, while handoff terminates under 407 tokens.

This corrects the earlier interpretation: the prior maximum of exactly 384 was
caused by the evaluation cap, not a measured natural maximum. On the cap-hit
cases, handoff's natural maximum is 407 tokens. The H68/H69 4096-token summary
limit has approximately 10x local headroom, though the production Flash-Next
model remains unmeasured.

Two handoff summaries exceeded the 900-character target (`1307` and `1407`
characters) even though they emitted all seven fields and stayed under the
token cap. The 900-character target is therefore a soft concision constraint,
not a hard parser invariant.

## Decision

- Keep the seven-field handoff prompt over the compact prompt.
- Remove the old claim that all natural summaries ended by 384 tokens.
- Treat H68/H69's 4096-token cap as locally supported but still requiring
  production-dev confirmation.
- Do not promote H72 until H71 and the H68/H69 summary branch independently
  pass matched safety gates.

## Claim boundary

This is a 1.7B prompt-quality surrogate on public transcripts. Four checkpoints
per game remain correlated within game and are reported as game clusters.
Although the 17/8 split was fixed for this run, the games had been inspected in
earlier project work. These results support prompt transfer and cap behavior,
not hidden leaderboard score.
