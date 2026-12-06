# ARC-AGI-3 Goal-First Epistemic Frontier

Recorded:

- UTC: `2026-10-25T05:51:17Z`
- UTC+8: `2026-10-25T13:51:17+08:00`

This document records the second implementation wave derived from the seven
ARC-AGI-3 discussion documents dated 2026-10-25. It does not authorize a Kaggle
kernel push, remote dev run, competition submission, polling loop, or
foundation-model training. The only training performed here is the small local
Logistic immediate-effect safety prior described below.

## Decision

The mechanism-complete reference candidate is:

`kaggle_kernels/candidate_duck_memory_fork_retry_frontier_epistemic/`

After the continuation audit, the recommended next remote arm is the
risk-reduced deterministic variant:

`kaggle_kernels/candidate_duck_memory_fork_retry_frontier_epistemic_lean/`

It keeps roles/goals/routing/candidates/supervisor/world-model verification and
defaults the learned effect/click priors off. Neither arm has a remote score.

It preserves the rebuilt frontier controller and adds observable, advisory
tools for:

- functional object roles inferred from exact component-relative motion;
- competing goal hypotheses linked to real transition IDs;
- exact-to-coarse action-effect lookup and deterministic scene routing;
- bounded object-signature inverted retrieval over observable history;
- bounded candidate generation over currently legal actions;
- an advisory five-phase supervisor;
- validation of model-authored transition functions against complete observed
  history before simulator-guided planning is allowed.
- a tiny immediate-effect safety prior trained on real official-public
  counterfactual actions.
- a compact component-target click scorer trained on real official-public
  one-step click counterfactuals.

The scored Qwen/Franzen serving stack remains frozen. No local or remote score
exists for this candidate, so it is not claimed to exceed the `30.23` memory-v3
submission.

Candidate artifact hashes:

| Artifact | SHA-256 |
|---|---|
| Candidate notebook | `fb44fd6afeec795ad72452c9bb3ecce256f88d5e0be59e4dbc20da5445d96473` |
| Candidate manifest | `ff9d237ff21fec10c9bb5e9306b54b23740c80b08384b65793fd94568bd0f79f` |
| Epistemic module | `0b831049a5efd701f117b20f99893d2c5e9896799ae22ffe2fa154ae43d42b77` |
| Counterfactual effect model | `10d749cab9e82fafd27fc1720270d5c5ebb1e9da55c39f0532870acaab305040` |
| Click effect model | `bd39ca3b6ec8867dfec2f13bdcc395bab22f00e44a5f5b70d6d533b2eb7d9ea9` |

## Why these mechanisms

The seven plans converge on a common priority:

1. improve goal inference before building a simulator;
2. make candidate generation evidence-backed and small;
3. treat tables as support evidence rather than truth;
4. let deterministic code verify claims, predictions, and replays;
5. keep learned rankers and intervention triggers behind outcome gates.

The existing frontier candidate already supplied lossless history, evidence
IDs, a playbook, prediction-checked queues, runtime guards, and a frontier
graph. This wave fills the remaining goal-first, role, routing, supervision,
and world-model verification gaps.

## Coverage of the seven plans

| Plan | Attempted in this campaign | Current decision |
|---|---|---|
| model architecture | object/relation Logistic and ExtraTrees; existing tiny 2D-attention residual rechecked | reject learned next-action override; keep residual architecture hypotheses deferred |
| machine learning | real control and click counterfactual labels, game-disjoint Logistic/ExtraTrees, prior hazard evidence | keep only immediate-effect and click-target priors; reject autonomous policies |
| attention | prior axial 2D candidate cross-attention plus object-relative scene evidence | reject standalone attention policy; retain deterministic role/route tools |
| data | prior preference/no-op dataset, game split, provenance and no-leak geometry, retrieval over real histories | keep evidence data; defer unverified transforms/TTA and large synthetic pretraining |
| post-processing | first-action guard, prediction queue, no-op/HUD latch, hierarchical lookup, phase supervisor | keep all reversible guards; no autonomous reset/stop |
| routing/retrieval | deterministic scene route, K4-to-K-1 backoff, object/action/effect inverted retrieval, candidate generation | keep as advisory tools; no autonomous frontier or role fallback |
| frontier research | lossless evidence, evidence-linked goals, functional roles, world-model replay gate, supervisor | keep; test through matched arms before any promotion |

## Implemented controller

### Functional role hypotheses

`object_roles(window=32)` extracts non-background components and checks exact
same-shape translations against directional actions. It reports:

