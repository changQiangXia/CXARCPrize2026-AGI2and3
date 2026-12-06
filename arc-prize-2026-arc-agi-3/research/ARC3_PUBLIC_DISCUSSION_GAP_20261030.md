# ARC3 public discussion gap check

Recorded:

- UTC: `2026-10-30T14:10:18Z`
- UTC+8: `2026-10-30T22:10:18+08:00`

A single bounded ingest of the latest 50 hot ARC3 discussions was performed
through the NVIDIA Kaggle skill. The most relevant source is discussion
`744792`, which compares the three Milestone 2 winners:

- dfranzen: 27.89 public LB;
- lordhansolo: 23.84;
- sirikilohit: 22.53.

The comparison highlights mechanisms not yet activated in the current
AGI Boys tree challenger:

- strategy-audit prompt after a level consumes a large share of its time;
- context watermarks and blockwise history trimming;
- a swappable per-game Python workspace;
- solved-level rule/action memory and token-estimate guards.

The current AGI Boys v83 control already preserves the public harness,
segmentation, level-transfer prompt, context drain, persistent functions, and
pinned solved-level memory from the source lineage. The remaining items are
not implemented because they are not isolated by local evidence and would
require a new matched dev arm. They are retained as leads, not promoted.

No code or candidate was changed by this discussion check.

Evidence cache:
`/root/autodl-tmp/data/discussions.db`

## Correction after code-level audit

Corrected:

- UTC: `2026-10-30T14:49:22Z`
- UTC+8: `2026-10-30T22:49:22+08:00`

The earlier list above was too coarse. AGI Boys v83 already implements the
context-watermark mechanism:

- `LOCAL_ANALYZER_CONTEXT_WINDOW=(116+12)*1024`;
- `LOCAL_ANALYZER_MAX_OUTPUT=12*1024`;
- effective input budget about `118,272` tokens;
- `ARC3_CONTEXT_DRAIN_TOKENS=58*1024`;
- `ARC3_HISTORY_ASSISTANT_TURNS=150`;
- `ARC3_HISTORY_TURN_DRAIN=30`;
- token-trim and turn-drain coalescing enabled.

The v11 ten-game replay also exhibits a large prompt drop in 8/10 games, with
maxima between about `105k` and `117k` prompt tokens. Context watermarks and
blockwise trimming are therefore not an unactivated gap.

The strategy audit was implemented as a separate, locally validated candidate:
`kaggle_kernels/arc3_agi_boys_strategy_audit/`. It is not pushed and has no
Kaggle evidence. See
`ARC3_AGI_BOYS_STRATEGY_AUDIT_20261030.md`.
