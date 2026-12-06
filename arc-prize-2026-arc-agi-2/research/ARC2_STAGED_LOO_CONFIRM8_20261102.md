# ARC2 staged-LOO eight-task preservation confirmation

Recorded:

- UTC: `2026-11-01T22:07:00Z`
- UTC+8: `2026-11-02T06:07:00+08:00`

Status: `passed_preservation_only`

## Panel

Eight public-evaluation tasks / fourteen outputs:

```text
1818057f  3a25b0d8  4c416de3  7b80bb43
b0039139  b6f77b65  bf45cf4b  d35bdbdc
```

This panel was selected before opening the treatment output. It mixes the
known control-exact outputs, unresolved outputs, and multi-output tasks.

## Result

| Arm | Score / 100 | Solved outputs |
| --- | ---: | ---: |
| frozen control | `62.5` | `8/14` |
| staged LOO A-pass | `62.5` | `8/14` |

- selected gains: none;
- selected losses: none;
- oracle-only new candidate: `d35bdbdc_1`, not selected into top two;
- all eight tasks terminal;
- no timeout;
- zero selected losses.

The staged continuation therefore preserved every solved control output on
this panel. It did not add selected coverage here, so this is not evidence of
a new score gain.

## Artifact

`research/ARC2_STAGED_LOO_CONFIRM8_A_ONLY_20261102.json`

SHA-256:
`980ccdf31163e564bc5df05360177cbe60ff5594b531e77733fa00895dfbb376`

The run was stopped after the A-pass audit because the scheduler had begun an
optional B-tail rerun. The B-tail is not needed for this preservation
conclusion and would have delayed the next serial scope-guard experiment.

## Decision

Staged `1e-5` remains the strongest local finalist:

- fixed gain/preserve screen: `+50` points over control;
- eight-task confirmation: zero selected losses;
- its existing three-task remote dev is still the relevant end-to-end check.

The next local experiment is `H_STAGED_LOO_SCOPE_GUARD`, testing whether
freezing `embed_tokens` / `lm_head` or restricting LOO updates to attention
retains the gains while reducing output drift.

No Kaggle push, dev, scoring or upload was performed for this confirmation.
