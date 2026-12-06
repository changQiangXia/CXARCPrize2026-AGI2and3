# ARC3 expanded summary prompt audit

Model: `/root/autodl-tmp/arc-prize-2026-arc-agi-3/external/models/qwen3_1_7b`; generation cap `1024` tokens.

## tune

- games: `2`
- cases: `2`

| Prompt | Fact recall | Field coverage | Mean chars | Tokens | Cap hits |
|---|---:|---:|---:|---:|---:|
| compact | 0.5500 | 0.2857 | 1546.0 | 596.0 | 1 |
| handoff | 0.7750 | 0.7857 | 950.0 | 309.0 | 0 |

| Handoff - compact | Delta | Bootstrap 95% | W/T/L |
|---|---:|---:|---:|
| fact_recall | 0.2250 | [0.2000, 0.2500] | 2/0/0 |
| field_coverage_rate | 0.5000 | [0.4286, 0.5714] | 2/0/0 |
| summary_chars | -596.0000 | [-1899.0000, 707.0000] | 1/0/1 |
| completion_tokens | -287.0000 | [-796.0000, 222.0000] | 1/0/1 |

## holdout

- games: `2`
- cases: `2`

| Prompt | Fact recall | Field coverage | Mean chars | Tokens | Cap hits |
|---|---:|---:|---:|---:|---:|
| compact | 0.3750 | 0.2857 | 1538.0 | 604.5 | 1 |
| handoff | 0.2500 | 0.7857 | 1099.5 | 344.0 | 0 |

| Handoff - compact | Delta | Bootstrap 95% | W/T/L |
|---|---:|---:|---:|
| fact_recall | -0.1250 | [-0.2500, 0.0000] | 0/1/1 |
| field_coverage_rate | 0.5000 | [0.2857, 0.7143] | 2/0/0 |
| summary_chars | -438.5000 | [-1607.0000, 730.0000] | 1/0/1 |
| completion_tokens | -260.5000 | [-743.0000, 222.0000] | 1/0/1 |

## Decision

- all pre-registered support checks pass: `False`
- fact_recall_positive_in_tune_and_holdout: `False`
- field_coverage_positive_in_tune_and_holdout: `True`
- holdout_fact_lower_bound_positive: `False`
- holdout_field_lower_bound_positive: `True`
- no_generation_cap_hits: `False`

Qwen3-1.7B surrogate on public Tufa transcripts. The 17/8 split is game-disjoint for this run, but all games were previously visible elsewhere. Results test prompt-transfer robustness, not production score.
