# ARC2 half-cost A/B seed-ensemble pilot

Recorded:

- UTC: `2026-11-01T14:59:30Z`
- UTC+8: `2026-11-01T22:59:30+08:00`

Status: `pilot_passed_independent_panel_no_added_gain`

## Run integrity

- A pass: `8/8` tasks, no timeout, `2,212.8s`.
- B pass: `8/8` tasks, no timeout, `2,091.6s`.
- B candidate files: `70`.
- GPU work was strictly serial.

Report:

`/root/arc2_artifacts/reports/ARC2_HALFCOST_PILOT8_FINAL.json`

## Results

| Arm | Score / 8 | Gain | Loss |
| --- | ---: | --- | --- |
| Frozen full-cost control | `1.8333` | - | - |
| Half-cost A | `2.8333` | `31f7f899_0`, `8e5c0c38_0` | `8e5c0c38_1` |
| Half-cost B | `2.8333` | `31f7f899_0` | none |
| Pooled A+B | `3.3333` | `31f7f899_0`, `8e5c0c38_0` | none |
| Frozen control A top-1 + pooled second | `3.3333` | same | none |
| Frozen half-cost A top-1 + pooled second | `3.3333` | same | none |

The pooled/frozen delta is `+1.5` points with zero known loss.

The useful interaction is complementary:

- A creates and selects `8e5c0c38_0`, but alone loses `8e5c0c38_1`;
- B does not create that gain but preserves `8e5c0c38_1`;
- pooling recovers both while also keeping `31f7f899_0`;
- restoring the primary top 1 prevents the pooled reranker from replacing a
  correct primary first attempt.

`control_fullA` freezing changes zero `attempt_1` values.  Using half-cost A
as the primary changes seven first attempts relative to the old full-cost
control, so internal primary freezing still needs the independent test-shaped
panel before promotion.

## Next gate

`research/arc2_exact_rule_test_panel16/`

- 16 test-shaped tasks / 21 outputs;
- all outputs are active for the MIT-0 exact-rule library;
- public training solutions provide post-generation labels;
- half-cost A is running serially;
- B starts only after A exits naturally.

Promotion requires:

- no primary-pass timeout;
- no regressions after internal primary `attempt_1` freeze;
- at least one net-new exact output from the A+B pool;
- exact-rule aggressive overlay remains exact on all rule-active outputs.

No Kaggle action is authorized by this experiment.

## Independent test-shaped panel result

The 16-task / 21-output follow-up completed A and B with no timeouts.

| Arm | Score | Delta |
| --- | ---: | ---: |
| Half-cost A | `93.75` | - |
| Pooled A+B | `93.75` | `0.0` |
| Frozen A top-1 + pooled second | `93.75` | `0.0` |
| Frozen/final + exact-rule-plus | `100.0` | `+6.25` |

No losses occurred, but the `+1.5` pilot gain from seed pooling did not
replicate.  The only new exact output on the follow-up panel was recovered by
the MIT-0 exact rule, not by the B seed.

Decision: keep A/B/C pooling as a neutral diversity source, but do not claim
it as a demonstrated score improvement.  The rule-skip/exact-plus path is the
measured improvement on this independent panel.
