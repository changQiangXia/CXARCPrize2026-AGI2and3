# ARC2 improvement plan

Recorded: `2026-11-02 02:25 +08:00`

## Correction 2026-11-02 22:03 +08:00

The actual Evgen A/B transfer run demoted both pixel mechanisms:

- high-quorum synthesis did not recover `3dc255db_0`;
- secondary dual-metric selection did not recover `4c7dc4dd_0`;
- high-quorum synthesis changed `4c7dc4dd_1` to another wrong grid;
- horizontal semantics restored `b5ca7ac4_0` after ordinary structural A+B
  selection lost it.

The safe primary candidate is now:

`kaggle_kernels/candidate_arc2_evgen_structural_semantic/`

Dev v1 completed and preserved schema plus existing experts, but the new
horizontal stage failed open because of a module-name mismatch
(`horizontal_motion_expert` versus the written
`arc2_horizontal_motion_expert.py`). The import is fixed; v2 is pushed and
waiting for the first delayed status check.

Treatment stack:

1. exact scored Evgen A/B base;
2. structural and strict consensus3 selection;
3. demonstration-complete horizontal semantics;
4. Astra, exact-rule union, connector, and code-pack experts;
5. no synthetic pixel guard.

Safe frozen-pool progression:

`34.8333 -> 35.8333 semantics -> 36.8333 Astra -> 38.3333 sparse`.

Final local reference: `38.3333 / 120 = 31.9444%`, `+1.0` task unit above the
previous structural-sparse composite. Paired bootstrap versus structural is
`[+0.4167, +6.2500]` points with `P(delta > 0) = 0.98255`.

The aggressive cross-expert package remains archived at a higher Woguoat-pool
reference (`39.8333`) but is no longer the primary because two of its three new
outputs failed actual Evgen transfer.

Evidence:

- `research/ARC2_STRUCTURAL_SEMANTIC_20261102.md`;
- `research/ARC2_STRUCTURAL_SEMANTIC_20261102.json`;
- `research/ARC2_EVGEN_CROSS_EXPERTS_KEY3_REPLAY_20261102.json`;
- `research/ARC2_EVGEN_STRUCTURAL_SEMANTIC_VALIDATION.json`.

## Update 2026-11-02 21:27 +08:00

Added the strongest local composite:

`kaggle_kernels/candidate_arc2_evgen_structural_cross_experts/`

Treatment stack:

1. exact scored Evgen V21 dual-pass base;
2. structural runner-up and strict cross-pass consensus3;
3. frozen A/B pixel supermajority guard;
4. demonstration-complete horizontal framed-object semantics;
5. Astra, exact-rule union, connector, and code-pack overlays.

Frozen public candidate-pool progression:

`31.8333 -> 32.8333 -> 34.8333 -> 36.3333 -> 37.3333 -> 38.3333 -> 39.8333`.

The final arm is `39.8333 / 120 = 33.1944%` with seven gains relative to
structural selection and zero known losses. Seven independent panels are also
zero-loss; pixel consensus transfers to stress seed 1, and semantics transfers
to four independent panels.

Relative to the previous `37.3333` structural-sparse composite, the three new
outputs are `3dc255db_0`, `4c7dc4dd_0`, and `b5ca7ac4_0`, worth `+2.5` task
units / `+2.0833` percentage points on the same frozen candidate surface.

Task-level paired bootstrap versus structural selection is
`[+1.2500, +7.9167]` percentage points with
`P(delta > 0) = 0.99775`.

The experiment is selection-validated but not an end-to-end Evgen replay.
The conservative guard changes 25 attempt-2 outputs for two public gains:
10 high-quorum synthetic repairs, 12 generated pass-A runner-ups, and 3
strict secondary dual-metric runner-ups. The semantic rule has no trigger on
the provided test-shaped sample. The package is
therefore a high-upside local challenger pending user dev approval, not a
hidden-score estimate.

High-support rank-3 policies were rejected in the same audit: the strongest
public net gain was `+0.8333`, but it lost `d8e07eb2_0` or `2d0172a1_1`, and
most of its upside was already covered by the later semantic expert. The
secondary dual-metric hedge was retained because it added `4c7dc4dd_0` with
three changes and zero losses across all eight panels.

