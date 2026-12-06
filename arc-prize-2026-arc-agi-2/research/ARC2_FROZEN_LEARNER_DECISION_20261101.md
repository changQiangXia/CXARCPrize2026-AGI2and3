# ARC2 K2 frozen learner decision

Recorded:

- UTC: `2026-10-31T23:31:00Z`
- UTC+8: `2026-11-01T07:31:00+08:00`

Status: `reject_exact_and_soft_ranker`

## Exact-candidate result

The unchanged public K2 learner was evaluated on all public-evaluation outputs
with 32 views:

- 8 dihedral transforms;
- 4 colour permutations;
- two-attempt vote;
- frozen weights, no TTT.

Results:

| Arm | Exact outputs | Score |
| --- | ---: | ---: |
| Incumbent Koushik v1 + Astra | 45 / 172 | `27.778` |
| K2 alone | 0 / 172 | `0.000` |
| Safe duplicate/placeholder fill | 10 activations, 0 gained | `27.778` |

No K2 exact answer lies outside the Qwen candidate pool.

## Soft-ranker result

The 16 known outputs where Qwen's full pool contains the truth but its selected
top-two miss it were then used as a diagnostic panel.

K2's top-two grids match the truth shape for 11/16 outputs, so this is not an
immediate shape-mismatch rejection. Candidates were ranked by normalized pixel
distance to the closer K2 prediction:

| Metric | Result |
| --- | ---: |
| Truth rank one | `0/16` |
| Truth in top three | `3/16` |
| Median truth rank | `12.5` |
| K2-distance top-one exact | `0/16` |

The truth is frequently farther from K2 than a wrong candidate. K2 therefore
does not provide a useful independent verifier on the relevant near-miss
distribution.

## Decision

Reject this checkpoint for both exact candidate generation and soft candidate
ranking.

Do not attach it to the Qwen candidate and do not spend a fine-tuning run on it
without new evidence. The public author's own metadata already reports
`0/81` exact on new generated families, consistent with this local result.

## Evidence

- full model: `research/public_refresh_20261101/frozen_learner_data/`
- runner: `src/audit_arc2_frozen_learner.py`
- exact report: `research/ARC2_FROZEN_LEARNER_AUDIT_20261101.json`
- selection-panel report:
  `research/ARC2_FROZEN_LEARNER_SELECTION_PANEL_20261101.json`
- K2 selection predictions:
  `research/ARC2_FROZEN_LEARNER_SELECTION_SUBMISSION_20261101.json`
- rank audit: `src/audit_arc2_frozen_ranker.py`
- rank-report: `research/ARC2_FROZEN_RANKER_AUDIT_20261101.json`

Public answers were used only for post-prediction scoring and rank diagnosis.
