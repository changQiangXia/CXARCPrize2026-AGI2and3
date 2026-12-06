# ARC3 Minimal Level-1 Fork + Retry

This is the current P0 score candidate. It keeps the scored solved-level
memory path and enables only:

- one level-1 fork after exactly eight actions;
- one level-1 RESET retry after exactly 140 actions.

The one-action checkpoint and compact hypothesis carryover remain because they
are part of the fork/retry contract.

All other H14 branches are disabled:

- context-drain probes;
- no-progress probes;
- new-level probes;
- persistent-cycle probes;
- repeat guards;
- action-effect compilation;
- grid evidence;
- click/modality ranking.

## Why this candidate

The prior stack manifest claimed fork=8 and retry=140, but its activation used
`ProbeConfig.from_env()` defaults of `4` and `100`. This minimal candidate
fixes that mismatch by explicitly setting and statically validating both
thresholds.

Evidence:

- level-1 fork rank-1 `6.7% -> 40.0%`;
- game-cluster delta `+33.3pp`, 95% CI `[+13.3pp, +60.0pp]`;
- per-game W/T/L `5/10/0` over 15 level-1 games;
- retry coverage proxy `12.40 -> 15.35` level-1 games under the legacy
  full-attempt proxy;
- reachability-corrected retry coverage gain `+1.37` level-1 games;
- reachability-corrected score proxy `+0.157`, game-bootstrap lower bound
  `+0.073`, W/L/T `14/1/10`;
- threshold 170 is the lower-risk fallback: score proxy `+0.080`, W/L/T
  `14/0/11`, two late-success exposures.

The legacy `+0.392` score proxy assumes every failed first run could reach
action 140. Only 131 of 500 public runs actually reach that checkpoint. It is
retained as a historical comparison, not as an achievable-score estimate.
See `research/ARC3_LEVEL1_RETRY_AUDIT.md`.

The fork route signal is not promotion-grade on its own. Across the same 15
level-1 checkpoints, the paired counts are `5` selected-only, `0`
current-only, `1` both, and `9` neither; the exact McNemar and game sign-test
p-values are both `0.0625`. Joining the route records to the separate Tufa
pass-0 outcomes also shows level-1 completion `2/6` for route hits versus
`4/9` for misses. Keep action 8 as a matched dev hypothesis, not a confirmed
completion mechanism. See `research/ARC3_EARLY_FORK_OPERATOR_AUDIT.md`.

Exact first-level replay provides a second caution. Across 20 games with both
successful and failed runs, 98.3% of 1,176 success/failure pairs first diverge
within eight actions, and 99.7% of failures later try an action type used by
the winner. At exact divergent states, successful traces have a unanimous
winning action in only 10.3% of the game-level macro rate. Action 8 is not an
early enough universal boundary, and neither an extra fork nor action-type
repetition guard is justified. See
`research/ARC3_STATE_ALIGNMENT_AUDIT_20261025.md`.

Adding the previous four exact actions improves pair-level winner unanimity
from 7.4% to only 38.9%, while the failed action is still another winning
action in 43.0% of pairs. A state-plus-history dictionary is therefore not a
promotable controller.

Only 68 strict state-only preference pairs and 104 strict state-plus-four-
action pairs survive, covering just 10 games with three games contributing
most examples. This is too narrow to start preference fine-tuning; it may be
used only as a diagnostic slice until broader game-disjoint data exists.

The exact conditional retry audit replayed all 500 first-level histories and
found no promotable gate. Unconditional retry gives `+0.157` with lower bound
`+0.073`; every stagnation or cycle gate reduced the proxy. Stagnation gates
also retained all four late-success exposures, while cycle gates that filtered
some late successes fell to non-positive robust gain. The first candidate
therefore keeps unconditional, one-shot retry at 140. See
`research/ARC3_EXACT_CONDITIONAL_RETRY_AUDIT_20261025.md`.

