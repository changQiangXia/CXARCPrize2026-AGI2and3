# ARC3 compaction skill-transfer note

Recorded at `2026-10-29 04:06 Asia/Shanghai`.

## Search performed

The local `kaggle-score-climb` corpus was queried for:

- long-context compaction;
- summary memory;
- autonomous agent budget management;
- trajectory and replay evidence.

No indexed competition supplied a directly equivalent interactive-game
summary-compaction A/B. The closest transferable cases were agent workflows
whose main risk was spending the entire budget on deliberation or losing the
minimal operational state.

## Transferable rules

1. Preserve a compact operational state, not a prose retelling of every turn:
   current level, verified mechanics, ruled-out mechanics, unresolved
   alternatives, current plan, and remaining budget.
2. Treat summaries as a loss policy. Measure what was dropped, not only whether
   a summary request succeeded.
3. Keep the summary request inside the same action/time budget as gameplay.
   Frequent compaction can starve actions even when prompt tokens fall.
4. Separate the conservative path from the irreversible path. H59 uses a
   summary boundary; H60 replaces history.
5. Use the same panel and same model settings for both arms. Public ARC evidence
   with another model is a mechanism donor, not a CV estimate.
6. Do not trigger automatic replacement based on a score near miss. The
   interval and replacement policy are frozen before the run.

## Mapping to candidates

| Candidate | Skill-derived safeguard |
|---|---|
| H59 | summaries are checkpoints; normal drain remains the loss policy |
| H60 | replacement occurs only after usable summary text exists |
| H61 | rejected: explicit checklist inflated local summaries 62% |
| H62 | compact checklist preserves fields/facts while reducing local length |
| both | summaries are scheduled, bounded, and logged |
| both | thinking is disabled; output is capped at the server action limit |
| both | completion dominates token savings in the evaluation gate |

## Claim boundary

This note contains transferable engineering principles, not a score estimate.
The decisive evidence remains the matched H59/H60 dev run.
