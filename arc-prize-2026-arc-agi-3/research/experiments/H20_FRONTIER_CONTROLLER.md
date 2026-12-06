# H20: Frontier Evidence Controller

Recorded:

- UTC: `2026-10-25T04:55:45Z`
- UTC+8: `2026-10-25T12:55:45+08:00`
- Refreshed UTC: `2026-10-25T05:51:17Z`
- Refreshed UTC+8: `2026-10-25T13:51:17+08:00`

## Status

`local_ready_unmeasured`

Candidate:

`kaggle_kernels/candidate_duck_memory_fork_retry_frontier/`

Notebook SHA-256:

`1eed91a6ac87f537559c5974f10443283f57aa1ac13ed5227ef8cc83dcf24baf`

No remote dev, kernel push, or submission is authorized by this card.

## Control

The frozen control is:

`candidate_duck_memory_fork_retry_stack`

Treatment adds independent switches for:

- `ARC3_EPISODIC_MEMORY`;
- `ARC3_PREDICTION_GATE`;
- `ARC3_RUNTIME_POSTPROCESS`;
- `ARC3_IMMEDIATE_REPEAT_LATCH`;
- `ARC3_NOOP_REPEAT_GUARD`;
- `ARC3_REPEAT_STATE_GUARD`;
- `ARC3_FIRST_ACTION_GUARD`.

The model, serving stack, model checkpoints, scheduler, concurrency, and
existing fork/retry thresholds remain frozen.

## Hypothesis

H0: the frontier controller does not improve paired full-game RHAE.

H1: preserving exact evidence across context loss and cutting stale action
queues increases level completion and paired full-game RHAE.

Primary metric: paired mean full-game RHAE.

Secondary metrics:

- net completed levels;
- level-1 coverage;
- per-game win/tie/loss;
- playbook claims accepted/rejected;
- state/action lookup hit and conflict rates;
- matched-noop queue stops;
- no-op/HUD repeat blocks and overrides;
- first-action fallbacks;
- timeout, artifact, and schema failures.

## Local evidence

- 25 public pass-0 games, 3,720 actions:
  - repeat after unproductive effect: `85.4%` nonprogress;
  - different action after unproductive effect: `45.1%` nonprogress.
- Exact state/action:
  - repeated-key consistency `69.98%`;
  - observation-weighted consistency `86.08%`.
- Interior state plus action phase `% 8` raised observation consistency to
  `89.59%`; full-frame keys fell to `73.32%`, so lookup remains confidence-only.
- Batch barrier:
  - 193 candidate batches;
  - 1,085 actions after the first unproductive position;
  - 106 batches had later gameplay change;
  - 1 batch had later level completion.
  - immediate HUD-only was selected over immediate any because it reduced the
    post-trigger actions to 688 with zero observed later level-completion loss.
- Full test suite after the epistemic extension: `232/232`.
- Kaggle-compatible Python `3.12.15` / NumPy `2.2.6`: `232/232`.
- Embedded modules and activation cells compile under Python 3.10 and 3.12.
- Integration self-test: pass.
- Integration also verifies playbook survival after context eviction and
  two-turn analysis-only fallback.
- Frontier factorial matrix: `control/evidence/guards/full` all pass static
  and isolated installation checks.
- Frontier graph benchmark on 475 actions: 240 nodes, 474 edges, `0.87–0.99`
  seconds end-to-end including sandbox startup and an 8.0 MB payload.
- Autonomous frontier fallback was rejected on the exact `parametric_25`
  panel: 75 paired game-seed observations, net `-4` levels, score
  wins/ties/losses `12/48/15`. The graph remains advisory only.
- It also failed the Skyfall panel: 33 paired observations, net `-4` levels,
  score wins/ties/losses `3/25/5`.
- Stable continuation also failed both panels, with net `-7` levels on each.

## Remote experiment

Use a matched factorial rather than one monolithic treatment:

```text
A: fork/retry control
B: A + store/search/playbook
C: A + prediction queue + runtime guards
D: A + all frontier layers
```

Run four paired passes for screening and at least eight for a finalist.
All arms must use the same games, seeds, model revision, scheduler, and time
budget. Do not queue multiple arms unless the platform can distinguish and
account for them without consuming daily submissions.

## Promotion gate

Promote only if:

- paired mean RHAE gain is at least `+1.0`;
- net completed levels increase by at least `2`;
- no level-1 coverage regression;
- no game loses two or more levels;
- game-cluster paired bootstrap lower bound is above zero;
- zero timeout, first-action, artifact, or schema regressions.

## Kill rules

Reject or simplify if:

- the ledger is installed but playbook claims are mostly rejected;
- action queues repeatedly terminate on intended no-ops under `noop_only` or
  `any` barrier policies;
- first-action fallbacks are frequent outside the known stuck-tail cases;
- the treatment gains only through one game or one pass;
- prompt/tool overhead reduces completed levels;
- exact-state guards cause repeated model insistence or unproductive retries;
- a score gain is not reproduced in the second matched pass panel.
