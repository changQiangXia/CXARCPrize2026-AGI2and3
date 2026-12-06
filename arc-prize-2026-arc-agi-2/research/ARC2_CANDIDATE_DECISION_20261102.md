# ARC2 candidate decision matrix

Recorded:

- UTC: `2026-11-02T12:16:00Z`
- UTC+8: `2026-11-02T20:16:00+08:00`

Status: `safe_structural_semantic_primary_aggressive_guard_demoted`

## Correction 2026-11-02 22:03 +08:00

The safe primary local candidate is now:

`kaggle_kernels/candidate_arc2_evgen_structural_semantic/`

The actual three-task Evgen A/B transfer run changed the decision:

- horizontal semantics restored `b5ca7ac4_0` after pooled structural
  selection lost it;
- high-quorum pixel synthesis did not reproduce `3dc255db_0`;
- the secondary pixel hedge did not trigger for `4c7dc4dd`;
- aggressive high-quorum guard changed one incorrect `4c` output into another
  incorrect grid and added no exact output.

The safe candidate uses structural/consensus, semantics, Astra, and sparse
experts with **no synthetic pixel guard**. Its frozen local reference is
`38.3333 / 120 = 31.9444%`, `+1.0` task unit above the prior
`37.3333` structural-sparse composite.

Dev v1 confirmed the safe package's existing Astra/sparse path (`3.0 -> 4.0`
on four real tasks, zero attempt-1 changes), but exposed a module-name mismatch
that made the new horizontal semantic stage fail open. The import was fixed and
v2 was pushed; scoring remains unauthorized.

`kaggle_kernels/candidate_arc2_evgen_structural_cross_experts/` is demoted to
an aggressive shadow arm. It retains a higher Woguoat-pool reference
(`39.8333`) but failed to transfer two of its three new outputs to the actual
Evgen schedule.

## Update 2026-11-02 21:27 +08:00

A new local candidate is now the highest-scoring verified package:

`kaggle_kernels/candidate_arc2_evgen_structural_cross_experts/`

It adds two orthogonal mechanisms to the structural sparse candidate:

- A/B pixel supermajority guard after structural attempt-2 selection;
- demonstration-complete horizontal framed-object semantics.

The same frozen 120-task pool moves from `34.8333` structural to `36.3333`
with the conservative guard, then to `37.3333` with semantics, and finally to
`39.8333` after Astra and sparse experts. The final local reference is
`33.1944%`, with seven gains relative to structural and zero known losses across
all eight replayed panels.

Relative to the earlier `37.3333` structural-sparse composite on the same
frozen surface, this is `+2.5` task units / `+2.0833` percentage points, from
`3dc255db_0`, `4c7dc4dd_0`, and `b5ca7ac4_0`.

This package is not remote-validated. The previous Evgen consensus/sparse
candidate remains the safest fallback because it completed remote dev. The new
candidate's distinct risks are 25 conservative guard attempt-2 changes
and a semantic expert with zero triggers on the provided test-shaped sample.

No dev or scoring authorization is created by this update.

## Selection principle

Do not rank candidates by a public source title or a single stochastic run.
Prefer, in order:

1. matched remote-dev integration with valid schema and zero attempt-1 changes;
2. exact scored base with repeated evidence;
3. fixed candidate-pool gains with zero known losses;
4. independent-panel nonregression;
5. lower runtime complexity and stronger timeout behavior.

A local selector gain only counts when the corresponding candidate pool contains
the selected truth. It is not added as if it were independent of candidate
generation.

## Current matrix

| Candidate | Base evidence | Local mechanism evidence | Current risk | Status |
| --- | --- | --- | --- | --- |
| Evgen structural semantic | Evgen V21 public `32.64`, remote dev base complete | selector + semantics + Astra/sparse reference `38.3333/120 = 31.9444%`; 8 panels zero-loss; actual A/B restores `b5ca` | full 120-task four-L4 parity unverified; semantic has sparse hidden coverage | **safe primary** |
| Evgen structural cross experts | same base | Woguoat pool `39.8333`; actual A/B retains only semantic gain; 3dc/4c fail to transfer | synthetic pixel churn without actual Evgen gain | **aggressive shadow** |
| Evgen structural sparse | Evgen V21 public `32.64`, remote dev base complete | selector pool `+3.0` units vs KGMon; Astra `+1.0`; sparse experts `+1.5`; local composite reference `37.3333/120 = 31.1111%`; 7 panels zero-loss; matched A/B smoke `2/2` and recovered `c7` in Pass B | no semantic b5ca restoration | **validated fallback** |
| Evgen consensus sparse v1 | Same scored base; remote dev `COMPLETE`, 120/172, 4 exact changes, zero loss | existing consensus `+1.0`; sparse experts `+1.5` | narrower selector; no structural/consensus3 gains | **validated fallback** |
| Adapter rule sparse anchored | Woguoat public `31.94` | public16 `9.0 -> 11.0`, zero loss; actual adapter recoveries on `8f`/`31f` | remote dev completed with `1/3` exact, no gains and no adapter-anchor branch on any task | **fallback only** |
| Lux expert composite | Lux half-cost A/B source reported `33.89-35.97` in long runs | A/B smoke `2/2`; Pass B produced `c7` truth after A missed it; Astra/rule/sparse integrated | public source highly stochastic; full 120-task parity and remote dev unverified | **high-upside challenger** |
| Koushik/Astra sparse | measured V4 `28.47`; public replay `33.33 -> 34.83` | three sparse exact gains | historical seed draw below public claim | **shadow only** |

## Notes

- The exact-rule union remains in the leading Evgen arm. It covers `82`
  test-shaped outputs with zero wrong unique predictions, while firing zero
  times on public evaluation.
- Connector/code-pack smoke is now real: `cbebaa4b_0`, `cbebaa4b_1`, and
  `f560132c_1` were exact with zero attempt-1 changes.
- The earlier `c7f57c3e_0` and `800d221b_0` gains are fixed-pool observations.
  They require remote four-L4 pool confirmation and must not be extrapolated
  from one local GPU.
- If the adapter dev succeeds and retains all known outputs, it should be
  compared against the leading Evgen arm on the same tasks before either gets
  a scoring slot.

## Authorization

No dev push or scoring submission is authorized by this document.
