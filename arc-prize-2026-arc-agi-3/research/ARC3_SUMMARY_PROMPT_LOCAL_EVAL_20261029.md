# ARC3 summary-prompt local surrogate evaluation

Recorded at `2026-10-29 04:25 Asia/Shanghai`.

## Scope

This is a local prompt-quality screen, not a score estimate.

- model: public `Qwen/Qwen3-1.7B` instruction model;
- model license: Apache-2.0;
- model revision: `70d244cc86ccca08cf5af4e1e306ecf908b1ad5e`;
- inference only, no training;
- four controlled ARC-AGI-3 continuation histories;
- greedy decoding, 384 max new tokens;
- the same current-state context for every prompt.

Raw result:

`research/ARC3_SUMMARY_PROMPT_LOCAL_EVAL.json`

Weight hashes:

- shard 1:
  `169ad53ec313c3a34b06c0809216e4fc072cce444a5d4ff2b59690d064130ed5`;
- shard 2:
  `912becff8d60672aa8628ef08c05898d9adf17c2ad4ae3caf99b065622fdeff9`.

## Results

| Prompt | Fact recall | Field coverage | Mean chars | Relative length |
|---|---:|---:|---:|---:|
| generic summary prompt | 0.8490 | 0.7500 | 688.3 | 100.0% |
| original structured H61 | 0.9268 | 0.8929 | 1114.8 | 162.0% |
| compact structured H62 | **0.9545** | **0.8214** | **608.8** | **88.4%** |

Compact H62 relative to generic:

- fact recall `+10.56` percentage points;
- field coverage `+7.14` percentage points;
- mean summary length `-11.55%`.

H61 relative to generic:

- fact recall `+7.78` percentage points;
- field coverage `+14.29` percentage points;
- mean summary length `+61.97%`.

## Decision

H61 passes retention but fails its pre-registered ≤25% summary-length gate.
It is rejected as a submission candidate and retained as evidence.

H62 passes the local surrogate gate:

- positive exact-fact recall;
- positive field coverage;
- length below 125% of generic.

H62 adds a compact contract: 7-10 bullets, no repeated facts, no board dumps,
all seven field classes, and a 900-character target.

## Failure observed

The original structured prompt caused the 1.7B model to repeat the same plan
and timer facts in the click-selection case. H62's no-repetition and brevity
override remove that behavior in all four controlled cases.

## Claim boundary

Qwen3-1.7B is not the production Qwen3.8-Flash-Next model. The four histories
are controlled summaries of realistic ARC3 continuation state, not complete
game trajectories. This experiment selects a safer prompt candidate; only the
matched H60/H62 run can test full-game behavior.
