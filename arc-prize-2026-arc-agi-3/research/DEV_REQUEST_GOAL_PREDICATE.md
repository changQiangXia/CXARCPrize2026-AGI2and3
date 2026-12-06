# ARC3 Goal Predicate Dev Request

Status: local-ready; remote request not authorized.

## Question

Does an observed-history verified goal predicate improve completed levels or
complete-game RHAE relative to the same deterministic epistemic lean arm with
the helper disabled?

## Matched arms

Shared notebook:

`kaggle_kernels/candidate_duck_memory_goalpred_fork_retry_frontier_epistemic_lean/`

- control: `ARC3_GOAL_PREDICATE_VERIFIER=0`
- treatment: `ARC3_GOAL_PREDICATE_VERIFIER=1`

All model sources, serving, games, passes, scheduler, memory caps, time budget,
frontier settings, prediction gates, and runtime guards must match.

## Required telemetry

- predicate helper invocations and evaluation time;
- cross-level planning calls versus single-level diagnostic calls;
- fraction reaching `ready_for_goal_planning`;
- observed boundary and negative counts;
- fraction still blocked by the two-boundary or ten-negative minimum;
- `observed_history_consistent` versus `ready_for_goal_planning`;
- blocking-reason distribution;
- false-positive and false-negative records;
- earliest counterexamples;
- predicate errors and action-refusal records;
- whether a verified predicate is referenced in the next model decision;
- completed levels and full-game RHAE;
- actions and tokens per completed level;
- level-1 coverage;
- timeout, first-action, artifact, and queue-barrier regressions.

## Promotion gate

Promote only if:

- paired mean RHAE improves by at least `+1.0`;
- additional completed levels are supporting evidence and cannot bypass the
  score gate;
- no game loses two or more levels;
- no level-1 coverage regression;
- no timeout or artifact regression attributable to helper calls.

## Early kill

Stop or revise if:

- predicates usually fail observed-history replay;
- one-boundary predicates are frequently treated as transferable without
  collecting the second boundary;
- verified predicates are rarely used in later decisions;
- helper overhead materially reduces completed actions;
- the model treats an observed-history hypothesis as a hidden-rule proof;
- any gain depends on one game or one pass.

Do not push, run, or submit without explicit user approval.
