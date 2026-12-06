# ARC3 Nonregressive Memory Composite Merged

Opt-in merged candidate built from the same source as
`ARC3 Nonregressive Memory Composite`.

## Profile

Default profile: `merged`

Retains all safe controls:

- success-UCB top3 with unchanged frequency-mass gate;
- staged one-shot retry at 120 with 170 fallback;
- Beta-Bernoulli phase failure guard;
- optional-tool risk control;
- episodic evidence and reversible runtime postprocess.

Adds the aggressive candidate's non-learned deterministic layers:

- level-1 early fork;
- prediction-checked queues;
- deterministic epistemic tools;
- advisory observed-history goal-predicate verifier.

Disabled:

- learned effect model;
- learned click model;
- recovery hints.

The source differs from safe in exactly two cells: title/identity and the
default profile literal.

## Failure containment

- atomic per-path runtime/episodic writes;
- telemetry-only runtime status persistence;
- circuit breaker across optional hooks;
- intentional probe constraints remain fail-closed;
- crashed/error records are invalid;
- Stage-0 requires all game states to be clean.

## Status

Local static readiness only. No kernel push, remote dev, score, or submission
exists. See `research/DEV_REQUEST_MERGED_NONREGRESSIVE.md`.