A vertical counterpart to the horizontal framed-object expert was also
demonstration-complete and ID-blind, but triggered on `0/1,000` training,
`0/120` public evaluation, and `0/240` provided test-shaped tasks. It was
killed with no runtime cost.

A semantic GPU prefilter was considered and rejected for the current
score-first candidate. It would skip `b5ca7ac4` before TTT, saving about
`6.5 min` on the local one-GPU run, but horizontal semantics only owns
attempt 2. Skipping the model would discard its independent attempt-1 hedge.
Keep semantic prefiltering as a runtime-only fallback if the competition
runtime becomes the binding constraint.

A D4-equivariant wrapper around the horizontal expert was also scanned across
all `1,000` training, `120` evaluation, and `240` provided test-shaped tasks.
It found no task beyond the existing `b5ca7ac4` trigger; orientations
`0/2/5/7` agreed exactly on that task. The wrapper is mathematically cleaner
but adds eightfold semantic CPU work with no measured coverage gain, so it was
not imported into the score-first package.

A local Qwen2.5-Coder-7B code-agent run generated six programs for each of
`3dc255db` and `4c7dc4dd`. All twelve programs were extracted, but verified
demonstration-complete programs: `0`. No code-agent candidate entered the
package. Artifact: `research/ARC2_CODE_AGENT_KEY2_20261102.json`.

Full regression: `267 passed`.

Evidence:

- `research/ARC2_STRUCTURAL_CROSS_EXPERTS_20261102.md`;
- `research/ARC2_STRUCTURAL_CROSS_EXPERTS_20261102.json`;
- `research/ARC2_EVGEN_STRUCTURAL_CROSS_EXPERTS_VALIDATION.json`.

## Update 2026-11-02 20:10 +08:00

Added a new local challenger:

`kaggle_kernels/candidate_arc2_evgen_structural_sparse/`

It changes only attempt-2 selection on the remote-dev-validated Evgen
consensus/sparse base:

1. on selector agreement, prefer the more structurally distinct
   KGMon/probmul runner-up;
2. stack a third candidate only when it appears in at least three of four
   pass/metric top-two rankings;
3. retain exact-rule, connector, and code-pack attempt-2-only overlays.

Frozen 120-task candidate-pool reference:

`31.8333 -> 32.8333 -> 33.8333 -> 34.8333`.

The final step adds `800d221b_0`; the structural step adds `c7f57c3e_0`.
Neither step loses a known output. Seven independent panels are also zero-loss,
with only two outputs changed. Sparse experts contribute another `+1.5`
task-normalized units on their separate replay.

The gain is selection-optimistic and the actual four-L4 candidate pool may
differ. A single-GPU three-task smoke is running on `c7f57c3e`, `cbebaa4b`, and
`f560132c`. No push/dev/scoring is authorized.

Two newly public symbolic claims were rejected after audit:

- the `35.9` LOO-DSL pre-pass fires zero times on public evaluation and
  independent stress, and all its test-shaped exact outputs are already in
  the exact-rule union;
- the `33.89+` verified-geometry solver produces three public exact outputs
  that are already solved by neural/Astra and fires zero times on the
  test-shaped sample.

## Update 2026-11-02 20:48 +08:00

The selector integration review found and fixed a real pass-tag mismatch:
the Evgen finalizer stores Pass B as `.second`, while the selector originally
recognized only `.p2`. The selector now supports `.p2`, `.b`, and `.second`.
This is required for the strict cross-pass consensus to run online.

Lux half-cost A/B was tested end to end on one local GPU:

- Pass A `889.80 s`;
- Pass B `1040.74 s`;
- `c7f57c3e` was absent from Pass A but rank-1 in Pass B under KGMon,
  full-probmul, and augmentation-NLL;
- `800d221b` was rank-2 in Pass A;
- pooled selection solved `2/2` tasks with no attempt-1 changes.

This confirms independent seed generation as the useful lever. A Lux expert
composite was also built by adding Astra, the exact-rule layer, connector and
code-pack; its A/B replay is `2/2` with zero changes on the targeted panel.

Anchored adapter remote dev completed with `1/3` exact, zero changes, and no
adapter-anchor branch on any task. It is retained only as a fallback.

## Update 2026-11-02 14:03 +08:00

Added the zero-parameter attempt-2 consensus gate:

