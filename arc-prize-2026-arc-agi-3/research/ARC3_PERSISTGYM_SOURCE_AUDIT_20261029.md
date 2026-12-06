# ARC3 PersistGym source audit

Recorded at `2026-10-29 04:03 Asia/Shanghai`.

## Source

- repository: `https://github.com/raimondasl/persistgym`
- local checkout: `external/persistgym`
- commit: `a1d0e6195b64003b6554bffd68f3c88cb0ac9143`
- commit date: `2026-10-27T18:04:23-04:00`
- license: MIT

This checkout was used only for source and result inspection. No API/model call
or paid experiment was run.

## Relevant implementation

The rolling-summary configuration corresponding to discussion `752191`:

```text
context capacity:          1,048,576 tokens
summary trigger:             175,000 tokens
trigger/context ratio:       0.166893
summary output budget:        65,536 tokens
recent tokens retained:            0
policy: summary replaces transcript
oldest-turn trimming:          disabled
```

Patch `0018` raised the summary output cap from 8,192 to 65,536 because
thinking-heavy games could consume 8,192 tokens before writing summary text.

The harness invokes summarization from provider-reported total tokens. A
successful summary replaces earlier history with a bridge. Failed, incomplete,
or empty summaries leave the history unchanged and can be retried.

At high thinking, the original 8,192 output cap could be exhausted by reasoning
before any summary text was written. Several runs ended after repeated empty
summary attempts. The final profile moved the summary cap to 65,536; successful
S4 summaries then used at most 3,073 output tokens. H59/H60 avoid this specific
failure by explicitly disabling summary thinking while keeping the 12,288
server output envelope.

The counted S1/S2 block mixes summary caps because replacements occurred after
the cap was raised: five of eight counted S1/S2 runs used 65,536 and three used
8,192. This is another source of variance in the public means.

## Measured public evidence

The committed exploratory compaction analysis reports:

| Configuration | Counted runs | Compactions | Steps |
|---|---:|---:|---:|
| S1 summary replacement | 4 | 120 | 758 |
| S2 summary replacement, notes off | 4 | 142 | 977 |
| S4 provider adapter | 4 | 132 | 737 |

S1 therefore compacted once every 6.3 steps. The path decomposition reports
four-game mean RHAE:

| Configuration | Mean RHAE |
|---|---:|
| S0 direct truncation | 9.24 |
| S1 summary replacement | 63.08 |
| S2 S1 without notes instruction | 36.32 |
| S4 native reasoning replay | 71.83 |

Counted S1 scores by game were `FT09 100.00`, `SB26 100.00`, `R11L 11.21`, and
`CD82 41.11`. The same-family re-run swings are large: FT09 S0 was `58.17` and
`18.11`; FT09 S2 was `71.43` and `18.06`; CD82 S1 was `14.29` and `41.11`.

The source itself states that the decomposition has one counted run per game
and configuration and uses Gemini 3.8 Flash. It does not establish a
Qwen3.8-Flash-Next score gain.

## Transfer decisions

1. H59's interval was changed from 32,768 to 8,192 tokens. The historical
   growth proxy then projects about 26.7 compactions per game, close to the
   public S1 rate of about 30 per game.
2. H59 remains the conservative arm: summaries append and ordinary drain may
   stop at a summary boundary.
3. H60 was added as the public-parity loss-policy arm:
   `ARC3_SUMMARY_REPLACES_HISTORY=1`.
4. H60 retains the action output limit of 12,288 and leaves summary thinking
   disabled, avoiding the public profile's 8,192-token empty-summary failure
   mode without raising output beyond the server envelope.
5. No oldest-turn trim bypass was added because the adaptive controller owns
   bounded drain behavior; H60's replacement branch resets history after a
   usable summary.

## Local request-growth exposure

The historical matched dev logs provide a coarse trigger proxy:

| Run | 8,192-token proxy intervals |
|---|---:|
| startup-hardened control, 10 games | 294 |
| adaptive floor, 10 games | 267 |
| combined | 561 |

This is not an exact trajectory replay. It indicates roughly 27-29 summary
attempts per game-run at the chosen interval.

## Claim boundary

This audit supports parameter calibration and a two-arm experiment. It does not
establish that H59 or H60 improves our hidden leaderboard score.
