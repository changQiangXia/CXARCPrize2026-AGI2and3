# ARC3 pure-summary compaction vs replacement dev request

Approval phrase:

`批准 ARC3 pure-summary-compaction vs pure-summary-replacement matched dev，不提交`

## Arms

- control:
  `intoxicatinglips/arc3-memory-v3-pure-summary-current-compaction`
  version 1 (`SUMMARY_REPLACES_HISTORY=0`);
- treatment:
  `intoxicatinglips/arc3-memory-v3-pure-summary-current`
  version 1 (`SUMMARY_REPLACES_HISTORY=1`).

One non-competition pass over the exact ten-game panel, ten active streams, and
a 45-minute per-game limit.

## Why

Adaptive-floor v1 scored `0.00` online. Both arms now use startup-hardened
memory-v3 without the adaptive module or controller. They differ only in the
summary loss policy after an accepted summary.

## Required receipts

- both arms complete all ten games;
- summary attempt/acceptance counts;
- replacement/compaction boundary counts;
- post-summary action starvation;
- CURRENT consistency and summary length;
- per-game score, levels, actions, tokens, and wall-clock;
- no lost incumbent full win;
- no systemic failure marker.

## Decision

No scoring submission is authorized. This pair chooses the summary loss policy
for the de-adapted stack.
