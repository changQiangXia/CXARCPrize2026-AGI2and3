# ARC-AGI-3 Next Strong Candidate Plan

Time:

- UTC: `2026-10-24T15:04:03Z`
- UTC+8: `2026-10-24T23:04:03+08:00`

Revision: `2026-10-24T15:58:00Z` adds the pre-model-A/B persistent-cycle
trigger described below. The objective is score through completion, not
serving throughput.

Revision: `2026-10-24T16:06:00Z` adds a 32-transition control/click
action-effect compiler and feeds the previous probe's observed outcome into
the next checkpoint.

Revision: `2026-10-24T17:42:58Z` makes probe ordering state-conditioned:
continue the last stable control when there is no cycle/HUD-only/no-op, and
retain the alternate-probe ordering only for risky states. This was selected
on 623 verified successful-route checkpoints after a paired game-cluster
bootstrap and then rechecked on the native Skyfall engine.

Revision: `2026-10-24T18:18:27Z` replaces largest-object click targeting with
HUD-filtered all-component enumeration, compact edge-object support, and
spatial-repeat click continuation. On 701 verified next-click windows this
raised canonical future-state hits from 0 to 218 with a paired game-bootstrap
lower bound of +6.1 points.

Revision: `2026-10-24T19:20:22Z` permits a repeated click target or a unique
same-color/shape successor to precede control fallback only when the state is
safe and `INTERACT` is unavailable. On 1,298 mixed consecutive-click windows
this raised canonical hits from 220 to 313, with four game wins and no
regressions against the current fallback. The guarded operator raises native
Skyfall canonical hits from 42/95 to 48/95.

Status: the local trigger audit, ranking audit, and candidate implementation
are complete.
This document does not authorize a Kaggle dev push/run or a competition
submission.

## 1. Starting point

Current scored control:

- candidate: `candidate_duck_memory`
- submission: `57567132`
- public score: `30.23`
- public rank: `650 / 4770`
- top 10% cutoff: `30.89`
- top 5% cutoff: `32.21`
- top 2% cutoff: `33.55`
- top 1% cutoff: `35.62`

The exact Franzen v1 base has a selected public observation of `34.30`.
Byte-identical and near-identical copies have much larger variation; the broad
repeated-copy sample is mean `25.77`, SD `3.93`. A single hidden run therefore
cannot distinguish a small mechanism effect.

The leaderboard leader is at `68.91`, but no matching immutable public source
has been recovered. The local archive tops out at `34.30`; inaccessible
leaderboard claims are not a reproducible base.

## 2. Decision

Do not make either of these the next main candidate:

- `MULTIMODAL_UPSCALE` 10 -> 4 by itself;
- mandatory per-action prediction syntax as the default behavior.

Upscale 4 remains a useful low-risk ablation, but it does not explain a
two-to-four-point improvement and is not strong enough to be the next headline
candidate.

The mandatory prediction gate has a large format-compliance and throughput
surface. The later public TAAF head explicitly permits action without complete
certainty. Keep it behind a soft, trigger-only variant.

The v3 dev trace also weakens a cycle-guard-first strategy:

- `1,246` environment actions;
- `1,230` actions changed the board;
- `16` direct no-ops;
- only `17` repeated full-board states after an action.

The base no-op guards already cover most of that opportunity. A generic cycle
guard is not the main explanation for missed levels.

## 3. Candidate thesis

The next candidate should target **completion**, not cosmetic action-count
tuning. The primary hypothesis is a trigger-only hypothesis/probe controller:

> At a small number of observable uncertainty checkpoints, force one compact
> hypothesis review and one discriminating action before allowing another long
> batch. Preserve the current model, serving stack, memory layer, concurrency,
> context policy, and scheduler.

Working name: `candidate_arc3_memory_hypothesis_probe`.

The selected first no-progress checkpoint is `50` actions, with an optional
second checkpoint after another `180` actions. This threshold was selected
from trigger frequency before any candidate score was observed: the public
Tufa 25 x 20 corpus produces `515` triggers across `500` runs, `436` of which
are on ultimately incomplete levels.

The controller is model-agnostic and deterministic. It does not read hidden
game source, game identifiers, scorecards, or private evaluator state. It only
uses the same observations and action-result fields exposed to the agent.

