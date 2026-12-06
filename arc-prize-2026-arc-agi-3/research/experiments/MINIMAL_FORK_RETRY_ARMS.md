# Minimal Fork/Retry Matched Arms

Registered: `2026-10-25T09:07:15Z`

Revised: `2026-10-25T10:07:30Z`

Status: local matrix ready; remote execution not authorized.

## Question

Do the action-8 early fork and the one-shot action-140 level-1 retry improve
complete-game RHAE over the scored-memory base, and can their effects be
separated from the H14 wrapper and RESET exposure?

## Local matrix

Five unique semantic arms are built under
`kaggle_kernels/arc3_minimal_fork_retry_arms/`:

| Arm | Probe | RESET exposed | Fork | Retry |
|---|---:|---:|---:|---:|
| memory control | `0` | `0` | `0` | `0` |
| probe/RESET control | `1` | `1` | `0` | `0` |
| fork only | `1` | `1` | `1` | `0` |
| retry only | `1` | `1` | `0` | `1` |
| combined | `1` | `1` | `1` | `1` |

Stage 1 uses the memory, probe/RESET, and retry-only arms. Retry is tested
first because its reachability-corrected proxy has a positive lower bound,
whereas the fork route signal is borderline and has no positive completion
association. Stage 2 reuses the probe/RESET and retry arms and adds the fork
and combined arms only if retry-first survives.

Stage 3 is conditional and uses the same control, retry, and combined kernels
at eight passes per arm. The fork is selected only if it adds a positive paired
score delta to retry-only under the same safety gates.

## Why this design

- The scored `30.23` candidate and the minimal fork/retry candidate differ by
  more than fork and retry. The H14 wrapper and `EXPOSE_RESET=1` are also new
  surfaces, so an exact memory control and a fixed probe/RESET control are
  mandatory.
- Forced retry cannot be compared at `EXPOSE_RESET=0`. Stage 2 therefore holds
  probe and RESET exposure on for all four arms.
- The old stack claimed fork=8/retry=140 while `ProbeConfig.from_env()` could
  resolve defaults 4/100. The matched activations now use direct assignments;
  static validation parses every arm back through `ProbeConfig.from_env()`.
- Only title and activation cells differ from the minimal candidate. Every
  other notebook cell is unchanged.

## Local evidence

Early fork at action 8:

- level-1 route rank-1 `6.7% -> 40.0%`;
- game-cluster delta `+33.3pp`, 95% CI `[+13.3pp,+60.0pp]`;
- W/T/L `5/10/0` over 15 level-1 games.
- paired checkpoints: `5` selected-only, `0` current-only, `1` both, `9`
  neither;
- exact McNemar and game sign-test p-values: `0.0625`;
- separate pass-0 level-1 completion is `2/6` after route hits versus `4/9`
  after misses.

These results make the fork a screening hypothesis, not an established
completion mechanism.

Exact first-level replay through the official public engines adds:

- `25` games replayed with `0` level-1 outcome mismatches;
- `20` games contain both successful and failed first-level runs;
- `1176` success/failure pairs;
- `98.3%` diverge within the first eight actions;
- `99.7%` of failed runs later try an action type used by the winner;
- only `10.3%` macro share of exact divergent states has a unanimous winning
  action across successful traces;
- at `63.8%` macro share of exact states, the failed run's action was also a
  winning action in another successful trace.
- keying the state with the previous four exact actions raises pair-level
  winner unanimity from `7.4%` to only `38.9%`;
- the failed action remains another winning action in `43.0%` of those pairs.

Action 8 is therefore not the first divergence boundary, and action-type
repetition is not a usable early signal. No additional early fork or generic
action-type rule or state-plus-history dictionary may be stacked onto this
experiment.

After strict filtering for unanimous winner support and no observed winning
support for the failed action, only `68` state-only and `104`
state-plus-four-action preference pairs remain across `10` games. The examples
are concentrated in a few games, so preference fine-tuning is not started.

Retry at action 140:

