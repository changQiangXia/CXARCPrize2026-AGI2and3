# ARC-AGI-3 Frontier Controller Experiment

Recorded:

- UTC: `2026-10-25T04:55:45Z`
- UTC+8: `2026-10-25T12:55:45+08:00`
- Refreshed UTC: `2026-10-25T05:51:17Z`
- Refreshed UTC+8: `2026-10-25T13:51:17+08:00`

This document records the first implementation wave derived from the seven
ARC3 discussion documents dated 2026-10-25. It does not authorize a Kaggle
kernel push, remote dev run, competition submission, or polling loop.

## Decision

The strongest local candidate is now:

`kaggle_kernels/candidate_duck_memory_fork_retry_frontier/`

It extends the frozen `30.23` memory submission lineage:

```text
memory
  -> level-1 eight-action goal fork
  -> one-shot level-1 140-action RESET retry
  -> frontier evidence/control stack
```

The candidate is locally ready for a matched remote A/B. It is not claimed to
score higher than `30.23`; no remote run exists.

Artifact hashes:

| Artifact | SHA-256 |
|---|---|
| Notebook | `1eed91a6ac87f537559c5974f10443283f57aa1ac13ed5227ef8cc83dcf24baf` |
| Candidate manifest | `7f901822d6194ece6f6ea32d982a4ccc6ecc9cffe1e8580f2773474fe8ef976d` |
| Kernel metadata | `c883556b2bd821318a1285247216311f8fb93f14500b42833489d0324656e045` |
| Episodic controller | `a1ee7ac3d921b4fe67f5990e53b3cf1725ac1a9ec4361655f535bce7e5f42aef` |
| Prediction gate | `1378e0c5368131af5ec6a5c4ac2219f30a61b4afea25d8f1d9f812502ae17640` |
| Runtime post-processor | `a7ea071e10e933996e1ce9b04461ce40518a2e6468a412a3539080fe5cde5386` |

## Implemented from the seven plans

### 1. Lossless episodic store and programmatic retrieval

Implemented in `src/arc3_episodic_controller.py`.

- Every settled runtime transition is written to an append-only
  `events.jsonl` ledger.
- Stable transition IDs use the form `T000001`.
- Frames are content-deduplicated with stable 128-bit BLAKE2b keys and stored
  as exact integer grids.
- Each event records action, level, step, effect class, changed-cell count,
  changed-region bbox, before/after frame hashes, and observed state.
- Context trimming does not delete the evidence ledger.

The existing Python tool now exposes:

```text
history_search(action, level, effect, changed, start, limit)
inspect_frame(ref, bbox)
read_pixels(ref, x0, y0, x1, y1)
state_action_lookup(action_name, ref)
scene_profile(window)
frontier_graph(max_depth)
```

These are in-sandbox functions, so no second model tool or external API call is
introduced.

### 2. Evidence-linked playbook

Implemented in the same module.

The model may persist:

```text
PLAYBOOK VERIFIED: <claim> | evidence=T000001,T000002 | scope=level
PLAYBOOK ASSUMED: <claim> | scope=game
PLAYBOOK RETRACT: PB0001
```

Verified claims are rejected unless every evidence ID exists in the durable
ledger. Level facts are invalidated on level transition; generic game facts
remain. A newly observed RESET also demotes all active level facts to archived
counterexamples, while leaving the original evidence queryable. This survives
context compaction without treating unsupported prose as memory. The rendered
block is pinned into the system prompt and only replaced when the playbook
changes, avoiding a repeated 1,250-character block in every user turn.

### 3. Prediction-checked action queues

`src/arc3_prediction_gate.py` now implements the revised policy:

- one exploratory action may omit predictions;
- a multi-action queue requires one gradable prediction per step;
- all predictions are parsed before the first paid action;
- execution is one step at a time;
- a mismatch, HUD-only effect, level transition, or terminal state stops the
  remaining queue under the default `hud_only` barrier policy;
- a correctly predicted no-op remains recoverable; `noop_only` and `any`
  barrier policies remain available as matched switches;
- the actual result is returned as a counterexample.

### 4. Reversible runtime post-processing

`src/arc3_runtime_postprocess.py` adds:

- an immediate no-op/HUD-only same-action latch;
- a single identical repeat overrides the latch;
- gameplay change, level change, or a different action clears it;
- refusals run through the solver guard as a visible `known_noop` result,
  rather than surfacing as a generic sandbox-host failure;
- exact-state no-op and per-snippet repeat-state guards are enabled in the
  candidate;
- level 1 remains unguarded by the upstream exact-state guard;
- a 1,800-second first-action fallback uses only a currently legal action;
- two consecutive action-free analysis turns also trigger the same legal
  first-action fallback, preventing an analysis-only loop from outlasting the
  wall-clock deadline;
- every guard exposes a matched off switch.

### 5. Routing and lookup

The runtime can derive a deterministic route from observable history:

