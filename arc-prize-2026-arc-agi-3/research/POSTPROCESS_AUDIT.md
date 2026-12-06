# ARC-AGI-3 Post-processing Audit

Date: 2026-10-22 UTC

## Scope

This audit uses the embedded public 100-trajectory artifact and the completed
private v3 event stream. It makes no leaderboard submission and no hidden-game
assumption.

Reproduction:

```bash
python src/extract_arc3_public_audit.py
python src/audit_arc3_postprocess.py
python -m unittest discover -s tests -p 'test_*.py' -v
```

## Public 100-trajectory evidence

The extracted artifact contains 25 public games with four independent passes
per game. Mean RHAE is `46.493`.

- Completed level segments: `417`.
- Incomplete final-level tails: `67`.
- Another replicate completed the same game and level for `40/67` tails.
- Absolute action count separates incomplete tails from completed level
  segments with AUC `0.820`.
- Actions divided by the human baseline have AUC only `0.531`, so human-relative
  action thresholds are not a useful stagnation signal here.

| Action threshold | Triggered incomplete tails | Recoverable by another pass | Completed-level alarms |
|---:|---:|---:|---:|
| 80 | 27 | 17 | 35 |
| 100 | 19 | 12 | 14 |
| 120 | 14 | 8 | 9 |
| 140 | 8 | 4 | 8 |
| 160 | 6 | 3 | 6 |
| 180 | 3 | 1 | 3 |
| 240 | 0 | 0 | 1 |

The original soft threshold of 240 actions would never fire on an incomplete
tail. The revised soft/hard thresholds are 120/180 actions, preserving 2.2% and
0.7% alarms on completed levels respectively.

As an optimistic bound only, if all 14 tails selected by the 120-action rule
completed their current level with no additional actions, mean RHAE would rise
by `1.36`. Restricting to the eight tails that another replicate actually
completed gives a smaller `+0.50` bound. These are headroom estimates, not
expected gains.

## Private v3 trace

- `52` action events including the initial RESET.
- `51` real environment actions.
- `2` real actions left the interior board unchanged.
- No period-2, period-3, or period-4 cycle occurred.
- Period-1 detection falsely flagged actions 5 and 9 immediately after a
  useful retry followed a no-op.
- With period 1 removed, the cycle rule had zero false triggers on v3.
- The old 240/80k policy had zero triggers.
- The revised 120/180 policy also has zero triggers on v3 because the heaviest
  level used only 24 actions and 20,846 generated tokens.

## Candidate change

`research/stagnation_batch_guard.patch` adds a conservative D-prime harness
guard:

- enabled only by `ARC3_STAGNATION_BATCH_LIMIT`;
- applies from level 2 onward;
- soft thresholds: 120 actions or 80k generated tokens without level progress;
- hard thresholds: 180 actions or 160k generated tokens;
- never invents an action;
- allows one action from the current batch, then forces a fresh observation;
- hard severity uses a `0.4` priority multiplier, soft severity `0.65`.

The patch applies to a fresh patched copy of the D-prime source. A direct
`ToolAgent._action_guard_hook` replay allows the first action and returns
`stagnation_batch_limit` before the second.

The private v4 candidate enabled this guard for a `wa30` development run. The
patch applied and the server reached ready, but every action in the failing
level used a single-action call. The guard therefore did not activate, and the
run stayed at 1/9 levels with RHAE `2.22`. The local candidate default is now
disabled (`ARC3_STAGNATION_BATCH_LIMIT=0`); the code remains opt-in.

The subsequent v5 candidate replaced batch shortening with a one-shot
no-action re-grounding request. On the same `wa30` setup it reached 2/9 levels
with RHAE `4.26`. One refusal fired and spent no environment action. The
initial counter missed actions executed earlier in the same Python snippet, so
the soft report was skipped and only the hard report fired. v6 adds the
same-snippet count for confirmation.

In v6 the soft report fired at 50 actions and 80,499 tokens with zero actions
spent, but `wa30` returned to 1/9 levels and RHAE `2.22`. `ft09` won 6/6 in the
same job, producing a two-game mean of `51.11`, but that is a different-game
outcome rather than confirmation of the `wa30` intervention.

## Limitations

The public artifact contains per-level action counts but not per-level token
counts. Token thresholds are therefore inherited from the original policy and
only receive an end-to-end check in the private run.

This evidence supports a conservative single-step recovery guard, not an
aggressive action replacement rule or a default third TTT pass. The v4 result
specifically rejects batch shortening as a fix for a model that is already
single-stepping and cycling through all basic actions. The v5/v6 pair further
rejects making re-grounding a default policy: it fired correctly in both runs
but did not reproduce the single-run level gain.
