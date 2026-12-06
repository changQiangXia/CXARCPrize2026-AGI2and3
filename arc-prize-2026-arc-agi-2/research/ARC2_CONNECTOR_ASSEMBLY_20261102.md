# ARC2 connector-assembly expert

Recorded:

- UTC: `2026-11-02T05:07:54Z`
- UTC+8: `2026-11-02T13:07:54+08:00`

Status: `validated_public_family_local_finalist`

## Mechanism

The expert reconstructs rigid assemblies from disconnected multi-color pieces:

- pieces are 8-connected non-background components;
- every piece contains a shared connector color;
- each connector cell must overlap exactly one connector cell from another
  piece;
- non-connector cells may never overlap;
- the unique piece containing the largest solid non-connector rectangle is the
  fixed central anchor;
- a bounded, deterministic frontier search accepts only one presentation-exact
  assembly.

No task ID, stored answer, corpus lookup or evaluation label is used at
inference. Demonstration outputs are used only to reject any candidate rule
that is not exact and unique on every provided demonstration.

## Public-family evidence

The only public-evaluation task admitted by the rule is `cbebaa4b`:

| Evidence | Result |
|---|---:|
| Training demonstrations reproduced exactly and uniquely | 2 / 2 |
| Held-out public test outputs | 2 / 2 exact |
| Wrong public outputs | 0 |
| Search states per train example | 39, 51 |
| Search states per test output | 874, 569 |

All searches exhausted normally with exactly one solution; no timeout or node
cap was reached.

A corpus audit over all 1,000 ARC-AGI-2 training tasks produced:

- triggered tasks: `0`;
- wrong predictions: `0`;
- wall time: `24.49s`.

This demonstrates a sparse rule family rather than a broad heuristic.

The connector expert also passed `128/128` held-out outputs across 64
independent D4 + random color-permutation stress variants.

## Full replay

Applied to the frozen 120-task public replay submission with attempt-1
preservation:

| Arm | Score |
|---|---:|
| before | 28.1944 |
| after | 29.0278 |
| paired delta | **+0.8333** |

Exactly two `attempt_2` grids changed:

- `cbebaa4b:0`: wrong -> exact;
- `cbebaa4b:1`: wrong -> exact.

No output was lost and no `attempt_1` value changed.

The independent 2x2 code-panel expert adds one further held-out exact output,
`f560132c:1`. Combined full replay:

| Arm | Score |
|---|---:|
| before sparse experts | 28.1944 |
| connector only | 29.0278 |
| connector + code-pack | 29.4444 |

Combined delta is `+1.2500` percentage points with three gained outputs and
zero known losses.

## Candidate

- path:
  `kaggle_kernels/candidate_arc2_koushik_object_union_connector/`;
- kernel:
  `intoxicatinglips/arc2-koushik-object-union-connector`;
- notebook: `957,622` bytes;
- notebook SHA-256:
  `1476caae236b15814c694180e8af9be8c008240983995c6dde0bd4090e86d977`;
- metadata SHA-256:
  `554c5e4d34c32f15f676c6f3164ed4efbf6b48b9efeb535fa9f1dab11dc1f98`;
- manifest SHA-256:
  `f4e34814e6d48618191164f6546508e6bd74e0c532f4f6383de26df84d4afc51`.

The notebook preserves the full Koushik/Astra/V23/exact-rule/object-union
stable-seed path. The connector and code-pack experts run fail-open and change
only `attempt_2`.

## Evidence boundary

The rule is exact and unique on every available demonstration and both
held-out public outputs, but it triggers on only one public evaluation task.
Hidden-family transfer is therefore plausible but not measured.

No scoring was performed; the two later remote dev checks are recorded below.

## Remote dev confirmation

The two user-authorized remote dev runs completed on `2026-11-02T06:20:26Z`.

- production and diagnostic status: `COMPLETE`;
- output pull return code: `0` for both;
- schema: `120` tasks / `172` outputs;
- `attempt_1` changes: `0`;
- connector promotions: `cbebaa4b:0`, `cbebaa4b:1`;
- exact-rule replacements: `0`;
- all five changed outputs were exact on the public-evaluation labels;
- local dev task units: production `3.0 -> 7.0`, diagnostic `0.0 -> 4.0`;
- no known losses.

The remote snapshot was connector-only; it did not include the later
global-D4 code-pack guard. The remote success therefore validates the
connector integration and diagnostic path, not the final code-pack composite.