The base notebook disables its general world-model sections. The candidate
therefore stores only a bounded same-level checkpoint record: goal hypothesis,
alternative, expected observation, and discriminating action. This keeps the
mechanism narrow and avoids switching on the entire base memory framework.

Before a 50-action no-progress checkpoint, the controller also watches a
lightweight interior-state hash on every action turn. If the same cycle period
is observed on four distinct action numbers after at least eight level actions,
it requests the same one-action checkpoint. Repeated inspection turns at one
action number cannot confirm a cycle.

At each checkpoint it also compiles the last 32 visible transitions into a
bounded control/click effect table. If the last control still has a stable
local/global effect and the visible state is not cyclic, HUD-only, or a no-op,
that control is offered first as a continuation. Risky states fall back to
mixed, stable changes, inferred directions, then untried controls. The outcome
of the checkpoint action is recorded and injected at the next same-level
checkpoint.

When an opposite direction was not observed, a stable movement vector can be
negated into an explicitly labeled inverse-control hypothesis. This does not
force the action; it only expands the ranked probe set.

For click states the operator excludes large-span HUD components touching the
board border, retains compact edge objects, enumerates all remaining
components, and tracks the component hit by each recent click. When two nearby
clicks hit the same color/shape, the nearest matching component center is
offered as a repeat-click hypothesis. Telemetry records whether that
hypothesis was exposed, selected, effective, or a no-op.

In mixed control/click games, the repeat-click hypothesis takes priority over
control fallback only when `INTERACT` is not currently available. This keeps
interaction-oriented games on the control-first path while covering verified
click-sequence gains in public `dc22` and `lf52`.

When there is exactly one same-color/shape candidate for the last clicked
component, that unambiguous successor is also offered. Larger ambiguous
candidate sets fall back to the normal ranking. A learned 19-feature ranker
failed leave-one-game-out validation and was rejected.

The controller also computes deterministic grid evidence at each checkpoint:
connected foreground colors/components, active bbox, transition type,
changed-cell bbox, border-only HUD detection, and recent interior cycles. This
operator output is injected directly and, together with the action-effect
table, is bounded to 1600 characters; action effects have a 420-character
sub-budget.
If the evidence is border-only or cyclic, an exact repeat of the immediately
preceding action is blocked once; reissuing it explicitly overrides the block.

### Why this direction

- Public trajectory analysis found completion to be the dominant score source:
  one additional completed level per game is worth far more than a moderate
  action reduction.
- Public controlled work summarized in project research points to early goal
  lock-in as a larger failure source than isolated no-op actions.
- The exact public Tufa 25 x 20 example gives repeated trajectories for
  calibrating when uncertainty review would have fired.
- The later TAAF head encourages clear planning while explicitly allowing an
  action without complete certainty. A soft checkpoint matches that behavior
  better than a mandatory prediction grammar.

### Trigger design

The first prototype will expose all trigger thresholds as logged parameters.
Candidate defaults will be selected only after local event replay:

1. first decision on a new level;
2. immediately after a context drain;
3. after a sustained no-progress interval calibrated from event data;
4. after a persistent visible-state cycle confirmed across four action turns;
5. after two consecutive branch-level contradictions, if the current model
   already provides a machine-readable expectation.

The injected block asks for:

- one current goal hypothesis;
- at most two alternatives;
- the strongest supporting and contradicting observation;
- one next action that best distinguishes the alternatives;
- an optional expected observation, recorded but not mandatory.

Only the next action is executed before returning control to the normal agent.
The controller never resets a game merely because a hypothesis is weak.

## 4. Controls and independent variables

Primary control:

- exact `candidate_duck_memory` source;
- same model, quantization, drafter, server, tokenizer, prompts, scheduler,
  concurrency, budgets, and upscale value;
- `ARC3_HYPOTHESIS_PROBE=0`.

Treatment:

- same notebook and inputs;
- `ARC3_HYPOTHESIS_PROBE=1`;
- no other behavioral change.

Secondary control:

- exact base with `ARC3_SOLVED_LEVEL_MEMORY=0`.

