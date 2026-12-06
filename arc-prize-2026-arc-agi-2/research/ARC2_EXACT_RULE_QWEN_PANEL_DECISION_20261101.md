# ARC2 exact-rule / Qwen matched panel decision

Recorded:

- UTC: `2026-11-01T00:00:52Z`
- UTC+8: `2026-11-01T08:00:52+08:00`

Status: `reject_safe_exact_rule_overlay_for_current_cycle`

## Question

The demonstration-exact rule portfolio fires on many small training-style
tasks and has precision `1.0` on public labels. Is it redundant with Qwen on
the tasks where it fires, or can it add an exact output that Qwen misses?

## Preregistered panel

Eight single-output public-training tasks were selected by size strata and
rule-family diversity before Qwen inference:

```text
3c9b0459  3aa6fb7a  0ca9ddb6  11852cab
05f2a901  1cf80156  41e4d17e  0b148d64
```

Control:

- same Koushik v1 checkpoint;
- one 128-step task LoRA;
- 16 DFS views;
- same KGMon/augmentation-NLL selection;
- Astra enabled.

Treatment:

- keep all Qwen behaviour;
- after Astra, fill only duplicate or `[[0]]` attempt-2 slots;
- rule output must be the unique all-demonstrations-exact prediction.

An aggressive arm, used only for loss-risk diagnosis, always put the rule
prediction into attempt 2 when it was absent.

## Result

| Arm | Exact tasks | Score | Changed | Gained | Lost |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen + Astra | `8/8` | `100.0` | 0 | 0 | 0 |
| Safe exact-rule overlay | `8/8` | `100.0` | 0 | 0 | 0 |
| Aggressive diagnostic | `8/8` | `100.0` | 0 | 0 | 0 |

All eight rule predictions were already present among Qwen's two attempts.
Seven of eight Qwen submissions contained a literal `[[0]]` second attempt,
but the other attempt was already exact, so the safe filler correctly
abstained.

Full raw Qwen candidate oracle was also `8/8`.

## Interpretation

The exact-rule portfolio is precise, but on its activation domain it is
redundant with Qwen. It did not generate coverage or provide useful selection
signal in this matched panel.

The safe overlay remains logically nonregressive, but project policy does not
justify spending a dev slot on a mechanism whose measured gain is zero. The
prior dev request is withdrawn.

This does not prove that hidden-test rules can never fill an otherwise wrong
duplicate slot. It does show that the available public evidence is insufficient
for promotion.

## Evidence

- preregistration:
  `research/experiments/plans/arc2_exact_rule_qwen_panel.json`
- audit:
  `research/ARC2_EXACT_RULE_QWEN_PANEL_AUDIT_20261101.json`
- audit SHA-256:
  `72854589a37c0237eb6d935d84416443371eae60c6746aeb02e2c89be8ae9677`
- run artifacts:
  `research/arc2_exact_rule_qwen_panel_20261101/`
- no remote dev, kernel push or scoring submission was performed.
