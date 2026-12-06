# ARC2 attempt-1-wrong oracle audit

Recorded:

- UTC: `2026-10-31T09:50:01Z`
- UTC+8: `2026-10-31T17:50:01+08:00`
- Status: `diagnostic_only`

## Question

When the incumbent `attempt_1` is wrong, how much exact-answer headroom exists
inside the deployable Pass A + Pass B top-four candidate pools?

This isolates the only outputs where changing `attempt_2` can improve score.

## Result

Across 171 non-protected public outputs:

| State | Outputs |
|---|---:|
| `attempt_1` exact | 37 |
| `attempt_2` exact | 12 |
| either incumbent attempt exact | 44 |
| neither incumbent attempt exact | 127 |
| `attempt_1` wrong | 134 |
| `attempt_1` wrong and A/B top-four oracle exists | **18** |
| `attempt_1` wrong, both attempts wrong, and A/B top-four oracle exists | **11** |

Seven of the 18 oracle-bearing outputs already have a correct `attempt_2`.
Eleven have neither incumbent attempt correct:

| Output | Exact truth rank A / B | Top-2 3/4 result |
|---|---|---|
| `7ed72f31_0` | absent / 1 | correct |
| `800d221b_0` | 3 / 2 | correct |
| `b5ca7ac4_0` | absent / 2 | correct |
| `20270e3b_0` | 4 / absent | miss |
| `4c7dc4dd_0` | 5 / 2 | miss |
| `78332cb0_0` | 5 / 3 | miss |
| `a395ee82_0` | absent / 3 | miss |
| `b6f77b65_0` | 4 / 3 | miss |
| `b9e38dc0_0` | absent / 4 | miss |
| `c7f57c3e_0` | absent / 3 | miss |
| `dfadab01_0` | 3 / absent | miss |

The frozen top-two three-of-four pixel supermajority recovers 3 of these 11
net-new outputs with zero public loss. The remaining 8 require selecting or
synthesizing from lower-ranked candidates rather than another top-two vote
threshold.

## Interpretation

The public headroom is input selection, not missing answer coverage:

- 127 outputs have neither incumbent attempt correct;
- 18 of those already contain an exact candidate in the deployable A/B
  top-four union;
- the current conservative rule captures 3;
- 8 additional net-new outputs require a different candidate-selection
  mechanism.

This does not justify another threshold sweep on the same 120-task panel.
Changing the vote threshold or top-k after seeing this table would add
selection optimism.

## Allowed next step

A future lower-rank selector must:

1. use answer-free features only;
2. raise candidate precision rather than merely increase churn;
3. pass repeated task-disjoint folds;
4. retain the 3 known net-new outputs and lose none of the 7 oracle-bearing
   outputs where `attempt_2` is already correct;
5. pass a separately prepared stress or held-out panel.

No dev request follows from this audit.

## Evidence

- `research/submission_local_astra.json`
- `kaggle_kernels/candidate_nvarc_adaptive/local_work/full_eval_passA/`
- `input/arc-agi_evaluation_solutions.json`
- `research/ARC2_ADAPTIVE_AB_PIXEL_CONSENSUS_20261031.json`
- `research/ARC2_PIXEL_SUPERMAJORITY_20261031.json`
- `src/audit_arc2_attempt1_oracle.py`
- `tests/test_audit_arc2_attempt1_oracle.py`
- `research/ARC2_ATTEMPT1_WRONG_ORACLE_AUDIT_20261031.json`
