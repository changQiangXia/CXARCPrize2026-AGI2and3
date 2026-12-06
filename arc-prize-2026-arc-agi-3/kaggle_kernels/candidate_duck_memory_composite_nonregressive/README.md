# ARC3 Nonregressive Memory Composite

This candidate is derived from `ARC3 Score-First Deterministic Composite` and
defaults to a risk-reduced `safe` profile.

## Profiles

`safe` is the default:

- solved-level memory;
- top3 control candidate prior ranked by a Jeffreys-Beta success UCB over the
  latest 30 actions per completed level, while retaining the original
  frequency-based Dirichlet posterior-mass gate of `0.8`;
- staged one-shot level-1 retry: evaluate `noop_hud20` once at the first
  deployable turn boundary at or after action 120, retry early when it is at
  least `0.25`, otherwise fall back to the first boundary at or after 170;
- episodic evidence and playbook;
- reversible runtime postprocess;
- phase-aware no-op/HUD failure memory requiring at least two failures and a
  Jeffreys posterior success probability no greater than `0.2`.
- risk-controlled abstention for optional helper tools.
- rolling latency-drift abstention before hard optional-tool timeouts.

The safe profile disables:

- level-1 early fork;
- mandatory prediction grammar;
- epistemic controller and its tools;
- goal-predicate verifier;
- learned effect/click policies;
- recovery hints.

`ARC3_COMPOSITE_PROFILE=full` reproduces the aggressive composite.

`ARC3_COMPOSITE_PROFILE=merged` keeps the safe controls while adding early
fork, prediction checks, deterministic epistemic tools, and the goal verifier.
The separately built merged kernel defaults to this profile.

`ARC3_COMPOSITE_PROFILE=v3` disables all optional layers and retains
solved-level memory for a same-notebook control.

## Fail-open behavior

Hypothesis-probe, frontier component, epistemic-controller, and
goal-predicate activation failures are recorded and ignored. The remaining
memory-v3-compatible path continues.

After all optional hooks are installed, a runtime circuit breaker captures the
memory-v3 method set. An uncaught exception from `analyze` or an optional
prompt/history/normalization/context-trim hook restores that method set,
disables optional flags, records the failure, and continues. Intentional
`ProbeConstraintError` contracts still propagate and are not swallowed.

Activation profiles and status are written to:

`/kaggle/working/composite_profile_status.json`
`/kaggle/working/composite_circuit_breaker_status.json`
`/kaggle/working/tool_risk_control_status.json`

Concurrent runtime/episodic JSON updates use per-path locks and unique
temporary files. Runtime status persistence is telemetry-only; an I/O failure
is logged without interrupting the action path.

## Validation

- static and fail-open activation validator: pass;
- notebook: `620732` bytes, below Kaggle's `1 MB` source limit;
- base Python suite: `452/452`;
- isolated Kaggle Python suite: `452/452`;
- no local panel run or remote score exists;
- non-inferiority vs v3 has not been established.

## Non-inferiority plan

`research/experiments/plans/composite_nonregression_8p.json`

The gate requires at least eight paired passes, valid records on the same
panel, no level-1 coverage regression, no game losing two levels, and a paired
RHAE confidence lower bound no worse than `-0.5`.

Static readiness is not score non-inferiority.

## Success-UCB prior

On the observed action-tail slices, the success UCB produced no top3 or
effective-hit regression in any of the three traced datasets. On the
memory-on v6 trace, the 30-action-per-level window changed the gated top3 hits
from `10` to `11` with one paired-game win, zero losses, and nine ties.

The injection eligibility gate is still computed from the frequency-ranked
top3, so this change does not increase the observed injection count. The
paired bootstrap lower bound remains `0.000`; this is directional trace
evidence, not hidden-score proof. Audit:

- `research/ARC3_TOP3_SUCCESS_UCB_AUDIT.json`
- `research/ARC3_TOP3_SUCCESS_UCB_AUDIT.md`

A posterior-dominance fallback gate was tested and rejected: it reduced
behavior-changing candidate sets, but lost one top3 hit in the memory-on
15-action robustness slice. The current UCB ranker remains enabled.

## Staged retry

The safe profile evaluates the latest 20 observable action effects exactly
once at the first model-turn boundary at or after action 120. If at least 25%
are `noop` or `border_only`, it enters the existing one-shot `RESET`
checkpoint early; otherwise it retains the fallback at the first boundary at
or after action 170. Missing history, malformed configuration, or
insufficient evidence cannot trigger the early branch.

On the public 25-game, 20-pass first-level proxy:

- pure 170: mean delta `+0.0750`, W/L/T `14/0/11`;
- staged 120/170: mean delta `+0.1530`, W/L/T `16/0/9`;
- gain over pure 170: `+0.0781`;
- game-cluster bootstrap lower bound: `+0.0659`;
- leave-one-game-out selected threshold `0.25` in 24 folds and the adjacent
  `0.30` threshold once, with zero held-out game losses;
- two late-success exposures are retained as the explicit risk cost.

A follow-up `unique_state20 <= 0.45` veto removed both late-success exposures,
but reduced gain over pure 170 to `+0.0409`, below the preregistered `+0.05`
MDE. It was rejected and is not enabled.

Audit:

- `research/ARC3_STAGED_RETRY_AUDIT.json`
- `research/ARC3_STAGED_RETRY_AUDIT.md`
