# ARC2 frozen q=0.4 rank-fusion stress panel

Recorded:

- UTC: `2026-10-31T11:06:24Z`
- UTC+8: `2026-10-31T19:06:24+08:00`
- Status: `terminated_by_strategy_pivot`

## Why this mechanism

After the fixed pixel-supermajority rule and the support verifier were
rejected, the already-frozen Pass A/B rank-fusion policy at `q=0.4` was applied
to the completed targeted panel as a diagnostic:

| Seed | Pass-A control | q=0.4 | Gained | Lost |
|---|---:|---:|---:|---:|
| X | 75.0 | 75.0 | 0 | 0 |
| Y | 62.5 | **100.0** | 2 | 0 |

Seed Y recovered:

- `tx1dd56dfa9f_0`;
- `tx4707ff7a5d_0`.

This was observed after the targeted experiment had finished, so it is not
confirmatory evidence. It motivates a prospective stress test without changing
the frozen rule.

## Frozen policy

Use the existing:

```python
ArcDecoder.run_rank_fusion_selection_algo(quantile=0.4)
```

against Pass-A-only selection. No quantile, top-k, candidate source, or
probability threshold is being tuned.

## Stress panel

- 8 source tasks / 12 outputs;
- task-wide deterministic colour permutation and D4;
- one demonstration withheld from tasks with at least three, retaining at
  least two;
- all tasks retain exactly two demonstrations;
- source list is the same exact candidate-recall set used by the prepared
  screen-confirm panel.

The transform salt is new (`rank-fusion-stress-v1`), so these are not the
completed targeted inputs.

## Stage gates

Seed X:

- run all 8 tasks for at most 120 minutes;
- kill immediately if q=0.4 loses any output;
- require at least two tasks with a positive task-level delta;
- freeze the selected task IDs.

Seed Y:

- run only the frozen seed-X task subset, at most 90 minutes;
- advance only with at least one gain, zero losses, and non-negative task
  bootstrap lower bound;
- inconclusive if the seed-Y control already solves every selected output;
- kill if a recoverable task remains but q=0.4 fails to replicate.

No advance result authorizes dev.

`run_rank_fusion_selection_algo` computes its confidence quantile from the
tasks present in that run. Because seed Y executes only the frozen selected
subset, its threshold is calibrated on that subset rather than all eight
stress tasks. A positive seed-Y result is therefore a screening result only;
it requires a full-panel q=0.4 calibration before any larger promotion.

## Compute

- one GPU worker;
- serial seed X and seed Y;
- no network, Kaggle API, kernel push, dataset upload, dev, or submission;
- runner PID `254430` at launch.

## Artifacts

- plan:
  `research/experiments/plans/arc2_rank_fusion_q04_stress_panel.json`
- runner:
  `src/run_arc2_rank_fusion_stress_panel.py`
- launcher:
  `src/launch_arc2_rank_fusion_stress_panel.sh`
- tests:
  `tests/test_run_arc2_rank_fusion_stress_panel.py`
- panel manifest:
  `research/rank_fusion_stress_panel/manifest.json`
- source audit:
  `research/rank_fusion_stress_panel/source_selection_audit.json`
- stress manifest:
  `research/rank_fusion_stress_panel/stress_manifest.json`

## Termination

Updated UTC `2026-10-31T11:30:00Z`.

The seed-X run was stopped after 21 minutes of GPU execution and 79 preserved
candidate files. The process group and child GPU process were verified gone,
and GPU allocation returned to `1 MiB / 0%`.

Reason: a one-time public-kernel audit found a verified **31.94** current
kernel using the same local Qwen3-4B checkpoint:

`woguoat/arc2-nvarc-full-cost-sota-triple-pass`.

That is `+2.91` above our submitted `29.03` control. Spending another full
selector-confirmation run on the stale lineage has lower expected value than
building a strict control and private treatment around the better scheduler
and full-cost triple-pass architecture.

All partial files remain for future replay; they are not used as evidence.
