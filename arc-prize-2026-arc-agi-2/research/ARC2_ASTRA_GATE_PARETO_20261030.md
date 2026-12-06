# ARC2 Astra gate Pareto audit

Recorded:

- UTC: `2026-10-30T14:05:00Z`
- UTC+8: `2026-10-30T22:05:00+08:00`

## Scope

The existing Astra expert applies a conservative confidence gate after the
structural prefilter, leave-one-out demonstration checks, and unique
reconstruction. This audit enumerates candidates before that confidence gate
over all 120 public evaluation tasks and 172 outputs.

Truth labels were used only after candidate generation to score the fixed
baseline/promotion pairs. The audit does not change the candidate.

## Result

- structural prefilter / LOO / unique reconstruction abstains: `171` outputs;
- surviving candidates before confidence gate: `1`;
- that candidate is `0934a4d8:0`;
- both public seed archives gain exactly `1.0` task unit with it;
- no output losses;
- varying fixed confidence thresholds from `(best=0, mask=0, runner=0)` to
  the current `(best=50, mask=3, runner=4)` produces the same single
  promotion and the same two-seed delta.

Thus the strict confidence gate is not hiding additional candidates on the
public evaluation set. The one promotion comes from the structural/uniqueness
pipeline itself.

## Decision

- retain Astra and its current confidence gate;
- do not relax the gate;
- do not add a broader candidate set;
- treat the one output as a validated mechanism check, not hidden-score
  evidence.

Artifact:
`research/ARC2_ASTRA_GATE_PARETO_20261030.json`.

No Kaggle push, dev run, or scoring submission was performed.
