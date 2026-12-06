# ARC3 Resume-Prune Public Evidence

Recorded: `2026-10-31T04:20:00Z`

## Sources

### Tufa winning write-up, discussion `717133`

Evidence grade: official winner write-up, public.

The Duck authors explicitly identify context management as a high-leverage
remaining direction and say the harness "can benefit from many improvements"
including "context management could be improved by compaction or adding
memory."

### Perception-Augmented Duck, discussion `743060`

Evidence grade: public controlled experiment, one-run limitations disclosed.

- Context `32k -> 64k` plus a larger output cap reduced score to `1.20`.
- Decode throughput fell from about `283 tok/s` at 4k context to `30 tok/s` at
  32k context.
- The authors describe the effect as "tokens are the real currency, not
  actions."

### Animation-agent write-up, discussion `734369`

Evidence grade: public A/B and transcript analysis.

- Every run in both arms reached the wall-clock cap.
- A `+17%` tokens-per-action increase mechanically reduced the number of moves.
- A no-op guard that saves environment actions can still lose time because
  the blocked action costs a full model turn.

### Persistence-harness component study, discussion `752191`

Evidence grade: public preprint, single run per configuration, another model.

- Direct truncation: mean RHAE `9.24`.
- Summary compaction: mean RHAE `63.08`.
- Native reasoning replay: `71.83`.
- Removing the persistent notes instruction dropped compaction to `36.32`.

Caveat: the result uses Gemini 3.8 Flash and includes a replaced-run
amendment. It establishes a strong mechanism lead, not a Qwen/Flash-Next score
claim.

### Controlled harness notes, discussion `743723`

Evidence grade: public single-family controlled study.

- Most added prompt/scaffold layers scored at or below baseline.
- Repeated actions and stalled-level counters predict early goal failure
  poorly at the time they occur.
- The decisive divergence is usually an early goal judgment.

This independently supports holding the goal-reset candidate and treating
stall detection as telemetry, not a score mechanism.

### No-action collapse observation, discussion `743319`

Evidence grade: public offline observation, one run per configuration.

A fine-tune that repeatedly replayed the same "you have not acted" context
entered more than one thousand consecutive no-action turns. Explicitly telling
the model that the previous turn did nothing interrupted the loop.

This supports removing repeated scheduling recaps from persistent history while
keeping the current resume prompt.

## Implication for resume pruning

The public evidence independently supports three points:

1. context length is a latency and decision-throughput constraint;
2. repeated, unchanged scheduling context is not valuable task evidence;
3. the opening-soon hypothesis matters more than late stall interventions.

`ARC3_PRUNE_CONTROL_CONTEXT=1` is a surgical response to points 1 and 2. It does
not add model tokens or extra summary requests, unlike generic rolling
compaction. It still needs action-quality evidence before dev because the
public sources are noisy and use different model/harness combinations.

## Links

- https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/717133
- https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/743060
- https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/734369
- https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/752191
- https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/743723
- https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/743319
