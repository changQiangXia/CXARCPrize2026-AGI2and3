# ARC3 Top3 Action-Prior Dev Request

Status: local-ready; remote request not authorized.

## Question

Does a compact all-history top3 control candidate prior improve completed levels
or RHAE relative to the same solved-memory content without the prior?

## Matched arms

Shared notebook:

`kaggle_kernels/candidate_duck_memory_top3prior_fork_retry_frontier_epistemic_lean/`

- control: `ARC3_SLM_ACTION_PRIOR=0`
- treatment: `ARC3_SLM_ACTION_PRIOR=1`
- treatment limit: `ARC3_SLM_ACTION_PRIOR_LIMIT=3`
- treatment support gate: `ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS=30`

All model sources, serving, switches, memory caps, games, passes, scheduler, and
time budget must match.

## Required telemetry

- complete solved-memory block sizes;
- number of prior lines injected;
- candidate actions shown;
- completed levels and full-game RHAE;
- actions and tokens per completed level;
- whether the selected action is in the shown top3;
- raw-tail and prior-line adoption in successful turns;
- timeout, first-action, and artifact regressions.

## Local evidence boundary

On 95 control-leading transitions from 25 verified public routes:

- all-history top1 route match was `40.0%`;
- all-history top3 route recall was `80.0%`;
- random control match was `23.9%`.

This supports a candidate set only. It does not establish hidden-score gain.
With a 30-control support gate, all-history top3 recall is `81.7%` over 71
control-leading transitions and 16 games; unsupported early levels receive no
prior line.

## Promotion and kill

Promotion requires:

- paired mean RHAE improvement of at least `+1.0`;
- completed-level gains are supporting evidence and cannot bypass the score
  gate;
- no game losing two or more levels;
- no level-1 coverage regression;
- no timeout or artifact regression.

Early kill:

- the prior is absent from rendered memory;
- the model frequently treats the prior as a hard command and ignores scene
  evidence;
- the prior increases completed-action cost without improving completion;
- gains depend on one game or one pass.

Do not push, run, or submit without explicit approval.
