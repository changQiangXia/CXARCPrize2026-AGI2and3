# ARC3 memory-v3 startup vs pure-summary-current dev request

Top rescue validation after adaptive-floor online zero.

Approval phrase:

`批准 ARC3 memory-v3-startup vs pure-summary-current matched dev，不提交`

## Arms

- control:
  `intoxicatinglips/arc3-memory-v3-startup-hardened`
  version 1;
- treatment:
  `intoxicatinglips/arc3-memory-v3-pure-summary-current`
  version 1.

One non-competition pass over the exact ten-game panel, ten active streams, and
a 45-minute per-game limit.

## Why H66

Adaptive-floor v1 scored `0.00` online. H66 restores the original memory-v3
policy and startup-hardened control path. It removes the adaptive module,
dynamic context/image controller, and adaptive circuit breaker entirely.

The only added behavior is the summary/current stack:

- H57 truncation retry patch;
- H63 handoff prompt;
- H64 deterministic CURRENT repair;
- pure summary activation.

## Required receipts

- both arms complete all ten games;
- baseline startup cells remain unchanged;
- summary attempts, accepted summaries, and CURRENT consistency;
- no summary-driven action starvation;
- per-game score, levels, actions, tokens, and wall-clock;
- all incumbent wins preserved;
- no systemic failure marker.

## Decision

No scoring submission is authorized. This pair determines whether any summary
layer can remain in the finalist path after the adaptive-floor zero.