- controlled-entity candidate;
- movable-object candidate;
- target/interactive candidate;
- HUD/border candidate;
- obstacle/background candidate.

Appearance alone never establishes a role. The result includes movement
support, object-relative coordinates, confidence, and evidence IDs.

### Competing goal hypotheses

`goal_hypotheses(window=32)` combines the recent action-effect profile with the
role table. It can propose navigation, click/interaction, stateful
INTERACT/SPACE, and initial discovery hypotheses. The prompt requires retaining
an alternative while uncertainty is high and choosing a probe that separates
the leading hypotheses.

Hypotheses are explicitly not verified goals until linked to real evidence or
PLAYBOOK entries.

### Hierarchical routing and lookup

`hierarchical_lookup(action, phase_mod=8)` evaluates:

```text
K4 full frame + border/HUD phase + action
K3 interior frame + phase + action
K2 interior frame + action
K1 object signature + action
K0 recent effect + action
K-1 action only
```

Each level exposes support, required support, effect distribution, observed
effectiveness, and evidence IDs. `route_table()` provides deterministic
control/click/global/HUD/no-op/uniform route priors and retains a uniform
fallback. No route or lookup result can execute an action.

`retrieve_similar_objects(...)` provides a bounded inverted lookup by color,
area, action, and effect. Results carry object signatures, effect counts, and
real evidence IDs, but no historical action is replayed automatically.

### Candidate generation

`candidate_actions(limit=2-8)` combines legal controls with role-ranked click
targets and forecasts from the hierarchical lookup. It returns a bounded
candidate set for the scored model to reason over; it never executes a
candidate.

### Advisory supervisor

`supervisor_status(window=16)` reports `BOOTSTRAP`, `EXPLORE`, `EXPLOIT`,
`RECOVER`, or `FINALIZE`, together with repeat streak, action diversity,
effective/no-op/HUD rates, frontier status, and remaining time when available.
The supervisor cannot stop or reset a level.

### World-model replay gate

`validate_world_model(model_fn)` lets the model author a small observable
transition function and test it against every supported historical transition.
It compares effect, changed bbox, level completion, and gameplay-change fields.
Simulator-guided planning is allowed only after at least four supported
observations replay exactly. A mismatch is returned as a counterexample.

### Counterfactual effect safety prior

The official-public dataset contains 2,259 really executed controls from 646
checkpoints with zero probe errors. A game-disjoint-tested Logistic model
predicts immediate gameplay change with grouped AUC `0.7488`, balanced accuracy
`0.6680`, and accuracy `0.6901`; the action-only baseline reaches AUC `0.4892`,
balanced accuracy `0.5256`, and accuracy `0.4816`.

`counterfactual_effect_scores()` exposes this model as a 0.46-second advisory
query. It is explicitly goal-agnostic. Both highest-probability and
random-plus-veto policies failed complete-game evaluation, so no autonomous
effect-model policy is enabled.

### Click-target safety prior

The click counterfactual dataset contains 4,269 really executed clicks over 439
checkpoints in 18 click-visible games, with zero probe errors. Effects are
`1,163` gameplay changes, `1,299` HUD-only changes, `1,791` no-ops, and `16`
level completions.

A compact 64-tree ExtraTrees scorer reaches game-grouped binary AUC `0.6776`,
balanced accuracy `0.6262`, and top-1 effective-click rate `34.85%`; random
selection reaches `27.05%` and largest-component selection `24.83%`.

`counterfactual_click_scores()` exposes the scorer as a 0.47-second advisory
query. A standalone click-reranking policy still lost net levels on both
evaluation panels, so only the model-facing target prior is retained.

## Evidence

### Observable signal audit

Audit over all 25 public pass-0 streams and 3,720 actions:

| Signal | Result |
|---|---:|
| Directional actions with exact same-shape translation evidence | `2,164 / 2,276 = 95.08%` |
| Selected hierarchical lookup coverage | `2,652 / 3,720 = 71.29%` |
| Selected lookup next-effect accuracy | `84.65%` |
| Selected lookup effective/invalid accuracy | `90.50%` |
| Action-only next-effect accuracy | `73.90%` |
| Action-only effective/invalid accuracy | `77.48%` |

Lookup-family coverage and accuracy:

