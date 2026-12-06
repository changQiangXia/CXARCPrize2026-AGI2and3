# ARC3 Nonregressive Math Roadmap

Recorded: `2026-10-25T12:23:07Z`

This document records mathematical directions for improving
`ARC3 Nonregressive Memory Composite` without weakening its current
safety-first structure.

## Priority 0: frequency-gated success UCB

Keep the existing frequency-based top3 eligibility gate, but rank the emitted
control candidates by a success-rate upper confidence bound:

```text
score(action) = JeffreysBetaPosteriorMean(action)
              + 0.5 * JeffreysBetaPosteriorSD(action)
```

The effect labels come only from within-game frame diffs. The evidence window
is the latest 30 action/effect pairs per completed level, matching the
existing solved-memory tail rather than silently widening the prompt or
evidence scope.

Status: implemented in the safe profile. `full` retains the historical
frequency ranker and `v3` keeps the prior disabled. The observed audit across
public Tufa, memory-off, and memory-on uses the actual 30-action tail:

- no top3 or effective-hit regression in any dataset/tail slice;
- memory-on gated hits improve `10 -> 11`;
- public and memory-off are unchanged;
- one paired game wins, none lose, and the other nine tie, so the paired
  bootstrap lower bound remains `0.000`.

This is directional trace evidence, not model adoption or hidden-score proof.
Audit: `research/ARC3_TOP3_SUCCESS_UCB_AUDIT.md`.

A posterior-dominance fallback gate was rejected because it lost one top3 hit
in the memory-on 15-action robustness slice, despite reducing behavior changes.
See `research/experiments/H2G_TOP3_POSTERIOR_DOMINANCE.md`.

## Priority 0.5: maximin staged stopping

Treat the one-shot level-1 retry as a two-stage stopping problem rather than a
single global threshold:

```text
early_policy =
  noop_hud20 >= 0.25 at first turn boundary >= action 120
  ? retry at 120
  : retry at 170
```

The policy family was preregistered and selected by maximin game delta, then
checked by leave-one-game-out at deployable turn boundaries. Threshold `0.25`
was selected in 24 folds and the adjacent `0.30` threshold once. Against pure
170, the proxy gain is `+0.0781`, W/L/T is `16/0/9`, and the game-cluster
bootstrap lower bound is `+0.0659`. The policy requires the full 20-effect
window and otherwise falls back to 170.

Status: implemented in the safe profile with a single checkpoint evaluation
and one-shot reset semantics. The two observed late-success exposures remain
an explicit risk cost. Audit:
`research/ARC3_STAGED_RETRY_AUDIT.md`.

A targeted `unique_state20 <= 0.45` veto removed both late-success exposures
but reduced gain over pure 170 to `+0.0409`, below the preregistered `+0.05`
MDE. It remains disabled; see
`research/experiments/H2F_STAGED_RETRY_STATE_VETO.md`.

## Priority 1: posterior-gated top3 prior

Replace the current hard-count eligibility with a conservative posterior gate:

- use a Dirichlet/Beta-smoothed posterior over observed control operators;
- require a minimum posterior mass for the top three candidates;
- suppress the prior when the posterior is diffuse;
- calibrate the threshold on game-disjoint public traces only.

The target is not higher recall alone. The target is to preserve top3 recall
while reducing unsupported prompt injections on ambiguous games.

Status: implemented in the safe profile with
`Dirichlet(alpha=0.5)` and a `0.8` posterior-mass threshold. The audit is
`research/ARC3_TOP3_POSTERIOR_GATE_AUDIT.md`.

## Priority 2: Beta-Bernoulli failure guard

For a phase-failure key, track repeated failure and later-success evidence:

- model success probability with a Beta posterior;
- require a minimum failure support and a conservative posterior upper bound;
- retain the existing immediate override;
- remove an entry immediately after a contradicting success.

This should reduce false blockers compared with a single-observation veto.

Status: implemented in the safe profile with Jeffreys Beta(0.5, 0.5),
minimum support `2`, and maximum posterior success probability `0.2`. The
audit is `research/ARC3_PHASE_BETA_GATE_AUDIT.md`.

## Priority 3: optimal retry threshold

Treat the level-1 retry as an optimal-stopping problem:

- estimate remaining action and token cost;
- estimate second-attempt success conditional on elapsed actions;
- choose a threshold that maximizes expected RHAE lower bound;
- retain `140` unless a game-disjoint audit produces a safer threshold.

Status: safe profile now uses action `170`; full retains `140`. The
reachability-corrected audit selects `170` for the lower-risk default because
it removes the observed game-level score loss and halves late-success
exposures.

## Priority 4: conformal/tool risk control

Use calibrated abstention for optional tools:

- estimate tool-error and unsupported-output rates on game-disjoint traces;
- suppress a tool when its calibrated risk exceeds the configured budget;
- require fail-open fallback to memory-v3.

Status: implemented as empirical risk-controlled abstention using per-tool
latency limits and a 95% Wilson lower-confidence failure-rate budget. Raw
sub-second conformal quantiles are overridden by a five-second floor. The
selected `max(5s, 1x q)` policy had zero observed exceedance on the original
holdout and an external 25-payload public+memory-dev stress set. This remains
an empirical guard rather than a hidden-score conformal guarantee. See
`research/ARC3_TOOL_RISK_CONTROL_20261025.md`.

Runtime drift status: implemented. A bounded eight-call window detects a
rolling median at 80% of the hard limit after five observations and abstains
from the optional tool. Drift blocks recover after 120 seconds with
exponential backoff to 600 seconds; the latency window is cleared for a fresh
probe. Failure-rate blocks remain permanent for the run.

Synthetic timer sequences validate isolated-spike immunity, transient
recovery, persistent exponential backoff, and permanent failure-budget
behavior. See `research/ARC3_DRIFT_POLICY_SIMULATION.md`.

## Priority 5: causal uplift

Only after matched runs exist:

- estimate treatment uplift for retry, phase guard, and top3 separately;
- prefer shrinkage estimates under sparse game support;
- remove components whose lower confidence bound is below the non-inferiority
  margin.

## Guardrails

- no mathematical gate may be tuned on hidden-score feedback;
- no threshold may be lowered after seeing a disappointing result;
- every gate must be reported with game-level paired uncertainty;
- mathematically elegant but score-neutral mechanisms remain disabled.
