# ARC3 zero-tool length retry exposure

Recorded at `2026-10-29 06:05 Asia/Shanghai`.

## Startup-hardened control

- zero-tool `finish_reason=length` responses: `7`;
- affected games: `ar25`, `lp85`, `r11l`, `re86`, `tu93`;
- completion tokens spent on failed replies: `86,016`;
- immediate retries that recovered with a tool call: `7/7`;
- retry completion tokens mean: `1,438.1`;
- retry prompt delta median: `+13,272` tokens;
- retry prompt delta range: `-50,976` to `+13,363`.

## Adaptive-floor run

- zero-tool length responses: `5`;
- affected games: `re86`, `tr87`, `tu93`;
- failed completion tokens: `61,440`;
- immediate retries that recovered: `5/5`;
- retry completion mean: `2,851.4`;
- retry prompt delta median: `+12,927`.

## Interpretation

Every observed zero-tool length failure recovered on the next response, but the
failed reply itself consumed the entire 12,288-token output ceiling. The
immediate retry commonly retained about 13k additional prompt tokens.

H57 fixes the retry classifier for every output-limit response. H58 reduces
the retained dead-reasoning context after the failed reply. H70 packages only
those two process fixes on the exact startup-hardened policy base.

This is process-waste evidence, not a complete-game score estimate.

Raw artifact:
`research/ARC3_LENGTH_RETRY_EXPOSURE.json`
