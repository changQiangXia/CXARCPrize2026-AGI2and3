# ARC3 Reset-Retry Similarity Audit

Recorded: `2026-10-31T05:44:45.942580+00:00`

## Scope

- Event files: `231`
- Attempts: `1243`
- Same-level reset-separated pairs: `126`

## Overall

| Metric | Value |
|---|---:|
| Following-attempt success | 0.6349 |
| Same first action | 0.6905 |
| Common prefix >= 3 | 0.2857 |
| Sequence similarity >= 0.7 | 0.1429 |
| Mean common prefix | 2.310 |

## Cohorts

| Cohort | Pairs | Following success |
|---|---:|---:|
| `first_action_same` | 87 | 0.6437 |
| `first_action_changed` | 39 | 0.6154 |
| `high_similarity` | 45 | 0.6444 |
| `low_similarity` | 81 | 0.6296 |

## Decision

Reject a global “change the plan after RESET” rule.

Same-first-action retries succeed at `64.37%` versus `61.54%` for changed first
actions. High-similarity retries succeed at `64.44%` versus `62.96%` for
low-similarity retries. The data therefore does not support forcing a new plan
after reset; such a rule would suppress many successful retries.

The only apparent concentration is `wa30` (`6` pairs, `16.7%` next-attempt
success with long common prefixes), which is too small and game-specific to
justify a hidden-game policy.

No candidate was created.

## Interpretation boundary

Archive-level observational audit across heterogeneous public runs. Attempts are not independent and similarity does not establish causality or authorize a reset policy.
