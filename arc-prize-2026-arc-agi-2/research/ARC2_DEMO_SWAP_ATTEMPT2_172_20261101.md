# ARC2 demonstration-consistency attempt-2 audit

Recorded:

- UTC: `2026-11-01T04:58:00Z`
- UTC+8: `2026-11-01T12:58:00+08:00`

Status: `rejected_full_public_panel`

## Question

The recent `arc-agi-2-candidate-dump` notebook computes an identity/transpose
demo-swap verifier. On its fixed 20-task / 29-output sample,
`attempt_1 = KGMon top-1` plus a TTT-DC challenger for `attempt_2` recovered
the only additional oracle output. That arm was indistinguishable from the
top-2 oracle on the sample:

- control: `5.6667/20` (`8/29` outputs);
- verifier challenger: `6.1667/20` (`9/29`);
- oracle: `6.1667/20`.

This was only one gain on a 20-task sample. A public reproducibility study had
already run a related demonstration-consistency selector over all 172 public
test outputs and found more losses than wins. We therefore replayed the
attempt-2-only policy on that complete public instrumentation before spending
any local GPU time.

## Data

Public instrumentation:

- kernel: `candiceevawilliams/arc2-dc-instrumented-eval`;
- 120 public-evaluation tasks;
- 172 test outputs;
- S0 candidates already ranked by `score_kgmon`;
- top six candidates scored under demonstration consistency with the
  task-adapted model (`dc_ttt`) and base model (`dc_base`);
- four fixed geometric/colour views.

The raw archive is cached outside the nearly full data disk at:

`/root/arc2_artifacts/public_candice_instrumented/instr.tgz`.

## Frozen policies

The primary policy was pre-registered before full-panel labels were read:

1. keep S0 attempt 1 exactly;
2. take the lowest mean `dc_ttt` candidate from the scored S0 top six;
3. exclude a grid identical to attempt 1;
4. fall back to S0 attempt 2 when no challenger exists.

Companion arms used `dc_base`, a TTT/base rank fusion, and Borda between S0 and
DC. The public S0/Borda comparators reproduce the already published result.

## Results

Task-weighted public-evaluation score:

| Policy | Score / 120 | Delta | Wins | Losses | Attempt-2 changes | Precision |
|---|---:|---:|---:|---:|---:|---:|
| S0 top two | 37.667 | 0.000 | - | - | 0 | 0.0% |
| S1 TTT Borda | 35.167 | -2.500 | 2 | 5 | 78 | 2.56% |
| S1 base Borda | 30.667 | -7.000 | 3 | 12 | 86 | 3.49% |
| fixed attempt 1 + DC-TTT | 34.333 | **-3.333** | 2 | 7 | 85 | 2.35% |
| fixed attempt 1 + DC-base | 34.333 | -3.333 | 3 | 8 | 108 | 2.78% |
| fixed attempt 1 + DC fusion | 34.667 | -3.000 | 4 | 8 | 87 | 4.60% |
| fixed attempt 1 + Borda-TTT | 37.667 | **0.000** | 2 | 2 | 44 | 4.55% |

The task bootstrap interval for the primary arm is `[-7.83, +1.00]` points on
the same 120-task score scale. The one-sided exact sign-test probability for
any improvement is `0.9805`.

The candidate-dump verifier ranks each candidate by its difference from the
same leave-one-demonstration reference NLL. To verify that reference centering
was not omitted here, we recomputed this paired-difference ranking from
`dc_ttt - ref_ttt` and `dc_base - ref_base`. For every one of the 139 outputs
with a scored candidate set, the centered and absolute DC orders are identical
under both arms. With the reference term held fixed within an output, the
paired-difference transform changes score scale but not candidate rank.

Excluding the seven public tasks known to overlap ARC-AGI-1 does not change
any delta: the primary remains `-3.333`, and fixed Borda remains exactly
neutral.

## Decision

Kill demonstration consistency as a general candidate selector.

- The 29-output candidate-dump gain did not replicate.
- The primary policy loses seven previously solved outputs.
- No DC variant recovers net-new coverage.
- The least destructive variant merely reshuffles two wins against two losses.
- Publicly reported near-miss controls explain the failure: the generator's
  own wrong grids are close enough that held-out demonstration likelihood
  cannot reliably separate them from the truth.

Do not add another DC threshold, view count, K, or Borda weight on the same
public panel. A future verifier needs a materially independent signal, not
another transformation of the same Qwen likelihood.

## Reproduce

Implementation:

`src/audit_arc2_demo_swap_full_panel.py`

Machine report:

`research/ARC2_DEMO_SWAP_ATTEMPT2_172_20261101.json`

Pre-registration and outcome:

`research/experiments/plans/arc2_demo_swap_attempt2_172.json`

No Kaggle write action, kernel push, dataset upload, dev run, or scoring
submission was performed.
