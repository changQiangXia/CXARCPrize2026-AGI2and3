# ARC3 Safe Rule-Only vs V3 Matched Dev Request

Recorded:

- UTC: `2026-10-25T17:43:35Z`
- UTC+8: `2026-10-26T01:43:35+08:00`

## Status

User approval was received. The two kernels were pushed on
`2026-10-25T17:46:58Z` and the matched dev completed. Stage-0 still failed
`no_game_lost_two_levels`, on `ft09`. No competition submission has started.

## Failure being addressed

Safe version 1 failed Stage-0 on `sb26` and `r11l`. The `sb26` diagnostic
showed:

- first trajectory divergence at action 10;
- inefficient repeated placement/SPACE cycles from level 3 onward;
- first context drain at action 83 injected solved-level action histories
  and reasoning that encouraged the existing pattern;
- level 5 used 35 actions without completion versus 17 in V3;
- action 114 spent 12,288 reasoning tokens, hit `finish_reason=length`, and
  consumed about 216 seconds.

The new candidate removes those general amplifiers without special-casing
`sb26`.

## Treatment changes

Safe now:

- injects solved-level rules only;
- disables solved-level action transcripts;
- disables solved-level reasoning transcripts;
- disables episodic prompt injection;
- disables context-drain forced-one-action checkpoints.

It retains:

- success-UCB top3 action prior;
- staged level-1 retry at 170 with 120/20 stagnation check;
- runtime/phase guards;
- optional-tool risk control.

Early fork, prediction gate, epistemic tools, and the goal verifier remain
disabled.

## Matched arms

| Arm | Kernel | Expected version | Profile |
|---|---|---:|---|
| control | `intoxicatinglips/arc3-nonregressive-v3-control` | 3 | `v3` |
| treatment | `intoxicatinglips/arc3-nonregressive-memory-composite` | 2 | `safe` |

Current local hashes:

- V3:
  `5850e33e6bb04091c6ded2f9b35c0dcc1d034157fa29dd240296cbac7b911bb3`
- safe:
  `ddef1a234a6fd024d028a6815d2f21eb2652878ab7a5e997888b08b76784b828`

The notebooks differ only in title/identity and the profile cell.

## Validation

- base Python: `455/455`
- isolated Kaggle Python: `455/455`
- safe static validation: pass
- V3 static validation: pass
- V3 and safe circuits install and remain untriggered in fixtures
- Stage-0 tests enforce rule-only safe memory, disabled episodic injection,
  and disabled context-drain checkpoints
- per-game telemetry tests pass

## Scope

If approved:

1. Push the two private kernels.
2. Run one `dev_default_10` pass per arm.
3. Retrieve benchmark, profile, circuit, and hypothesis telemetry.
4. Run:

```bash
python -m src.arc3_nonregressive_stage0_gate \
  --control-run remote_outputs/v3_control_ruleonly_match_v3 \
  --treatment-run remote_outputs/safe_ruleonly_stage0_v2 \
  --panel dev_default_10 \
  --treatment-profile safe
```

No competition submission is part of this request.

## Approval boundary

Required approval:

`批准 ARC3 safe rule-only vs v3 matched dev，不提交`

## Result

- V3 mean RHAE: `35.256`
- safe-rule-only mean RHAE: `41.495`
- delta: `+6.239`
- completed levels: `41 -> 43`
- `sb26`: fixed, `8/8`, `93.92`
- remaining failure: `ft09 4/6 -> 2/6`
- report: `research/ARC3_SAFE_RULEONLY_VS_V3_STAGE0_REPORT_20261026.json`
- analysis: `research/ARC3_SAFE_RULEONLY_VS_V3_STAGE0_ANALYSIS_20261026.md`
