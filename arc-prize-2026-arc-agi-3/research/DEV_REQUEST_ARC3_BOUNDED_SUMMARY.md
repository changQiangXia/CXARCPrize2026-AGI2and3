# ARC3 bounded summary-output dev request

Approval phrase:

`批准 ARC3 pure-summary-bounded vs pure-summary matched dev，不提交`

## Arms

- control:
  `intoxicatinglips/arc3-memory-v3-pure-summary-current`
  version 1 (`SUMMARY_MAX_GEN=12288`);
- treatment:
  `intoxicatinglips/arc3-memory-v3-pure-summary-current-bounded`
  version 1 (`SUMMARY_MAX_GEN=4096`).

One non-competition pass over the exact ten-game panel, ten active streams, and
a 45-minute per-game limit.

## Why

The observed surrogate summaries used at most 384 completion tokens, while the
production cap is 12,288. H68 tests whether a 4,096 cap preserves summary
quality while reducing worst-case summary time.

## Required receipts

- summary accepted/rejected counts;
- finish reason `length` and incomplete-summary counts;
- summary generation tokens and wall-clock;
- action starvation;
- score, levels, and wins;
- no lost incumbent win;
- no systemic failure.

## Decision

No scoring submission is authorized.