The downloadable Kaggle GT Replays fallback is one continuous human session
per game, not the official 342 independent replays. In 25 sessions there are
125 resets, but only 32 zero-level resets; 31 of those occur before 140 actions
(median 20, p90 67.1). Human behavior does not validate a universal 140-step
cutoff. Keep 140 as a model-specific tested threshold only.

Human replay supports a bounded repeat guard: after 992 no-op/HUD actions,
only 19.4% were followed by the exact same action and just 7.3% of those
repeats became effective. Switching the exact action was effective 69.0% of
the time. This does not authorize stacking the guard into P0, but it upgrades
the existing phase-aware guard to the next matched A/B candidate.

Recovery hints remain disabled. On 62 exact block points, inverse direction,
other direction, INTERACT switching, and non-MOUSE changes all failed to beat
the random legal-action immediate-effect expectation. Human switching patterns
are descriptive, not a reliable generic recovery policy.

The downloaded action-effect table was also checked with leave-one-game-out
HistGradientBoosting using only state features and action coordinates. It
reached ROC AUC `0.504` and AP `0.0138` against prevalence `0.009`, with only
one top-1 positive among 132 progress events. This representation is rejected
as a progress ranker.

## Controls

```text
probe off: ARC3_HYPOTHESIS_PROBE=0
fork off:  ARC3_HP_EARLY_FORK=0
retry off: ARC3_HP_LEVEL1_RETRY=0
```

Exact memory control uses `PROBE=0, EXPOSE_RESET=0`. Probe/retry arms fix
`EXPOSE_RESET=1`.

## Runnable matched arms

Five directly runnable local kernel directories are available under
`kaggle_kernels/arc3_minimal_fork_retry_arms/`:

- `memory_control`;
- `probe_reset_control`;
- `fork_only`;
- `retry_only`;
- `combined_stack`.

Stage 1 uses `memory_control`, `probe_reset_control`, and
`retry_only`. Stage 2 reuses the same control and retry kernels and adds the
fork and combined arms. Their
activation cells use direct assignments, so an inherited environment cannot
silently select a different arm. The matrix report is:

`research/ARC3_MINIMAL_FORK_RETRY_ARMS_READINESS.json`

It verifies that only the title and activation cells differ from this
candidate, all other notebook cells are unchanged, metadata is private/offline
GPU, and each `ProbeConfig` resolves to the expected arm.

Stage 3 is conditional: only after a serious finalist emerges, rerun the
control, retry-only, and combined arms with eight passes. The fork is retained
only if it adds a positive paired score delta to retry-only.

The preregistered design is in
`research/experiments/plans/minimal_fork_retry_stage1_to_stage3.json`; the
experiment card and ledger are
`research/experiments/MINIMAL_FORK_RETRY_ARMS.md` and
`research/experiments/MINIMAL_FORK_RETRY_ARMS_LEDGER.json`.

## Validation

Static validation:

`research/ARC3_MINIMAL_FORK_RETRY_CANDIDATE_READINESS.json`

It explicitly verifies thresholds 8/140, one-shot retry, disabled unwanted
branches, module integrity, private/offline/GPU metadata, and no submission
call.

An end-to-end state-machine test additionally verifies:

- no fork at action 7;
- fork at action 8;
- exactly one contradiction retry after a no-op fork;
- no early retry at action 139;
- RESET retry at action 140;
- no second retry after RESET.

Full regression:

```text
base Python:   347/347 pass
Kaggle Python: 347/347 pass
```

Artifact hashes:

| Artifact | SHA-256 |
|---|---|
| notebook | `59e7a3dfa27725af38fc214cc9ba0559399dd428f7c5b1b58a48ecbf69ddf3f5` |
| kernel metadata | `4fa022b68ce0a5179ce8a82b27b363a5e0f8c536716378dea6e49f531fdddbe2` |
| early-fork audit JSON | `ccd174de58fc01f1d046f9ac838ef8b5966416544e4ca8a3a16576a87e169fa2` |

Status: `local_ready_unmeasured`. Remote dev requires explicit approval.
