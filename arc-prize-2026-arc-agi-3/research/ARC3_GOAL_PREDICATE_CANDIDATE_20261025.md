# ARC3 Observed Goal Predicate Candidate

Recorded:

- UTC: `2026-10-25T07:55:02Z`
- UTC+8: `2026-10-25T15:55:02+08:00`

## Decision

Create one local, single-variable candidate from the deterministic epistemic
lean arm:

`kaggle_kernels/candidate_duck_memory_goalpred_fork_retry_frontier_epistemic_lean/`

Treatment:

```text
ARC3_GOAL_PREDICATE_VERIFIER=1
```

Matched control:

```text
ARC3_GOAL_PREDICATE_VERIFIER=0
```

All model, serving, memory, fork/retry, frontier, epistemic, prediction, and
runtime settings remain identical. Learned effect and click priors remain off.

## Why this mechanism

The static visual goal classifier was rejected:

- pooled game-disjoint AUC `0.556`;
- mean per-game AUC `0.593`;
- boundary top1/top3 ranking `25.7% / 47.0%`.

That result rules out a generic appearance-only classifier. It does not rule
out a model-authored semantic predicate whose meaning is checked directly
against observed boundaries and non-boundaries.

The implemented interface is:

```python
goal_fn(frame, history) -> bool
```

`validate_goal_predicate()` evaluates the predicate at the frame before every
supported transition in the selected level and reports:

- observation, boundary, and negative counts;
- false positives and false negatives;
- the earliest chronological counterexample;
- evaluation errors;
- the predicate result on the current frame;
- `ready_for_goal_planning`.

The history window is reset at every level change. For the current frame, the
verifier walks backward only through transitions whose `level_before` equals
the current level, preventing prior-level actions from leaking into a
level-specific predicate.

Planning uses the no-level `game_history_cross_level` scope. A specified level
is `single_level_diagnostic` only: one normal level contains at most one
completion boundary, so it cannot satisfy the transfer-support gate and is
reported with `single_level_diagnostic_only`.

Readiness requires:

- at least two observed boundaries by default;
- at least ten observed negatives;
- no false positives or false negatives;
- no predicate errors;
- a valid strict-bool result on the current frame;
- if a level was requested, that level must still be the current level.

A stale predicate for a level that has already ended is never marked ready.
The helper is advisory and never chooses or executes an action itself.

## Boundary-support calibration

Refreshed UTC: `2026-10-25T08:53:30Z`
Refreshed UTC+8: `2026-10-25T16:53:30+08:00`

The first local readiness gate accepted one observed boundary. A subsequent
prefix-transfer audit tested whether history-perfect one-feature threshold
predicates remained exact on the next level.

The audit uses revision 3: predicate-structural deduplication,
game-cluster bootstrap, negative-support stratification, and a rejected
mechanism-similarity gate.

| Prior boundaries | Structural candidates | Future-exact | Target levels with any exact |
|---:|---:|---:|---:|
| `1` | `378` | `12/378` | `2/22` |
| `2+` | `72` | `64/72` | `10/12` |

The `2+` successes came from only `ls20` and `sb26`, so this is not a
cross-game guarantee. It is strong enough to remove the one-boundary readiness
claim. The score-bearing default is now:

```text
ARC3 goal-predicate readiness = at least 2 boundaries + 10 negatives
```

Game-cluster bootstrap makes the uncertainty explicit: the combined gate's
point estimate is `92.8%` with a 95% CI of `[66.7%, 100%]` over only two
games. It is a risk gate, not a validated universal rule.

The API hard-clamps `min_boundaries` at `2`. A one-boundary predicate can still
report `observed_history_consistent=true` for diagnosis, but
`ready_for_goal_planning` remains false with
`insufficient_boundary_support`.

`min_negatives` is hard-clamped at `10`. The two-or-more-boundary audit's only
target with fewer than 10 negatives transferred `0/3` structural candidates;
the `>10` negative subset transferred `64/69`. The low-negative evidence comes
from one target, so this is a conservative risk gate rather than an established
universal threshold.

Full audit:

`research/ARC3_GOAL_PREDICATE_TRANSFER_AUDIT_20261025.md`

## Safety invariant discovered during integration

The initial integration failed before predicate execution:

```text
Sandbox process could not start.
```

Root cause:

- Linux `ARG_MAX`: `2,097,152` bytes;
- Linux single-argument `MAX_ARG_STRLEN`: `131,072` bytes;
- existing epistemic bootstrap: `130,399` bytes;
- bootstrap after the goal helper: `139,225` bytes;
- the child launch used the entire bootstrap as one `python -c` argument, so
  `Popen` raised `OSError: [Errno 7] Argument list too long`.

The harness patch now writes the bootstrap to
`_sandbox_bootstrap.py` inside the existing per-call temporary sandbox
directory and launches:

```text
python -I -S <temporary-bootstrap-script>
```

Isolation, timeout, process-group cleanup, and the JSON stdin/stdout protocol
are unchanged.

This is a required runtime fix, not a score variable.

## Action isolation

A model predicate can reference sandbox globals. Without a guard, a predicate
could accidentally or intentionally call `action()`. Validation now
temporarily replaces `runtime_globals["action"]` with a function that raises:

```text
goal_fn must not execute environment actions
```

The original callable is restored in a `finally` block after each evaluation.
The integration test confirms that an action-calling predicate produces an
error record with zero host action results.

This guard blocks direct calls through the sandbox global. It is not a
security boundary against a deliberately retained callable; the normal model
already has action authority outside the helper. The invariant is that the
verifier itself does not act.

## Verification

Static validation:

- correct competition and code file;
- private, GPU, offline, RTX PRO 6000 metadata;
- exact module and harness-patch hashes;
- goal switch enabled exactly once;
- learned priors disabled;
- matched control declared;
- no submission, kernel push, or polling loop.

Runtime integration:

- episodic and epistemic layers install before the goal verifier;
- the `139,225`-byte bootstrap starts through the temporary script;
- exact boundary replay yields two boundaries and at least ten negatives;
- the exact predicate becomes ready for goal planning;
- an action-calling predicate is rejected with no real action;
- a predicate scoped to the previous level cannot become ready after the
  current frame has advanced;
- the original analysis path remains intact.

Targeted tests also cover:

- false positives and false negatives;
- earliest counterexample ordering;
- level filtering;
- current-frame evaluation;
- disabled and enabled installation;
- install idempotency and status artifact.
- prompt-cache stability: once the `1,092`-character goal block is installed in
  the system prompt, the user-prompt wrapper no longer duplicates it.

Final local suites:

| Environment | Python | Result |
|---|---:|---:|
| base | `3.10.8` | `317/317` pass |
| isolated Kaggle | `3.12.15` | `317/317` pass |

The goal-predicate runtime integration also passes in both environments.
Remaining `ResourceWarning` messages come from the existing sandbox pipe tests;
there are no test failures.

Performance on the longest available public pass-0 trace:

- `475` actions;
- `8,023,336`-byte sandbox state payload;
- `validate_goal_predicate()`: `0.713s` including process startup and payload
  transfer;
- helper timeout: `30s`.

This is a single local timing, not an estimate of model-level latency or score.

## Interpretation and risks

This candidate tests whether a falsifiable goal predicate improves early goal
formation or prevents wrong-goal continuation. It may instead:

- increase prompt and tool-call overhead;
- produce predicates that overfit the observed history;
- pass observed replay yet fail to transfer to unseen states;
- distract the model from the authoritative prediction queue.

There is therefore no score claim. Route matching, accepted predicates, or
fewer false positives are intermediate evidence only.

## Next experiment

Use the same notebook with one switch:

```text
lean control: ARC3_GOAL_PREDICATE_VERIFIER=0
treatment:    ARC3_GOAL_PREDICATE_VERIFIER=1
```

Required telemetry and promotion gates are recorded in:

`research/DEV_REQUEST_GOAL_PREDICATE.md`

No Kaggle kernel push, remote dev run, competition submission, polling loop,
or training was performed.

Additional artifacts:

- `research/ARC3_GOAL_PREDICATE_TRANSFER_AUDIT_20261025.md`
- `research/ARC3_GOAL_PREDICATE_PREFIX_AUDIT.json`
- `research/ARC3_GOAL_PREDICATE_CANDIDATE_READINESS.json`
- `research/ARC3_GOAL_PREDICATE_BASE_READINESS.json`
- `research/ARC3_GOAL_PREDICATE_INTEGRATION.json`
- `research/ARC3_EPISTEMIC_PERFORMANCE.json`