- only `131/500` public runs reach the checkpoint;
- reachability-corrected coverage gain `+1.37` games;
- score proxy `+0.157`, lower `+0.073`, W/L/T `14/1/10`;
- four late-success exposures;
- action-170 fallback gives `+0.080`, W/L/T `14/0/11`, and two exposures.

Exact replay of the same 500 first-level histories confirms the triggerable
set and evaluates checkpoint effects rather than extrapolating from pass 0:

- unconditional `+0.157`, lower `+0.073`, W/L/T `14/1/10`;
- no stagnation or cycle gate improves this while keeping a positive lower
  bound;
- stagnation gates retain all four late-success exposures;
- cycle gates that remove some late successes fall to near-zero robust gain.

The Kaggle GT Replays fallback contains one continuous human session per game,
with 125 resets across 25 sessions. Human level-1 resets are much earlier than
the model rule: 31/32 occur before 140 actions, median 20, p90 67.1. This does
not validate 140 as a universal threshold, but does justify recording the
model's reset timing and post-reset outcomes. The fallback is not the official
342 independent replays and cannot be used for policy training.

After `992` human no-op/HUD actions, exact repeats occurred `19.4%` of the
time and became effective only `7.3%`; switching the exact action became
effective `69.0%`. This supports the existing bounded phase-aware repeat
guard as a separate post-P0 A/B, not as a stacked change.

These are offline/public proxies, not hidden-score estimates. Conditional
retry gates were therefore rejected as the first intervention.

## Pre-registered gates

- paired mean RHAE at least `+1.0`; this score gate is mandatory;
- at least two additional completed levels are supporting evidence and a
  safety endpoint, not an alternate route around the score gate;
- no game losing two or more levels;
- no level-1 coverage regression;
- positive game-cluster paired bootstrap lower bound;
- no timeout, schema, first-action, scheduler, or artifact regression;
- at least `95%` retry RESET acceptance;
- no successful level reset.

### Sample-size calibration

Same-code pseudo A/B on the public 25-game, 20-pass corpus estimates the
four-pass, nine-game `stable_screen` gate as:

- score-gate same-code false-positive rate: `2.4%`;
- completed-level-gate same-code false-positive rate: `4.6%`;
- treating score and levels as equal OR entries: `5.8%`;
- power at a uniform true `+1.0` effect: `48.1%`;
- power at a uniform true `+2.0` effect: `83.6%`.

Therefore `+1.0` is a conservative promotion margin, not an 80%-power MDE.
A true one-point effect is expected to miss the gate roughly half the time.
This is intentional false-positive protection, not permission to lower the
threshold after a near miss.

The score gate cannot be replaced by `+2` completed levels. The OR version
already exceeds a 5% same-code false-positive rate in the sample-size audit.

See `research/ARC3_MATCHED_ARM_POWER_AUDIT_20261025.md`. The power curve is a
stylized uniform score shift on a different public model, not a fork/retry
simulation.

## Kill rules

- the probe/exposure control explains the full combined gain;
- a threshold or condition is changed after seeing remote results;
- a near miss is used to lower the promotion margin or skip a separately
  registered confirmation;
- gain depends on one game or one pass;
- retry repeats, occurs above level 1, or resets a successful level;
- remote execution requires more than one retry per game;
- any structural or runtime regression appears.

## Current boundary

No push, remote dev, polling, submission, or remote score exists. Every remote
run requires explicit user approval.

## Result gate

After run directories are available, create a manifest with the stage name,
panel, and exactly the required number of run directories per arm:

```json
{
  "stage": "stage1",
  "panel": "stable_screen",
  "arms": {
    "memory_control": {"run_dirs": ["..."]},
    "probe_reset_control": {"run_dirs": ["..."]},
    "retry_only": {"run_dirs": ["..."]}
  }
}
```

Then run:

```bash
python -m src.arc3_minimal_arm_gate \
  --manifest /path/to/run-manifest.json \
  --output-json research/experiments/reports/stage1.json \
  --output-markdown research/experiments/reports/stage1.md
```

The gate calls the existing paired RHAE/game-cluster bootstrap evaluator and
adds panel completeness, invalid-run, level-1 coverage, one-game level loss,
and finalist-selection checks. Any missing arm, pass, game, or artifact fails
closed.
