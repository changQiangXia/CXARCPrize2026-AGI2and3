# ARC3 Goal-First Epistemic Matched Dev Request

Prepared UTC: `2026-10-25T06:34:00Z`

Status: prepared, not authorized, not pushed.

This request compares six otherwise matched private ARC3 kernel arms:

| Arm | Notebook |
|---|---|
| control | `kaggle_kernels/epistemic_factorial/control/candidate_duck_epistemic_arm_control.ipynb` |
| deterministic lean | `kaggle_kernels/epistemic_factorial/deterministic_lean/candidate_duck_epistemic_arm_deterministic_lean.ipynb` |
| role_goal | `kaggle_kernels/epistemic_factorial/role_goal/candidate_duck_epistemic_arm_role_goal.ipynb` |
| routing_supervisor | `kaggle_kernels/epistemic_factorial/routing_supervisor/candidate_duck_epistemic_arm_routing_supervisor.ipynb` |
| effect_model | `kaggle_kernels/epistemic_factorial/effect_model/candidate_duck_epistemic_arm_effect_model.ipynb` |
| full | `kaggle_kernels/epistemic_factorial/full/candidate_duck_epistemic_arm_full.ipynb` |

All arms retain the same model sources, serving stack, memory, early fork,
level-1 retry, evidence ledger, prediction gate, runtime guards, GPU shape,
game set, pass count, and time budget.

## Switches

Control:

```text
ARC3_EPISTEMIC_CONTROLLER=0
```

Role/goal arm:

```text
ARC3_EPISTEMIC_CONTROLLER=1
ARC3_EPISTEMIC_ROLES=1
ARC3_EPISTEMIC_GOALS=1
ARC3_EPISTEMIC_CANDIDATES=1
ARC3_EPISTEMIC_ROUTING=0
ARC3_EPISTEMIC_SUPERVISOR=0
ARC3_EPISTEMIC_WORLD_MODEL=0
ARC3_EPISTEMIC_EFFECT_MODEL=0
```

Routing/supervisor arm:

```text
ARC3_EPISTEMIC_CONTROLLER=1
ARC3_EPISTEMIC_ROLES=0
ARC3_EPISTEMIC_GOALS=0
ARC3_EPISTEMIC_CANDIDATES=0
ARC3_EPISTEMIC_ROUTING=1
ARC3_EPISTEMIC_SUPERVISOR=1
ARC3_EPISTEMIC_WORLD_MODEL=1
ARC3_EPISTEMIC_EFFECT_MODEL=0
```

Effect-models arm:

```text
ARC3_EPISTEMIC_CONTROLLER=1
ARC3_EPISTEMIC_ROLES=0
ARC3_EPISTEMIC_GOALS=0
ARC3_EPISTEMIC_CANDIDATES=0
ARC3_EPISTEMIC_ROUTING=0
ARC3_EPISTEMIC_SUPERVISOR=0
ARC3_EPISTEMIC_WORLD_MODEL=0
ARC3_EPISTEMIC_EFFECT_MODEL=1
ARC3_EPISTEMIC_CLICK_MODEL=1
```

Deterministic lean arm:

```text
ARC3_EPISTEMIC_CONTROLLER=1
ARC3_EPISTEMIC_ROLES=1
ARC3_EPISTEMIC_GOALS=1
ARC3_EPISTEMIC_ROUTING=1
ARC3_EPISTEMIC_SUPERVISOR=1
ARC3_EPISTEMIC_CANDIDATES=1
ARC3_EPISTEMIC_WORLD_MODEL=1
ARC3_EPISTEMIC_EFFECT_MODEL=0
ARC3_EPISTEMIC_CLICK_MODEL=0
```

Full enables all nine switches.

## Post-audit note

Updated UTC: `2026-10-25T06:20:00Z`.

The factorial remains locally valid, but subsequent audits give it a stricter
interpretation:

- scene-routed autonomous control/click fallback lost net levels;
- unified control/click ranking did not beat the deterministic heuristics;
- CNN and 2D-attention policies lost to repeat-last;
- dense and coarse click heatmaps failed;
- high-specificity tree vetoes and goal-aware component-click reranking lost
  complete-engine levels.

The `effect_model` arm is therefore a mechanism-isolation arm, not a predicted
winner. The `role_goal` and `routing_supervisor` arms are the more informative
deterministic-tool comparisons. The full arm must not be promoted merely
because it contains more mechanisms.

### Recommended minimal first comparison

If only one remote question is approved, compare these three arms first:

1. `control`;
2. `candidate_duck_memory_fork_retry_frontier_epistemic_lean`;
3. `full`.

The lean arm keeps all deterministic tools while defaulting both learned priors
off. It passed static validation and the deterministic-only integration check.
This isolates whether the evidence/tool surface helps and whether the learned
priors distract, without immediately spending separate `role_goal` and
`routing_supervisor` arms.

## Execution discipline

- No competition submission is part of this request.
- Do not push any arm until the user explicitly approves remote dev.
- Run one arm at a time; do not run parallel GPU kernels.
- Do not poll Kaggle more frequently than every 300 seconds.
- Record kernel version, start/end UTC, runtime, actions, score, and output
  directory for each arm.
- Preserve logs, all status JSON files, episodic stores/playbooks, and request
  artifacts.

## Required output validation

For control:

```bash
python3 -m src.validate_arc3_frontier_dev_output \
  /path/to/remote_output/<control-run> \
  --expected-games 10 \
  --minimum-actions 10 \
  --output /path/to/remote_output/<control-run>/frontier_dev_audit.json
```

For either treatment arm and full:

```bash
python3 -m src.validate_arc3_frontier_dev_output \
  /path/to/remote_output/<treatment-run> \
  --expected-games 10 \
  --minimum-actions 10 \
  --expect-epistemic \
  --output /path/to/remote_output/<treatment-run>/frontier_dev_audit.json
```

For the deterministic lean arm:

```bash
python3 -m src.validate_arc3_frontier_dev_output \
  /path/to/remote_output/<lean-run> \
  --expected-games 10 \
  --minimum-actions 10 \
  --expect-epistemic \
  --lean-epistemic \
  --output /path/to/remote_output/<lean-run>/frontier_dev_audit.json
```

The lean validator must show the nine deterministic tools and must reject the
run if `counterfactual_effect_scores` or `counterfactual_click_scores` appear.

The validator must show:

- frontier evidence/prediction/runtime installation;
- `hud_only` queue policy;
- complete epistemic tool registration;
- bounded object/action/effect retrieval registration;
- counterfactual immediate-effect safety scores registered;
- counterfactual click-target scores registered;
- real environment actions and non-empty per-game evidence stores;
- evidence-linked playbook integrity;
- no fatal log, CUDA OOM, disk-full, or unhandled exception pattern.

## Promotion comparison

Compare each treatment against control on the same games and passes:

- full-game RHAE;
- completed levels;
- level-1 coverage;
- per-game win/tie/loss;
- prediction action and barrier-stop rates;
- accepted/rejected playbook facts;
- lookup/route/tool activation frequency;
- counterfactual effect-score usage and candidate overrides;
- click-target score usage and click reranks;
- world-model verifier activation and mismatch rate;
- candidate overrides and their outcome;
- timeout and artifact failures.

Promotion gate remains:

- paired mean RHAE `+1.0` or better;
- net completed levels `+2` or better;
- no level-1 coverage loss;
- no game losing two or more levels;
- game-cluster paired bootstrap lower bound above zero;
- no timeout, artifact, schema, or tool-latency regression.

No directional score claim is valid before these matched runs exist.
