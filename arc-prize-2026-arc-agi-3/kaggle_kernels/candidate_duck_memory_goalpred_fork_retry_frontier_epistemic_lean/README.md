# ARC3 Observed Goal Predicate Epistemic Lean

This private candidate changes one advisory mechanism relative to the
deterministic epistemic lean arm:

```text
ARC3_GOAL_PREDICATE_VERIFIER=1
```

The frozen model, serving stack, solved-level memory, level-1 fork/retry,
frontier evidence, runtime guards, deterministic epistemic tools, and disabled
learned priors are otherwise unchanged.

## Mechanism

The model may write a small observable predicate:

```python
goal_fn(frame, history) -> bool
```

`validate_goal_predicate()` then checks that predicate against every supported
transition in the selected level:

- true before every observed level boundary;
- false on observed non-boundary transitions;
- a strict `bool` result on every observation and on the current frame;
- no evaluation errors.

The `history` argument is level-scoped: changing level clears the rolling
window, and the current-frame history stops at the current level's first
transition. A predicate therefore cannot accidentally read the previous
level's actions as current evidence.

The report includes boundary and negative counts, false positives, false
negatives, all limited error records, the earliest counterexample, and
`blocking_reasons`. `ready_for_goal_planning` requires at least two observed
boundaries and ten observed negatives by default, exact agreement, and a valid
current frame result. The current frame's level must also match a requested
level; a stale predicate for a previous level is never marked ready.

Planning readiness is cross-level only. Call the verifier without `level` to
test the predicate against prior completed levels. A requested `level` is a
retrospective `single_level_diagnostic`; because a normal level exposes only
one completion boundary, that mode is never marked planning-ready.

The two-boundary default is a conservative response to the public-route prefix
transfer audit. With one prior boundary, only `12/378` structural threshold
predicates transferred and only `2/22` target levels had any transferable
predicate. With at least two boundaries, `64/72` transferred and `10/12` target
levels had one. The latter sample is small and game-concentrated, so this is a
risk gate rather than score evidence.
The minimum is hard-clamped at `2`; a caller cannot lower readiness by passing
`min_boundaries=1`.

The negative minimum is hard-clamped at `10`. Among two-or-more-boundary
targets, the only low-negative case had 8 negatives and transferred `0/3`
structural candidates; targets above 10 negatives transferred `64/69`. This is
a conservative risk gate from a small sample, not a general law about ARC
goals. The joint gate's game-cluster bootstrap 95% interval is
`[66.7%, 100%]` over only `ls20` and `sb26`.

Passing this check is an observed-history hypothesis, not a proof of the
hidden rule. The helper remains advisory and never executes an action itself.
While a predicate is evaluated, the sandbox's normal `action()` entry point is
temporarily replaced with a refusal, then restored in a `finally` block. This
blocks direct action calls during validation; the model still controls normal
actions outside the helper.

## Sandbox launch hardening

The combined episodic, epistemic, and goal-helper bootstrap exceeds Linux's
single-argument `MAX_ARG_STRLEN` limit even though the total `ARG_MAX` is much
larger. The generated harness patch now writes the bootstrap to a temporary
script and launches that script under the same `python -I -S` isolation.

This is infrastructure required for the candidate to start; it is not counted
as a score mechanism.

## Switches

```text
treatment: ARC3_GOAL_PREDICATE_VERIFIER=1
control:   ARC3_GOAL_PREDICATE_VERIFIER=0
```

The control uses the same notebook, model, games, passes, scheduler, memory,
time budget, and all other switches.

## Local verification

- candidate static validator: pass;
- runtime integration: pass;
- bootstrap size above `128 KiB`: starts successfully from the temporary
  script;
- exact boundary/negative replay: pass;
- earliest false-positive/false-negative selection: covered by tests;
- level filtering and current-frame evaluation: covered by tests;
- cross-level history leakage: covered by unit and integration tests;
- the `1,092`-character goal block is injected once into the system prompt; the
  user-prompt fallback is used only when the system copy is unavailable;
- predicate action refusal: pass;
- longest available 475-action public payload: `0.713s` including sandbox
  process startup, below the `30s` helper limit;
- no remote score or model result exists.

Artifact hashes at generation:

| Artifact | SHA-256 |
|---|---|
| notebook | `17a7d49b40c7dc943bde87acd7bc6b55dc37526df2ced1571bd91126da67a926` |
| kernel metadata | `f7463857ad724775d02a6afae530e198a3d8a3a31c33ff5863a12df2e693e270` |
| goal module | `73e408f161091b35a1859e569da9a48e3b01a0dcbdb26fa138c68ade32ed7257` |
| harness patch | `357fefa93f0cc3c17c8f6117eeab3fab37624e791185e68c8e23c285bd63ef6e` |

Build:

```bash
python3 -m src.build_arc3_goal_predicate_candidate --force
```

Validate:

```bash
python3 -m src.validate_arc3_frontier_epistemic_candidate \
  --candidate kaggle_kernels/candidate_duck_memory_goalpred_fork_retry_frontier_epistemic_lean \
  --output research/ARC3_GOAL_PREDICATE_BASE_READINESS.json

python3 -m src.validate_arc3_goal_predicate_candidate
python3 -m src.verify_arc3_goal_predicate_integration
```

## Claim boundary

Status: `local_ready_unmeasured`.

The scored `30.23` result belongs to memory-v3. This candidate has no remote
dev run, hidden score, complete-game model evaluation, kernel push, submission,
polling, or training. Any remote dev or submission requires explicit user
approval.