- KGMon stays attempt 1;
- if KGMon and full-probmul agree on top-1, keep the KGMon second attempt;
- on disagreement, use the first distinct full-probmul candidate;
- adapter diversity remains restricted to the agreement branch.

Full 120-task / 164-output NVARC-A audit:

- KGMon `31.8333`;
- consensus gate `32.8333`;
- gained `a6f40cea_0`, lost none.

The stable-base candidate is
`kaggle_kernels/candidate_arc2_evgen_consensus_sparse/`; it also retains the
exact-rule and sparse-expert layers. No remote or scoring authorization.

We also tested the more aggressive `KGMon attempt1 + full-probmul
attempt2` hybrid:

- full local NVARC-A pool: `33.8333` (two gains, no known loss);
- seed archive 0: loses `6e453dd6_0` when replacing its exact KGMon second
  candidate;
- seed archive 1: no selected gain.

The hybrid is therefore rejected as a general policy; the disagreement-only
gate remains the safer choice.

Actual adapter-C validation:

- task `31f7f899`, one local worker;
- A `222.5s` + C `246.4s`;
- 506 adapter tensors loaded;
- selector branch `adapter_diversity` with `12/16` top-1 support;
- `attempt_2` exact, `attempt_1` preserved, zero known loss.

This moves adapter-C from a panel-only hypothesis to a locally confirmed
candidate-generation mechanism, while leaving the stable Evgen composite as the
less complex finalist.

## Update 2026-11-02 13:16 +08:00

The live Version 4 score is `28.47`, which matches the local seed-0 draw and
the repeated public original-family range rather than the single `33.89`
draw. The highest-value new levers are sparse deterministic experts that add
candidates outside the stochastic TTT pool:

- connector assembly: `cbebaa4b` both outputs exact;
- 2x2 code-panel packing: `f560132c` test output 1 exact;
- combined replay: `28.1944 -> 29.4444`, three gains and zero losses;
- all 1,000 training tasks trigger neither expert;
- both experts change only `attempt_2` and fail open independently.

The current stability portfolio is:

1. exact scored Evgen V21 dual-pass + exact-rule prefilter + the same two experts;
2. Koushik connector + code-pack composite;
3. the original rule/Astra fallback.

Third-seed reseeding was rejected after a complete seven-task / twelve-output
run generated no exact truth.

## Update 2026-11-02 09:27 +08:00

The staged-LOO escalation was rejected after an eight-task confirmation:
control `62.5`, staged `58.3333`; `b6f77b65_0` and `b6f77b65_2` were lost at
rank 3. The current safe fallback is:

`kaggle_kernels/candidate_arc2_nvarc_astra_rule/`

It binds the NVARC adaptive source, disables staged LOO, keeps stable CRC32
scoring seeds, and adds Astra/D4, structural V23 and exact-rule union
overlays. It preserves the b6 outputs and scores `29.4444` on the frozen
120-task NVARC-A CPU replay (`26.9444` base). No remote action is authorized.

## Diagnosis

The public reproducible ARC2 frontier is concentrated in a Koushik/NVARC-like
model path. Public leaderboard examples and the local record show that model
scores are noisy and that candidate selection has been over-explored:

- exact-rule and verified-search additions are cheap but only fire on the
  test-shaped distribution;
- public-evaluation rules currently fire on `0/172` outputs;
- fill-only deep decode, likelihood reranking, reverse verifiers, rank-3
  selectors, and cross-family second candidates have all failed fixed gates;
- the main remaining lever is new model candidate generation or a scheduler
  that spends the fixed GPU budget more effectively.

## Ranked hypotheses

