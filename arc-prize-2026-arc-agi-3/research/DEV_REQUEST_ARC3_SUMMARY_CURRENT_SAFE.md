# ARC3 memory-v3 startup vs de-adapted summary-current dev request

> Superseded by `DEV_REQUEST_ARC3_PURE_SUMMARY_CURRENT.md`. H65 remains an
> intermediate ablation, while H66 removes the adaptive dead-code surfaces.

Recommended post-zero rescue validation.

Approval phrase:

`批准 ARC3 memory-v3-startup vs summary-current-safe matched dev，不提交`

## Arms

- control:
  `intoxicatinglips/arc3-memory-v3-startup-hardened`
  version 1;
- treatment:
  `intoxicatinglips/arc3-memory-v3-summary-current-safe`
  version 1.

One non-competition pass over the exact ten-game panel, ten active streams, and
a 45-minute per-game limit.

## Why

Adaptive-floor v1 scored `0.00` online. H65 removes the adaptive context,
dynamic drain, and dynamic image controller, while retaining the summary
replacement, handoff prompt, and deterministic CURRENT repair that passed local
prompt evaluations.

This is the first candidate after the zero that returns the resource policy to
the original memory-v3 behavior.

## Required receipts

- both arms complete all ten games;
- adaptive controller status disabled;
- summary attempts, accepted summaries, length, and CURRENT consistency;
- no summary-related action starvation;
- per-game score, levels, actions, tokens, and wall-clock;
- no loss of incumbent full wins;
- no traceback, OOM, kernel death, or benchmark failure.

## Decision

No scoring submission is authorized by this request. It only determines
whether the de-adapted summary/current stack is safe enough to remain in the
finalist path.
