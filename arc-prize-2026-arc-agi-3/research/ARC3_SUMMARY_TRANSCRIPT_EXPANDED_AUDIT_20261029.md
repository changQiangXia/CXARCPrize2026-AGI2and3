# ARC3 expanded summary prompt audit

Model: `/root/autodl-tmp/arc-prize-2026-arc-agi-3/external/models/qwen3_1_7b`; generation cap `384` tokens.

## tune

- games: `17`
- cases: `68`

| Prompt | Fact recall | Field coverage | Mean chars | Tokens | Cap hits |
|---|---:|---:|---:|---:|---:|
| compact | 0.4354 | 0.4475 | 644.9 | 187.7 | 1 |
| handoff | 0.6106 | 0.8697 | 664.6 | 200.2 | 1 |

| Handoff - compact | Delta | Bootstrap 95% | W/T/L |
|---|---:|---:|---:|
| fact_recall | 0.1753 | [0.1206, 0.2303] | 16/0/1 |
| field_coverage_rate | 0.4223 | [0.3613, 0.4853] | 17/0/0 |
| summary_chars | 19.7647 | [-31.8382, 68.6176] | 10/0/7 |
| completion_tokens | 12.5147 | [-2.2059, 25.7353] | 12/0/5 |

## holdout

- games: `8`
- cases: `32`

| Prompt | Fact recall | Field coverage | Mean chars | Tokens | Cap hits |
|---|---:|---:|---:|---:|---:|
| compact | 0.4273 | 0.4821 | 636.9 | 180.2 | 1 |
| handoff | 0.6151 | 0.8839 | 703.8 | 211.0 | 1 |

| Handoff - compact | Delta | Bootstrap 95% | W/T/L |
|---|---:|---:|---:|
| fact_recall | 0.1878 | [0.1318, 0.2311] | 8/0/0 |
| field_coverage_rate | 0.4018 | [0.3259, 0.4866] | 8/0/0 |
| summary_chars | 66.8750 | [5.2500, 129.1875] | 6/0/2 |
| completion_tokens | 30.7500 | [9.8750, 56.3125] | 7/1/0 |

## Decision

- all pre-registered support checks pass: `False`
- fact_recall_positive_in_tune_and_holdout: `True`
- field_coverage_positive_in_tune_and_holdout: `True`
- holdout_fact_lower_bound_positive: `True`
- holdout_field_lower_bound_positive: `True`
- no_generation_cap_hits: `False`

Qwen3-1.7B surrogate on public Tufa transcripts. The 17/8 split is game-disjoint for this run, but all games were previously visible elsewhere. Results test prompt-transfer robustness, not production score.