| Rank | Hypothesis | Mechanism | Evidence | Expected gain | Cost | Kill / status |
| ---: | --- | --- | --- | ---: | ---: | --- |
| 1 | Rule-skip object union | Exact demonstrations cover 82 test-shaped outputs and skip 76 tasks | Full 1,000-task audit; 82/76 exact, wrong 0; runtime smoke | `+3.33` rule floor vs prior 27.9167 | 0.2h CPU | **keep** |
| 2 | Koushik object-union skip | Apply union only to `attempt_2` after known Koushik/Astra path; remove covered tasks from GPU queue | Parent 33.89 lineage; 203 tests; precompute smoke; dev 0 skips | preserve parent, gain rule floor on hidden-visible test | 0.1h CPU | **primary finalist** |
| 3 | Verified-search prefilter | Search only exact-uncovered tasks with explicit cache binding | 67 prefiltered, 173 searched, 9 entries, 0 error | removes ~32% search work; avoids cache bug | 0.1h CPU | **keep** |
| 4 | Object-level D4 mapping | Infer per-color D4/translation/recolor maps with component cap | 240 test tasks: 1 unique hit, all overlapping; eval 0 | 0 | 0.05h CPU | **kill** |
| 5 | Fill-only low-probability deep pass | Fill duplicate attempt 2 from a deeper decode | 3 tasks/4 outputs: 0 gain, 0 loss, 0 timeout | 0 | 0.33 GPU-h | **kill** |
| 6 | Demo-swap / likelihood rerank | Append candidates as an extra demonstration and score held-out demo NLL | 172 eval outputs: S1_base 3W/12L; independent checker 5 losses | negative | 0.1h public replay | **kill** |
| 7 | New model candidate family | A genuinely different TTT/model family or micro-finetune that produces a truth outside the Qwen pool | Existing TRM/K2/D4 adapters do not clear fixed panels | unknown; must create net-new exact output | hours, serial GPU | **next experiment** |

Deterministic fallback outside the ranking: the CPU-only
`candidate_arc2_rule_only_object_union` reproduces the 82-output rule floor
without model weights or GPU. It is an operational hedge, not a source of
additional score above the rule union.

## Execution discipline

- One GPU job at a time.
- Every candidate keeps attempt 1 frozen.
- Every rule overlay fails open and requires one unique grid.
- No task ID or stored answer lookup at inference.
- No remote dev or scoring without explicit user approval.
- Public-evaluation measurements are used for model behavior; test-shaped
  measurements are used only for rule coverage.

## Promotion gate

A new model-side candidate must pass a fixed, task-disjoint panel with:

- at least one net-new exact output;
- zero known exact losses;
- unchanged attempt 1;
- valid schema;
- all tasks terminal;
- no timeout;
- runtime inside the measured GPU envelope.

Without all six, it remains a shadow experiment.

## Artifacts

- `research/ARC2_OBJECT_REMAP_UNION_20261102.md`
- `research/ARC2_KOUSHIK_OBJECT_UNION_SKIP_20261102.md`
- `research/ARC2_STARVED_DEEP_FILL_RESULT_20261102.md`
- `research/ARC2_PUBLIC_INTEL_20261102.md`
- `research/experiments/arc2_plan.json`

## Update 2026-11-02 11:15 UTC — anchored adapter recovery

The aggressive adapter tail was replay-audited on `pilot8`, `eval16` and
`public16`. It produced two public16 gains but also lost `d8e07eb2_0`. The
cause was allowing a rank-3 adapter grid already present in the complete base
pool.

The corrected policy is:

- rank 2 may promote a lower-ranked base grid;
- rank 3 must be absent from the complete base pool;
- fully supported outputs are frozen;
- primary anchor agreement and 75% support remain required;
- attempt 1 remains frozen.

Public16 control is `9.0`, aggressive is `10.5` with one loss, and anchored
rank-3 is `11.0` with gains `31f7f899_0` and `8f3a5a89_0`, no known loss.
Two real local A/C runs independently recovered the exact grid in
`8f3a5a89` and `31f7f899`; both had base truth at rank 3 and adapter truth at
rank 2.

The corrected local candidate is
`kaggle_kernels/candidate_arc2_adapter_rule_sparse_anchored/`. It is not
remote-dev-tested and does not consume another dev opportunity. The stable
Evgen composite remains the lower-complexity finalist; this correction is the
next challenger if another dev opportunity becomes available or if the
currently running aggressive challenger exposes a clear advantage.

## Skill transfer: seed variance and selector ownership

The climb-skill ARC-2025 case card records the 5th-place team changing only the
random seed, with public/private swings of roughly 3.33--6.67 task units. This
matches the local ARC2 observation that candidate truth can move between
passes (for example, `8f3a5a89` and `31f7f899` have truth at base rank 3 but
adapter rank 2 in the real A/C runs).

Consequence for ARC2:

- do not choose a candidate from a single seed’s apparent winner;
- preserve base `attempt_1` and use rank-2/3 adapters only under an anchored,
  no-loss gate;
- keep the stable Evgen composite and the corrected adapter candidate as
  separate arms rather than averaging their outputs blindly.
