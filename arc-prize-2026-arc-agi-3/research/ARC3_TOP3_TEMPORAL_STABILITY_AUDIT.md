# ARC3 Top3 Temporal Stability Audit

Created: `2026-10-25T12:56:25.916038+00:00`

Observed level-start trajectory audit. Matching the next recorded action is not model adoption, causality, or hidden score.

## public_tufa

| Mode | Top3 hits | Delta | Effective | Delta |
|---|---:|---:|---:|---:|
| frequency | 5 | +0 | 4 | +0 |
| level_decay:0.85 | 5 | +0 | 4 | +0 |
| level_decay:0.7 | 5 | +0 | 4 | +0 |
| action_decay:30 | 5 | +0 | 4 | +0 |
| action_decay:100 | 5 | +0 | 4 | +0 |
| empirical_bayes:0.5 | 5 | +0 | 4 | +0 |
| empirical_bayes:1.0 | 5 | +0 | 4 | +0 |
| empirical_bayes_level_decay:0.5:0.85 | 5 | +0 | 4 | +0 |

## memory_off_v1

| Mode | Top3 hits | Delta | Effective | Delta |
|---|---:|---:|---:|---:|
| frequency | 12 | +0 | 12 | +0 |
| level_decay:0.85 | 12 | +0 | 12 | +0 |
| level_decay:0.7 | 12 | +0 | 12 | +0 |
| action_decay:30 | 11 | -1 | 11 | -1 |
| action_decay:100 | 12 | +0 | 12 | +0 |
| empirical_bayes:0.5 | 12 | +0 | 12 | +0 |
| empirical_bayes:1.0 | 12 | +0 | 12 | +0 |
| empirical_bayes_level_decay:0.5:0.85 | 12 | +0 | 12 | +0 |

## memory_on_v6

| Mode | Top3 hits | Delta | Effective | Delta |
|---|---:|---:|---:|---:|
| frequency | 11 | +0 | 11 | +0 |
| level_decay:0.85 | 11 | +0 | 11 | +0 |
| level_decay:0.7 | 11 | +0 | 11 | +0 |
| action_decay:30 | 10 | -1 | 10 | -1 |
| action_decay:100 | 11 | +0 | 11 | +0 |
| empirical_bayes:0.5 | 11 | +0 | 11 | +0 |
| empirical_bayes:1.0 | 11 | +0 | 11 | +0 |
| empirical_bayes_level_decay:0.5:0.85 | 11 | +0 | 11 | +0 |

## Decision

No alternative improves top3 hits. Action-decay 30 loses one hit in both memory arms. Empirical-Bayes and level decay are neutral, so the simpler unweighted prior remains the non-inferior default.
