# ARC3 Adaptive Toolkit Click Guard: public score 22.47

Recorded:

- UTC: `2026-10-31T04:28:48Z`
- UTC+8: `2026-10-31T12:28:48+08:00`
- Submission ref: `57815385`
- Kernel: `intoxicatinglips/arc3-adaptive-toolkit-click-guard`
- Version: `1`
- Notebook SHA-256:
  `4f0f63d39b6365de61ec36f253310e8645f76915cc454aaf98028f114c5ab8ee`

The score was reported by the user. The agent did not poll Kaggle.

## Result

The submission completed with a public score of **22.47**.

| Comparison | Public score | Delta from this run |
|---|---:|---:|
| memory-v3 `57567132` | 30.23 | -7.76 |
| nonregressive composite | 27.83 | -5.36 |
| D-prime | 25.78 | -3.31 |
| adaptive-floor | 23.40 | -0.93 |
| H84 adaptive toolkit click guard | **22.47** | 0.00 |

This is a complete scored run, not a startup failure or zero-score execution
failure. It is nevertheless below every comparison run listed above and is no
longer a viable finalist.

## Dev-to-public mismatch

The same H84 dev run completed ten public games with:

- mean RHAE `65.144`;
- 57 levels;
- 3 full-game wins;
- 1,746 actions.

The public submission score is `42.67` points below that dev mean. This repeats
the established pattern: the ten-game dev panel validates execution and
integration, but it does not rank hidden-test behavior with enough resolution.

## The candidate had no local net gain either

The more important selection error is that H84 was never a local improvement
over its nearest same-panel control. Against the memory-v3 startup-hardened
control:

| Metric | Startup control | H84 | Delta |
| --- | ---: | ---: | ---: |
| Mean RHAE | 67.49 | 65.14 | **-2.35** |
| Completed levels | 58 | 57 | **-1** |
| Fully won games | 3 | 3 | 0 |
| Total actions | 2,317 | 1,746 | -571 |

The paired game result was `2 wins / 6 ties / 2 losses` by score. H84 gained
on `tu93` (`+20.28`, one level) and `vc33` (`+43.04`, two levels), but lost
more on `r11l` (`-57.14`, three levels) and `sc25` (`-29.65`, one level).
The action reduction is consistent with early abandonment in the two losing
games, not demonstrated efficiency improvement on completed levels.

This means the `22.47` selection was not supported merely by weak hidden-score
resolution. The candidate was already below a lower-risk local control, while
the mechanism intended to distinguish it had no observed activation.

## What actually happened in dev

The adaptive toolkit reported:

```text
installed: True
tools: 8
memory_limit_bytes: 16384
changes_during_game_to_system_prompt: 0
```

However, a scan of all assistant tool-call code in the ten request logs found:

| Helper | Calls |
|---|---:|
| `scene` | 0 |
| `route` | 0 |
| `bounded_search` | 0 |
| `check_model` | 0 |
| `follow_plan` | 0 |
| `solve_toggle` | 0 |
| `board` | 11,887 |
| `notes` | 3,663 |

No click-coordinate guard refusal appears in the dev outputs. Thus the
specialized planning, routing, model-checking, verified-execution, and XOR
helpers were exposed but not used in this run. The guard cap also had no
observable stop event.

This does not prove that the added prompt caused the hidden regression. It
does establish that there is no evidence from this run for crediting the
specialized toolkit or click guard with a gain.

## Interpretation

Supported:

1. H84 completed normally and produced a real score.
2. `22.47` is materially below the best observed `30.23`.
3. The advanced reusable helpers were not adopted by the production model in
   the available ten-game dev traces.
4. The click-coordinate guard did not fire in those traces.
5. The local ten-game mean again failed as a hidden-score selector.

Not supported:

1. Attributing the full `-7.76` versus memory-v3 to one mechanism.
2. Claiming that prompt overhead, the click guard, or any one helper caused
   the hidden score.
3. Treating `22.47` as a stable estimate of the underlying lineage because
   the run is unmatched and the public AGI Boys family shows large run
   variance.

## Decision

- Mark the H84 adaptive-toolkit-click-guard candidate
  `online_rejected_as_finalist`.
- Do not submit this stack unchanged and do not add more helpers to it.
- Do not treat a completed remote dev run as positive merely because it
  produced ten games and a submission file. First require a paired improvement
  over the nearest control, or at minimum no regression in levels, wins and
  the low-tail games.
- Keep memory-v3 `30.23` as the strongest observed online result.
- Keep safe-arbiter v3 as a dev-complete candidate, but do not promote it on
  the basis of `71.082` alone. It still needs behavior-level evidence that its
  three action replacements help under matched continuation, plus a credible
  exact control.
- For the next scoring finalist, require actual behavioral activation and a
  matched control; mechanism presence or a high local mean is insufficient.

## Evidence

- `research/ARC3_SCORING_SUBMISSION_57815385_20261031.json`
- `remote_outputs/arc3_h84_control_v1/arc3-adaptive-toolkit-click-guard.log`
- `remote_outputs/arc3_h84_control_v1/*_p0_requests.jsonl`
- `research/ARC3_H84_COMPLETION_LOOP_STACK_20261030.md`
- `research/ARC3_H84_CONTROL_DEV_EVAL.json`
