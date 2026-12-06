# ARC3 Frontier Matched Dev Request

Status: prepared, not authorized, not pushed.

This request compares four otherwise matched ARC3 kernel arms:

| Arm | Notebook |
|---|---|
| control | `kaggle_kernels/frontier_factorial/control/candidate_duck_frontier_arm_control.ipynb` |
| evidence | `kaggle_kernels/frontier_factorial/evidence/candidate_duck_frontier_arm_evidence.ipynb` |
| guards | `kaggle_kernels/frontier_factorial/guards/candidate_duck_frontier_arm_guards.ipynb` |
| full | `kaggle_kernels/frontier_factorial/full/candidate_duck_frontier_arm_full.ipynb` |

All arms use the same model sources, serving stack, memory layer, early fork,
level-1 retry, operator heuristics, GPU shape, and competition source.

## Switches

Control:

```text
ARC3_HYPOTHESIS_PROBE=1
ARC3_HP_EARLY_FORK=1
ARC3_HP_LEVEL1_RETRY=1
ARC3_PREDICTION_GATE=0
ARC3_EPISODIC_MEMORY=0
ARC3_RUNTIME_POSTPROCESS=0
ARC3_NOOP_REPEAT_GUARD=0
ARC3_REPEAT_STATE_GUARD=0
```

Evidence arm adds:

```text
ARC3_EPISODIC_MEMORY=1
```

Guards arm adds:

```text
ARC3_PREDICTION_GATE=1
ARC3_RUNTIME_POSTPROCESS=1
ARC3_IMMEDIATE_REPEAT_LATCH=1
ARC3_FIRST_ACTION_GUARD=1
ARC3_MAX_NO_ACTION_TURNS=2
ARC3_NOOP_REPEAT_GUARD=1
ARC3_REPEAT_STATE_GUARD=1
ARC3_QUEUE_BARRIER_POLICY=hud_only
```

Full enables both groups.

## Execution discipline

- No competition submission is part of this request.
- No arm should be pushed until the user explicitly approves remote dev.
- Run one arm at a time; do not launch parallel GPU kernels.
- Do not poll Kaggle more frequently than every 300 seconds.
- Record kernel version, start/end UTC, runtime, and output directory.
- Preserve logs, status JSON, episodic store, playbook, and request artifacts.

## Required output validation

For every downloaded run:

```bash
python3 -m src.validate_arc3_frontier_dev_output \
  /path/to/remote_output/<run> \
  --expected-games 10 \
  --minimum-actions 10 \
  --output /path/to/remote_output/<run>/frontier_dev_audit.json
```

The validator checks:

- prediction gate, episodic controller, and runtime postprocess installed;
- startup self-test passed;
- queue policy is `hud_only`;
- real environment actions exist;
- every game has a non-empty evidence store and metric file;
- verified playbook claims point to real transition IDs;
- fatal traceback, CUDA OOM, disk-full, and unhandled-exception patterns are
  absent.

## Promotion comparison

At minimum, inspect:

- full-game RHAE;
- completed levels;
- level-1 coverage;
- per-game win/tie/loss versus control;
- prediction action and barrier-stop rates;
- accepted/rejected playbook facts;
- evidence-store transition counts;
- no-action fallbacks;
- timeout and artifact failures.

The existing promotion gate remains unchanged: paired mean RHAE `+1.0`, net
completed levels `+2`, no level-1 coverage loss, no game losing two or more
levels, and a game-cluster bootstrap lower bound above zero.
