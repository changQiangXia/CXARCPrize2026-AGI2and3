# ARC3 solved-memory exposure audit

Recorded at `2026-10-29 10:47 Asia/Shanghai`.

## Scope

Source: startup-hardened memory-v3 ten-game dev request logs.

The audit finds the exact `SOLVED LEVELS` block in system messages and pairs
each request with its following response. Token counts use the local
Qwen3-1.7B tokenizer as a convenient surrogate; production uses Flash-Next.

Machine artifact:

`research/ARC3_SOLVED_MEMORY_EXPOSURE_20261029.json`

Command:

```bash
/root/miniconda3/envs/kaggle/bin/python \
  -m src.audit_arc3_solved_memory_exposure
```

## Results

- 10 games;
- 836 requests;
- 441 requests contain the solved-memory block (`52.75%`);
- only 22 distinct memory blocks across those requests, about 2.2 per game;
- memory block length:
  - median `5,225` characters;
  - mean `4,760.9` characters;
  - maximum `6,586` characters;
  - total `2,099,570` characters;
- tokenizer-surrogate block size:
  - median `1,607` tokens;
  - mean `1,460.6` tokens;
  - maximum `2,150` tokens;
- median block share of the full request: `1.77%`;
- mean block share: `1.85%`;
- maximum block share: `4.97%`;
- 27 of 435 matched requests exceed `3%`; none exceed `5%`.

Rule-only ablation:

- removing the success-action and winning-reasoning lines reduces the block
  from 5,225 to 1,996 characters at the median;
- surrogate token cost falls from 1,607 to 526 at the median;
- total block tokens fall by `66.35%`;
- all rule text and the per-level `cleared after N actions` summary remain.

Rule content is not vacuous. The 22 distinct blocks contain 93 rule-line
instances; 87 state a concrete goal/control/level mechanic and only 6 are
`not stated`. After exact text deduplication there are 51 distinct rule
strings, 50 of them concrete. The retained rules include movement rates,
control cycling, mirror mechanics, lethal threats, HUD interpretation, and
target-matching conditions.

This makes rule-only memory a distinct, testable midpoint between the full H71
memory and H76 memory-off. It is packaged as H77:

`research/experiments/H77_RULE_ONLY_MEMORY.md`

Reasoning-only removal:

- removing only winning-reasoning lines reduces the median block from 5,225 to
  2,987 characters and from 1,607 to 878 tokens;
- aggregate memory tokens fall by `44.66%`;
- rules, action counts, and action traces remain.

This is packaged as H78:

`research/experiments/H78_MEMORY_NO_REASONING.md`

Corrected action-trace transfer is weak: over 45 adjacent level transitions,
the previous level's last-30-action trace matches the next level's first
action `17.78%` of the time versus a `14.35%` distribution baseline, and the
first-30 positional match is `14.56%`.

`research/ARC3_ACTION_TRACE_TRANSFER_20261029.md`

The small number of unique blocks matters. Memory text is stable across long
runs and changes only when a new solved-level record is materialized, so the
observed exposure is not equivalent to repeatedly rewriting a 5k-character
prefix on every request. Conversely, a one-level change invalidates the
prefix and forces a fresh cache read, so the number of transitions remains
operationally relevant.

## Interpretation

Memory-off is behaviorally active, not cosmetic. It removes between 408 and
2,150 prompt tokens on the affected requests, with a median near 1.6k tokens.
The current ten-game evidence nevertheless suggests that memory is not the
main context-pressure mechanism: it rarely exceeds 2% of the prompt.

The unresolved question is therefore factual quality:

- does the retained successful action sequence help a later level;
- does stale or game-level-overgeneralized advice anchor the model;
- does memory cause extra re-probing or premature transfer;
- does it protect mechanics across resets and same-level retries.

H76 isolates this question on H71. Its local installer is a strict no-op when
`ARC3_SOLVED_LEVEL_MEMORY=0`, while the module and scoring prompt remain
byte-exact.

## Claim boundary

This is measured exposure in one public dev run, not a causal score result.
Repeated memory blocks are cache observations, not independent examples, and
tokenizer-parity with Flash-Next is approximate.
