# ARC3 Safe No-Progress Probe Removal

Recorded:

- UTC: `2026-10-25T18:54:10Z`
- UTC+8: `2026-10-26T02:54:10+08:00`

## Decision

Safe-rule-only v2 fixed the `sb26` regression and raised aggregate RHAE, but
still failed the pre-registered Stage-0 safety gate on `ft09`. The only
remaining hard failure was `ft09` falling from `4/6` to `2/6`.

The `ft09` telemetry showed one generic no-progress trigger at 50 actions on
level 3. It captured no checkpoint and blocked three over-sized batch calls
without restoring progress. This revision disables that generic probe while
retaining the staged level-1 retry.

## Treatment change

Safe now sets:

```text
ARC3_HP_NO_PROGRESS_ACTIONS=1000000000
ARC3_HP_REPEAT_ACTIONS=0
```

This is a single behavioral change from safe-rule-only v2. All other safe
controls remain unchanged:

- rule-only solved-level memory;
- posterior-gated success-UCB top-3 action prior;
- staged one-shot level-1 retry at 120 actions with a 170-action fallback;
- runtime postprocess and phase failure guard;
- optional-tool risk control.

Episodic injection, context-drain checkpoints, early fork, prediction gate,
epistemic tools, and the goal verifier remain disabled.

## Matched arms

| Arm | Kernel | Expected version | Profile |
|---|---|---:|---|
| control | `intoxicatinglips/arc3-nonregressive-v3-control` | 4 | `v3` |
| treatment | `intoxicatinglips/arc3-nonregressive-memory-composite` | 3 | `safe` |

Local hashes:

- V3 notebook:
  `911e857e2c854b082bb9096348aa58f646adf86c72922a215cc4fbff4334d3c2`
- safe notebook:
  `8ac2075ed5961e60e6c3cb000a8db8b7b91029efbcac4d633cb64cca4e14742e`

The notebooks differ only in title/identity and the profile cell.

## Local validation

- base Python suite: `455/455`;
- isolated Kaggle Python suite: `455/455`;
- safe static validation: pass;
- V3 static validation: pass;
- V3 and safe differ in exactly two cells: `[0, 29]`;
- Stage-0 tests cover the two disabled no-progress settings;
- profile, circuit-breaker, staged-retry, and per-game telemetry contracts
  pass.

## Remote plan

1. Push both private kernels once.
2. Run one offline `dev_default_10` pass per arm.
3. Retrieve benchmark, profile, circuit, and hypothesis telemetry.
4. Evaluate the matched pair:

```bash
python -m src.arc3_nonregressive_stage0_gate \
  --control-run remote_outputs/v3_control_noprog_match_v4 \
  --treatment-run remote_outputs/safe_noprog_stage0_v3 \
  --panel dev_default_10 \
  --treatment-profile safe
```

5. If and only if Stage-0 passes, mark the treatment kernel eligible for the
   one daily competition-scoring submission.

## Guardrails

- Do not submit when Stage-0 fails.
- Do not submit the V3 control.
- Do not auto-submit: competition scoring has only one slot per day and must
  be executed once, after a final eligibility check.
- Check remote status every 20 minutes, not continuously.
- No training and no additional remote kernels are part of this request.