The secondary control is required to retain the existing `30.23` observation
without retroactively claiming a memory effect.

## 5. Local evaluation

### Evidence to build first

- Parse the full public 25 x 20 Tufa trajectory set when available locally;
- replay all existing v3 event/request/prompt artifacts;
- label each zero or incomplete level by failure mode:
  - never starts;
  - cannot clear level 1;
  - deterministic no-op / fatal loop;
  - wrong goal hypothesis;
  - wrong transition hypothesis;
  - long but productive tail;
  - timeout or allocation failure;
- estimate how often each trigger would have fired and how many actions it
  would have replaced.

### Fixed panels

1. `stable_screen`: the existing fixed public screening panel.
2. `hard_tail`: locked games below the public-panel median.
3. `parametric_25`: transfer smoke test; never train on it.
4. `skyfall_generated`: OOD/tool-stress smoke test only.

### Pre-registered promotion gate

Primary metric: paired game-level RHAE delta.

- at least four paired passes per arm for screening;
- paired mean RHAE delta at least `+1.0`;
- at least `+2` net completed levels with no game losing two or more levels;
- game-cluster paired bootstrap 95% lower bound above zero;
- no zero-first-action regression;
- no timeout regression;
- tokens per completed level no worse than `+10%`;
- at least one positive replicate on the locked hard-tail panel.

For a serious finalist, repeat to eight passes per arm. A result below the
noise floor is inconclusive, not a reason to spend a hidden submission.

### Kill conditions

Reject the candidate if:

- fewer games clear level 1;
- total completed levels fall;
- gains are driven by one game or one pass;
- trigger frequency causes model-call or token overhead above the registered
  budget without a completion gain;
- the gain disappears on the hard-tail panel;
- any artifact, schema, first-action, or runtime canary fails.

## 6. Candidate build sequence

1. Add an offline trigger simulator and replay it over existing traces.
2. Wire the controller into the model-free `arc3_lab` session layer.
3. Add unit tests for trigger timing, level reset, context trim, budget bounds,
   and no double action.
4. Build the private notebook from the frozen v3 source and one treatment flag.
5. Run static readiness, artifact canaries, and the complete local test suite.
6. Run a paired control/treatment remote dev only after explicit approval.
7. Audit the downloaded artifacts and paired metrics.
8. Freeze the candidate only if the promotion gate passes.
9. Ask for separate explicit approval before any competition submission.

No training process is required for this candidate. If a later fine-tune is
considered, it must start from a pretrained checkpoint, use game-disjoint
training/validation, and remain serial with no parallel training job.

## 7. Resource split

Local resources:

- 16 vCPU;
- 62 GB RAM planning budget;
- one `vGPU-32GB`;
- local public environments, recorded traces, E3 scheduler replay, and
  model-free controller tests.

The exact 74-95 GB remote Qwen serving stack cannot be reproduced on the local
32 GB GPU. Therefore:

- local work must maximize replay, simulation, prompt/controller correctness,
  artifact checks, and small-model smoke tests;
- remote dev is reserved for exact model compatibility and one paired
  control/treatment integration check;
- remote compute is not used for hyperparameter searches;
- no training is run in parallel.

## 8. Fallback queue

If trace analysis shows that early goal lock-in is not the main loss:

1. test the Sujan level-1 priority floor in E3 simulation;
2. test upscale 4 as a throughput-only ablation;
3. consider verified structured memory only after the simpler controller is
   closed out;
4. consider fine-tuning only if a smaller pretrained model can be evaluated
   game-disjointly on local hardware.

Do not stack these mechanisms into one unmeasured candidate.

## 9. Success definition

A candidate is ready for a guarded hidden-score attempt only when:

- its source and inputs are immutable and hash-pinned;
- the only behavioral difference from the control is documented;
- paired public and hard-tail evidence survives replication;
- it produces complete artifacts with every game taking at least one action;
- licensing remains acceptable for a possible Final Submission;
- the user has explicitly approved remote dev and, separately, submission.

The medium-term target is a repeatable candidate above the top-5% cutoff
(`32.21`) and preferably around or above the top-2% cutoff (`33.55`). A
one-run score near `31` is treated as noise-level evidence, not as a new
stable baseline.