```text
control-dominant -> control/relative continuation
click-dominant   -> component proposal + prediction queue
HUD-heavy        -> suppress HUD and recover
no-op-heavy      -> exact state/action backoff
cold scene       -> uniform exploration
```

No game ID, file name, hidden state, or absolute public-route coordinate is a
route input.

### 6. Observed-state frontier graph

`frontier_graph(max_depth)` builds a HUD-masked graph directly from the
immutable runtime history:

- nodes are visible gameplay-state hashes;
- edges are observed `(state, action, effect, evidence ID)` transitions;
- tested actions are removed from the current live legal-action set;
- untested legal actions become the immediate frontier;
- if the current node is exhausted, breadth-first search can return the
  shortest observed path to a historical node with untested controls.

Border masking is fixed at two cells, and the graph is advisory. It does not
reset the game, replay a route, or bypass legality/latency gates.

Longest public pass-0 trace benchmark:

- 475 actions;
- 240 masked-state nodes;
- 474 observed edges;
- 8,010,980-byte sandbox payload;
- `0.87–0.99` seconds end-to-end across repeated runs, including process
  startup and payload transfer.

No current-node exhaustion fallback was needed on that trace because four live
legal controls remained untested. A synthetic test separately verifies the
nearest historical frontier search.

The graph was also tested as an autonomous fallback on the exact
`parametric_25` engine panel:

- three policy seeds;
- 300 actions per game;
- 25 games and 75 paired game-seed observations;
- frontier mean level delta versus random: `-0.0533`;
- frontier mean RHAE delta versus random: `-0.0498`;
- net level delta: `-4`;
- paired score wins/ties/losses: `12/48/15`.

The same three-seed comparison on the independent Skyfall panel also failed:

- 11 games and 33 paired observations;
- frontier mean level delta: `-0.1212`;
- frontier mean RHAE delta: `-0.0123`;
- net level delta: `-4`;
- paired score wins/ties/losses: `3/25/5`.

A cheaper stable-continuation fallback was also tested: repeat the last action
while it changes gameplay state, then rotate to the next deterministic
candidate after a no-op.

- parametric_25: net `-7` levels, score wins/ties/losses `10/51/14`,
  mean RHAE delta `-0.0736`;
- Skyfall: net `-7` levels, score wins/ties/losses `0/26/7`,
  mean RHAE delta `-0.0138`.

Decision: reject both autonomous frontier and stable-continuation fallbacks.
Keep `frontier_graph()` as an advisory evidence-retrieval tool for the model
after stagnation or context loss.

## Matched local factorial

Four private, offline arms are generated under:

`kaggle_kernels/frontier_factorial/`

| Arm | Evidence | Prediction + runtime guards |
|---|---|---|
| [control](/root/autodl-tmp/arc-prize-2026-arc-agi-3/kaggle_kernels/frontier_factorial/control/candidate_duck_frontier_arm_control.ipynb) | off | off |
| [evidence](/root/autodl-tmp/arc-prize-2026-arc-agi-3/kaggle_kernels/frontier_factorial/evidence/candidate_duck_frontier_arm_evidence.ipynb) | on | off |
| [guards](/root/autodl-tmp/arc-prize-2026-arc-agi-3/kaggle_kernels/frontier_factorial/guards/candidate_duck_frontier_arm_guards.ipynb) | off | on |
| [full](/root/autodl-tmp/arc-prize-2026-arc-agi-3/kaggle_kernels/frontier_factorial/full/candidate_duck_frontier_arm_full.ipynb) | on | on |

All arms retain the same frozen model, serving stack, memory, fork, retry, and
existing operator heuristics. This gives four single-factor and interaction
comparisons without changing the base candidate.

Static matrix readiness and isolated installation tests both pass. The four
arms remain private and no kernel was pushed.

## Public pass-0 audit

Source:

- 25 Tufa public pass-0 streams;
- 3,720 action events.

Recorded classes:

| Effect | Count |
|---|---:|
| gameplay change | 2,472 |
| HUD-only | 689 |
| no-op | 517 |
| level completed | 17 |
| unknown first transition | 25 |

Immediate follow-up after a no-op or HUD-only effect:

| Follow-up | Count | Effective |
|---|---:|---:|
| same action | 666 | 97 (`14.6%`) |
| different action | 532 | 290 (`54.5%`) |

The same-action latch is therefore evidence-backed but remains reversible.
Table-key consistency was:

| Observable key | Repeated observations | Effect consistency |
|---|---:|---:|
| interior + action | 1,739 | `86.08%` |
| interior + action `% 8` | 538 | `89.59%` |
| full frame + action | 791 | `73.32%` |
| border phase + action | 1,800 | `77.61%` |

`state_action_lookup(..., phase_mod=8)` therefore returns both broad-interior
and phase-filtered support/conflict counts. No table result is a permanent
blacklist.

Prediction-queue barrier audit:

- 514 multi-action batches;
- 193 had an unproductive action before the final batch position;
- 1,085 later actions existed after the first such action;
- 106 batches showed later gameplay change;
- only 1 batch showed a later level completion.

