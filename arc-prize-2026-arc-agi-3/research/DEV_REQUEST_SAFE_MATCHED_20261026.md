# ARC3 Safe vs V3 Matched Stage-0 Dev Request

Recorded:

- UTC: `2026-10-25T16:19:25Z`
- UTC+8: `2026-10-26T00:19:25+08:00`

## Status

Local evaluation and telemetry repairs were completed and the user approved
the matched dev. The two private kernels were pushed at
`2026-10-25T16:25:25Z`. Both runs completed. Stage-0 failed
`no_game_lost_two_levels`; safe is not promoted. No competition submission
has been created.

## Why this pair

The prior merged Stage-0 pair completed but regressed:

- all-10-game RHAE: `50.29 -> 41.44`, a delta of `-8.85`;
- completed levels: `48 -> 42`, a loss of six levels;
- completed-layer ceiling fell by `8.59`, while action-efficiency loss
  increased by only about `0.26`.

The merged result is rejected. This request tests the conservative `safe`
profile instead. It disables early fork, prediction gates, epistemic tools,
and the goal verifier while retaining:

- solved-level memory;
- success-UCB top3 action prior;
- staged level-1 retry;
- phase failure guard;
- episodic/runtime controls;
- optional-tool risk control.

## Matched arms

| Arm | Kernel | Profile |
|---|---|---|
| control | `intoxicatinglips/arc3-nonregressive-v3-control` | `v3` |
| treatment | `intoxicatinglips/arc3-nonregressive-memory-composite` | `safe` |

Current pushed versions:

- v3 control: version 2;
- safe: version 1.

Local artifact hashes:

- v3 notebook:
  `9b34ba73d3c9c7c18ef8c059a5cf7171b328ff189c8d92a37cbafedf1833a4e3`
- safe notebook:
  `f32a6c6d1e4f04b7f6b0912f9a1d32624388503545db9fc065886d305fcf9c2e`

The two notebooks differ in exactly two cells: title/identity and the default
profile.

## Evaluation panel

The one-pass Stage-0 panel is `dev_default_10`, matching the games actually
run by the offline dev branch:

`lp85`, `sb26`, `tr87`, `ft09`, `tu93`, `re86`, `ar25`, `r11l`, `sc25`,
`vc33`.

## Repairs included

- Stage-0 uses the exact runnable 10-game panel.
- Staged-retry eligibility uses level-1 actions, not whole-game actions.
- Hypothesis telemetry is separated by runtime state filename.
- Episodic telemetry is separated by runtime state filename.
- Prediction-gate telemetry is separated by runtime state filename when
  enabled.
- Stage-0 fails if any enabled control does not preserve all per-game files.

Validation:

- base Python suite: `454/454`;
- isolated Kaggle Python suite: `454/454`;
- safe static validation: pass;
- v3 static validation: pass;
- all per-game telemetry regression tests: pass.

## Execution scope if approved

1. Completed: pushed the two private kernels.
2. Run one pass per arm with the existing RTX PRO 6000 configuration.
3. Do not submit either kernel to the competition.
4. Retrieve only benchmark and telemetry artifacts.
5. Run:

```bash
python -m src.arc3_nonregressive_stage0_gate \
  --control-run remote_outputs/v3_control_safe_match_v2 \
  --treatment-run remote_outputs/safe_stage0_v2 \
  --panel dev_default_10 \
  --treatment-profile safe
```

Expected remote cost is two inference runs, approximately 25-35 minutes each.
No training or submission is involved.

## Hard gates

- all 10 panel games on both arms;
- no invalid or crashed game state;
- no game loses two levels;
- level-1 coverage does not regress;
- v3 and safe profiles match;
- both circuit breakers are installed and untriggered;
- every enabled control has one telemetry file per game;
- staged-retry execution is required only when a game reaches 120 actions on
  level 1.

## Approval boundary

Approval received:

`批准 ARC3 safe vs v3 matched dev，不提交`

The competition submission boundary remains closed.

Final result:

- V3 mean RHAE `46.594`;
- safe mean RHAE `43.521`;
- delta `-3.073`;
- completed levels `46 -> 44`;
- `sb26 8/8 -> 4/8`, `r11l 3/6 -> 1/6`;
- report `research/ARC3_SAFE_VS_V3_STAGE0_REPORT_20261026.json`;
- analysis `research/ARC3_SAFE_VS_V3_STAGE0_ANALYSIS_20261026.md`.