| Family | Coverage | Effect accuracy | Effective accuracy |
|---|---:|---:|---:|
| K4 full + phase + action | `0.48%` | `100.00%` | `100.00%` |
| K3 interior + phase + action | `9.73%` | `83.15%` | `99.72%` |
| K2 interior + action | `34.03%` | `79.94%` | `92.02%` |
| K1 object signature + action | `23.55%` | `79.79%` | `84.82%` |
| K0 recent effect + action | `62.39%` | `79.79%` | `82.77%` |

The selected backoff improves next-effect prediction over the action-only
baseline, but K3's near-perfect binary accuracy is majority-class sensitive.
The tool therefore exposes full effect distributions and never promotes one
lookup to a permanent rule.

The deterministic scene route audit covered:

- control/object-relative: `345` windows;
- HUD-suppressed gameplay: `49`;
- exact-state/action backoff: `13`;
- uniform exploration: `20`.

No click-dominant or global-transform window crossed the sampling threshold in
this pass-0 panel.

### Sandbox latency

Benchmark on the longest public pass-0 trace:

- 475 actions;
- 8,023,336-byte sandbox payload;
- 30-second tool limit.

| Tool | End-to-end seconds |
|---|---:|
| `object_roles` | `0.85` |
| `route_table` | `0.45` |
| `retrieve_similar_objects` | `3.39` |
| `goal_hypotheses` | `1.59` |
| `hierarchical_lookup` | `2.12` |
| `forecast_effect` | `2.09` |
| `counterfactual_effect_scores` | `0.46` |
| `counterfactual_click_scores` | `0.47` |
| `candidate_actions` | `5.37` |
| `supervisor_status` | `0.93` |
| `validate_world_model` with unsupported trivial model | `0.82` |

All helpers fit the existing 30-second sandbox limit with substantial headroom.

## Negative results

### Object/relation traditional-ML ranker

A game-disjoint control ranker used action, recent/repeat/opposite frequency,
component geometry, relative target alignment, and level without game ID or
absolute public-route coordinates.

- L2 Logistic top-1: `15.22%`;
- ExtraTrees top-1: `19.50%`;
- repeat-last top-1: `59.96%`;
- both models lost `17` games and tied `1`.

Decision: reject. It is not embedded.

### Autonomous role-navigation fallback

A deterministic controlled-object-to-target policy was tested without game
source reasoning:

- parametric 25 games, three seeds, 300 actions:
  - net `-13` levels versus random;
  - score wins/ties/losses `7/51/17`;
  - mean score delta `-0.399`;
- Skyfall 11 games, three seeds:
  - net `+1` level;
  - score wins/ties/losses `6/25/2`;
  - mean score delta `+0.015`.

Decision: reject as an autonomous fallback. The weak Skyfall signal does not
outweigh the clear parametric regression. The role table remains a model-facing
evidence tool only.

### Learned and attention models

The prior frontier experiment already rejected:

- pairwise control ranker: `60.9%` versus repeat-last `70.6%`;
- click ranker: `15.4%` top-1 versus fixed fallback `32.0%`;
- tiny 2D-attention residual ranker: game-grouped top-1 `49.62%` versus
  repeat-last `57.41%`;
- logistic hazard: holdout AUC `0.703` versus level/action baseline `0.795`.

This wave does not re-embed those models.

### Counterfactual effect policy

Real counterfactual labels produced a useful immediate-effect model, but
standalone use still failed:

- highest-probability policy on parametric-25: net `-6` levels, score
  wins/ties/losses `10/50/15`;
- highest-probability policy on Skyfall: net `-1` level, `5/25/3`;
- random-plus-veto policy on parametric-25: net `-4` levels, `7/57/11`;
- random-plus-veto policy on Skyfall: net `+3` levels, `5/24/4`.

Decision: retain only the advisory immediate-effect scores and reject both
autonomous policies.

### Click-target policy

The component-target scorer improved same-state target selection but still
failed complete-game evaluation:

- parametric-25: net `-5` levels, score wins/ties/losses `8/58/9`;
- Skyfall: net `0` levels, score wins/ties/losses `6/25/2`.

Decision: keep `counterfactual_click_scores()` only as a goal-agnostic
candidate target prior; no autonomous click reranker is enabled.

### Data and training gates not crossed

The following directions were explicitly checked but not promoted:

- rotation/mirror/palette augmentation and decision-level TTA were not used
  because the required transformed-action and click-coordinate parity has not
  been verified in the exact engine;
- `parametric_25` and Skyfall remain evaluation-only, so no training corpus was
  derived from them;
- the new datasets have 2,259 control and 4,269 click counterfactual labels, but
  recovery and intervention coverage remains incomplete;