Policy comparison:

| Policy | Triggered batches | Actions after trigger | Later level completions lost |
|---|---:|---:|---:|
| immediate any no-op/HUD | 193 | 1,085 | 1 |
| immediate HUD-only | 142 | 688 | 0 |
| immediate no-op-only | 105 | 682 | 1 |
| consecutive two unproductive | 125 | 763 | 0 |

The immediate `any` policy was therefore rejected as the default. The final
default is `hud_only`: it stops more aggressively than the two-unproductive
policy while preserving the observed completion opportunity. Prediction
mismatch still truncates every queue independently.

## Negative ML and attention evidence

### Small 2D-attention residual ranker

A tiny patch-token model was trained serially with:

- 16 color planes;
- 8x8 visual patches;
- axial 2D sin/cos patch positions;
- candidate-action cross-attention;
- repeat-last-control prior;
- a near-zero residual gate;
- mixed pairwise + six-way listwise objective.

Fixed 8-game holdout:

- pairwise accuracy `80.6%–83.5%`, above the `70.6%` pairwise baseline;
- full six-action top-1 `47.1%–57.9%` versus repeat-last `52.3%`.

Five-fold game-grouped confirmation:

- model top-1 `49.62%`;
- repeat-last top-1 `57.41%`;
- 5 game wins, 1 tie, 12 losses.

High-confidence selective override also failed to improve the hybrid policy.
Decision: reject and do not embed model weights.

### Logistic completion hazard

A small game-disjoint logistic hazard preflight used 356 checkpoints from 25
games and only observable action-history features.

- holdout AUC `0.703`;
- level/action-count baseline AUC `0.795`.

Decision: reject; the extra feature model does not beat the simpler
level/action prior. It is not used to stop or RESET levels.

## Deliberately deferred

- Full Qwen attention/RoPE/input-head fine-tuning: the exact scored target is
  not locally executable on the 32 GiB vGPU, and the small surrogate ranker
  failed game-grouped top-1 selection.
- Symmetry/palette augmentation and decision-level TTA: action-consistent
  parity cannot be established from static preference pairs, and embedding an
  unvalidated transform would change click/control semantics.
- A full five-phase scheduler: prior scheduler simulations were neutral at the
  full horizon. Only bootstrap coverage and recovery guards are enabled here.
- An executable world-model planner: it would add a large new failure surface
  and requires verifier/replay evidence that this local round does not produce.
- Large-model LoRA/SFT/RL: the current dataset has successful-only optimal
  routes plus a small no-op set, not game-disjoint counterfactual recovery
  labels. The ranker and hazard gates failed first.

These are evidence-based deferrals, not claims that the mechanisms are
impossible. They should be revisited only after the corresponding data and
deployment gates pass.

## Verification

- Full local suite after the epistemic extension: `232/232` tests passed.
- The same `232/232` suite also passed in the isolated `kaggle` environment
  with Python `3.12.15` and NumPy `2.2.6`.
- Candidate and factorial validators now compile embedded modules and
  activation cells directly; both pass under Python 3.10 and 3.12.
- Static frontier readiness: all checks passed.
- Integration self-test: prediction gate, episodic ledger, playbook evidence
  validation, context-eviction recovery, prompt injection, first-action
  fallback, no-action-turn circuit breaker, and analysis-result preservation
  all passed.
- No training process, remote dev run, kernel push, or competition submission
  was started by this candidate build.

Artifacts:

- [Controller audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_FRONTIER_CONTROLLER_AUDIT.json)
- [Integration report](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_FRONTIER_INTEGRATION.json)
- [Readiness report](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_FRONTIER_CANDIDATE_READINESS.json)
- [Factorial readiness](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_FRONTIER_FACTORIAL_READINESS.json)
- [Factorial integration](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_FRONTIER_FACTORIAL_INTEGRATION.json)
- [Frontier graph timing](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_FRONTIER_GRAPH_PERFORMANCE.json)
- [Queue barrier policy audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_QUEUE_BARRIER_POLICY_AUDIT.json)
- [Exact-engine frontier explorer audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_FRONTIER_EXPLORER_AUDIT.json)
- [Skyfall frontier explorer audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_FRONTIER_EXPLORER_SKYFALL_AUDIT.json)
- [Matched dev request](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/DEV_REQUEST_FRONTIER.md)
- [Attention audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_ATTENTION_RANKER_AUDIT.json)
- [Hazard audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_HAZARD_MODEL_AUDIT.json)

## Promotion gate

Before any submission, a matched remote run must compare the frontier stack
against the frozen fork/retry control. Promotion still requires:

- at least `+1.0` paired mean RHAE;
- at least `+2` net completed levels;
- no level-1 coverage regression;
- no game losing two or more levels;
- game-cluster bootstrap lower bound above zero;
- zero timeout, schema, or artifact regressions.

Remote dev requires explicit user approval.
