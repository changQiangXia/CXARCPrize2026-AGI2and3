# ARC2 staged-LOO scope guard

Recorded:

- UTC: `2026-11-01T21:58:38Z`
- UTC+8: `2026-11-02T05:58:38+08:00`

Status: `completed_no_single_pass_scope_winner`

## Motivation

The selected staged-LOO finalist continues the ordinary per-task TTT adapter
on leave-one-demonstration-out rows. Its four-task screen preserved the
control and gained `31f7f899_0` and `800d221b_0`, but the continuation can
still move the output distribution through the trainable `embed_tokens` and
`lm_head` LoRA factors.

This arm tests whether restricting the LOO continuation reduces candidate
churn without sacrificing either gain.

## Frozen arms

1. `no_embed_head`: train all existing LoRA tensors except `embed_tokens` and
   `lm_head`;
2. `attention`: train only `q_proj`, `k_proj`, `v_proj`, and `o_proj`;
3. `all`: existing staged-LOO behavior, retained as the matched reference.

All arms keep:

- 128 ordinary TTT steps;
- 24-32 LOO steps determined by the visible demonstration count;
- LOO learning rate `1e-5`;
- one decode;
- the existing KGMon selection, expert, exact-rule and rule-skip paths.

## Preregistered decision

Hypothesis ID: `H_STAGED_LOO_SCOPE_GUARD`

- MDE: one exact output on the matched panel;
- minimum fold wins: one;
- budget: one wall-clock GPU hour for the two scope screens.

The guard is retained only if it preserves every previously solved control
output in the matched panel and retains at least one of the two staged-LOO
gains with no timeout. If both gains disappear, reject the scope guard. If
the `all` arm changes any control result, re-run the identical panel before
attributing the difference to scope.

## Implementation

Serial runner support was added in:

`src/run_arc2_cached_control_adapter_panel.py`

CLI:

```text
--task-loo-scope all
--task-loo-scope no_embed_head
--task-loo-scope attention
```

Targeted tests: `6 passed`.

No Kaggle action is authorized or required for this local screen.

## Result: no_embed_head

The four-task gain/preserve panel scored:

| Arm | Score / 100 | Gained | Lost |
| --- | ---: | --- | --- |
| frozen control | `25` | - | - |
| `no_embed_head` | `75` | `31f7f899_0`, `8f3a5a89_0` | none |

The arm is valid and nonregressive on the frozen control, but it is not a
strict replacement for the existing `all` scope:

- `all`: gains `31f7f899_0`, `800d221b_0`; misses `8f3a5a89_0`;
- `no_embed_head`: gains `31f7f899_0`, `8f3a5a89_0`; misses
  `800d221b_0`.

Thus the two scopes expose complementary candidates. The union is worth
investigating only through a deployable single-pass mechanism or a
cost-checked two-adapter path; a two-pass union is not yet promoted.

Artifact:

`research/ARC2_STAGED_LOO_SCOPE_NOHEAD4_A_ONLY_20261102.json`

SHA-256:
`324363526bbd6f6e5b2d32e518fe68abdf4da7b1ea708a3366f593e0c087dc41`

The `attention` scope is the next serial arm.

## Result: attention

The attention-only arm scored:

| Arm | Raw score / 100 | Gained | Lost |
| --- | ---: | --- | --- |
| frozen control | `25` | - | - |
| `attention` raw | `50` | `8f3a5a89_0`, `800d221b_0` | `eee78d87_0` |

The audit's diversity merge also scored `50`; it is not a deployable
single-pass candidate because it requires the separate control pool.

Decision: kill attention-only as a standalone scope.

Artifact:

`research/ARC2_STAGED_LOO_SCOPE_ATTENTION4_A_ONLY_20261102.json`

SHA-256:
`3191d0351e6412c583586f084845f6e378528c02f32b286d1d96c1f4a14b8298`

## Result: head-delta scale 0.5

A single-pass interpolation between the pre-LOO and post-LOO
`embed_tokens` / `lm_head` factors was run at scale `0.5`:

- control: `25`;
- interpolation: `25`;
- selected gains: none;
- selected losses: none;
- no timeout.

The midpoint lost both endpoint gains. This point is rejected; no further
scalar sweep is justified from four tasks.

Artifact:

`research/ARC2_STAGED_LOO_SCOPE_HEAD505_A_ONLY_20261102.json`

SHA-256:
`7c5e69c68462b86c27bda8c6259dda4ddf8d75c229ff86ede2de9e2e27d38b76`