- the exact scored 27B serving checkpoint is not locally deployable in the
  32 GiB vGPU, so input/output-head or LoRA adaptation has no exact local
  serve/merge path;
- a learned scene router was not added after the simpler game-disjoint
  Logistic/ExtraTrees rankers failed the same next-action gate.

These are hard data/deployment gates, not claims that the mechanisms can never
work.

## Matched local arms

Six private arms are generated under:

`kaggle_kernels/epistemic_factorial/`

| Arm | Roles/goals/candidates | Lookup/route/supervisor/world model | Effect/click priors |
|---|---|---|---|
| `control` | off | off | off |
| `role_goal` | on | off | off |
| `routing_supervisor` | off | on | off |
| `effect_model` | off | off | both on |
| `full` | on | on | on |
| `deterministic_lean` | on | on | both off |

All arms retain the identical frozen model, serving stack, memory, fork, retry,
evidence store, prediction queue, and runtime guards.

Notebook hashes:

| Arm | SHA-256 |
|---|---|
| control | `13408b349ecc8292d72f4eb513d75f4b3353735729a5c4ee19df9b56372d5778` |
| role_goal | `fd0aa6870f7a97d4368920b7efaea93a8978402b75c65c3f53aaff639ee4c6dd` |
| routing_supervisor | `48d519a3d0f44d5f05576ffc2a57d85127389a9f8aee2154baeceb10ed4de041` |
| effect_model | `dbd95c517bed00988d89a1aa20661a8e7dcda2895f23dc571a2432734d09a541` |
| full | `b5b38831a427cf6c89f510e411372c8335418934885d02df630be2bf3567f86f` |
| deterministic_lean | `f8f7657d6636f0c95b1af69d5a27439b7750d91843f1cbfcf73a140302e6fa12` |

## Verification

- Full local suite: `232/232` in base Python.
- Same suite: `232/232` in the isolated `kaggle` environment.
- Candidate and factorial static validators: pass in both Python environments.
- Isolated install/sandbox integration: pass.
- Factorial switch matrix: all six arms agree with their declared switches.
- All new tools are read-only; no helper can execute an action or reset.
- Only the local 2,259-record Logistic safety-prior fit was run; no GPU,
  foundation-model training, kernel push, remote dev, poll, or submission was
  started.

Artifacts:

- [Observable signal audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_EPISTEMIC_SIGNAL_AUDIT.json)
- [Tool performance](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_EPISTEMIC_PERFORMANCE.json)
- [Object ranker audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_OBJECT_RANKER_AUDIT.json)
- [Counterfactual dataset](/root/autodl-tmp/arc-prize-2026-arc-agi-3/datasets/arc3_public_counterfactual_v1/README.md)
- [Counterfactual effect model](/root/autodl-tmp/arc-prize-2026-arc-agi-3/models/arc3_counterfactual_effect_logistic_v1.json)
- [Counterfactual effect audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_COUNTERFACTUAL_EFFECT_MODEL_AUDIT.json)
- [Counterfactual experiment summary](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_COUNTERFACTUAL_EFFECT_DATA_20261025.md)
- [Click counterfactual dataset](/root/autodl-tmp/arc-prize-2026-arc-agi-3/datasets/arc3_public_click_counterfactual_v1/README.md)
- [Click effect model](/root/autodl-tmp/arc-prize-2026-arc-agi-3/models/arc3_click_effect_extratrees_v1.json)
- [Click experiment summary](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_PUBLIC_CLICK_COUNTERFACTUAL_20261025.md)
- [Parametric role-policy audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_ROLE_EXPLORER_AUDIT.json)
- [Skyfall role-policy audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_ROLE_EXPLORER_SKYFALL_AUDIT.json)
- [Candidate readiness](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_EPISTEMIC_CANDIDATE_READINESS.json)
- [Factorial readiness](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_EPISTEMIC_FACTORIAL_READINESS.json)
- [Integration report](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_EPISTEMIC_INTEGRATION.json)
- [Factorial integration](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_EPISTEMIC_FACTORIAL_INTEGRATION.json)
- [Prepared dev request](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/DEV_REQUEST_EPISTEMIC.md)

## Post-audit continuation

Updated:

- UTC: `2026-10-25T06:33:00Z`
- UTC+8: `2026-10-25T14:33:00+08:00`

The seven-plan bundle was audited further through matched candidate rankings
and exact-engine policies. None of the new complete-game policies passed the
promotion gate, so the candidate artifact remains unchanged:

| Experiment | Result | Decision |
|---|---|---|
| scene-routed control/click fallback | parametric 120: net `-4` levels, mean RHAE `-0.1944`, W/T/L `3/16/6` | reject |
| honest unified control/click ranker | grouped Logistic `+0.0177`; trees negative or neutral | reject |
| CNN/repeat, 2D attention, D4-augmented attention | best CV delta `-0.0247` versus repeat-last | reject |
| 64x64 exact click heatmap | exact top-1 `0.0000`, within-distance-2 `0.0165` | reject |
| 16x16 coarse click heatmap | exact top-1 `0.0000`, within-distance-2 `0.0055` | reject |
| high-specificity tree control veto | 1.99% grouped coverage but two-game-only support; guarded policy net `-3` levels | reject |
| goal-aware component-click model | grouped top-1 `0.2353` vs `0.1176`, but fixed split reversed; policy net `-5` levels | reject |
| expanded region click pool | unranked within-distance-2 recall `91.21%`, but effect-model top5 fell to `19.23%` | reject point ranker |
| exact public-route state oracle | `985/985` public checkpoints correct, zero wrong, two ambiguous hashes excluded | development oracle only |
| Form-D1 scheduler | matched fresh-first 110-profile simulation: 6h `-2.91`, 9h `+0.083` projected levels | reject |

The click audit produced the most actionable new evidence:

- only `32/182 = 17.58%` of route clicks are exact non-border component
  centers;
- `67/182` are on interior background and `23/182` are border-related;
- moving a verified click by one positive row/column still reached the exact
  route-next state in `88.95%/89.50%` of valid probes;
- movement by two positive row/column remained exact in
  `75.28%/81.25%`;
- movement by four dropped to `11.58%` across four cardinal directions.

This shifts the next click hypothesis from pointwise scoring to small
region/candidate generation, followed by goal-conditioned region selection.
No learned replacement policy from this wave is embedded.

The lean arm is the exception: it removes two learned priors from the default
tool set rather than embedding a new replacement. It is
`local_ready_unmeasured` and is the recommended first comparison. Details:
[deterministic epistemic lean](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_EPISTEMIC_LEAN_CANDIDATE_20261025.md).
The lean default reduces the tool list from 11 to 9 and the rendered epistemic
prompt from 2,437 to 1,991 characters.

Verification after the continuation:

- base Python full suite: `261/261` pass;
- isolated Kaggle Python full suite: `261/261` pass;
- candidate and six-arm factorial validators: pass;
- no kernel push, remote dev, submission, polling loop, or parallel training.

Additional artifacts:

- [H21 unified candidate ranker](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/experiments/H21_UNIFIED_CANDIDATE_RANKER.md)
- [H22 residual 2D control policy](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/experiments/H22_RESIDUAL_2D_CONTROL_POLICY.md)
- [H23 full-board click heatmap](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/experiments/H23_FULL_BOARD_CLICK_HEATMAP.md)
- [H24 high-specificity effect veto](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/experiments/H24_HIGH_SPECIFICITY_EFFECT_VETO.md)
- [H25 goal-aware route click](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/experiments/H25_GOAL_AWARE_ROUTE_CLICK.md)
- [Click tolerance and candidate generation](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_CLICK_TOLERANCE_AND_CANDIDATE_GENERATION_20261025.md)
- [H27 region click candidates](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/experiments/H27_REGION_CLICK_CANDIDATES.md)
- [H28 public route state lookup](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/experiments/H28_PUBLIC_ROUTE_STATE_LOOKUP.md)
- [H29 Form-D1 scheduler](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/experiments/H29_FORM_D1_SCHEDULER.md)
- [Seven-plan coverage audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_SEVEN_PLAN_COVERAGE_AUDIT.md)
- [Public route oracle boundary](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_PUBLIC_ROUTE_ORACLE_20261025.md)
- [Improvement tracker](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_IMPROVEMENT_TRACKER.json)

## Promotion gate

No remote action may occur without explicit user approval. If approved, run the
matched arms serially on identical public-game passes. Promotion requires:

- at least `+1.0` paired mean RHAE versus the frontier control;
- at least `+2` net completed levels;
- game-cluster bootstrap lower bound above zero;
- no game losing two or more levels;
- no level-1 coverage or artifact regression;
- no timeout increase attributable to new tool calls.

Until such a result exists, the epistemic candidate is a stronger local
controller by mechanism coverage and audited signal quality, not by proven
Kaggle score.
