# ARC2 TRM screen decision

Recorded:

- UTC: `2026-10-31T23:16:38Z`
- UTC+8: `2026-11-01T07:16:38+08:00`

Status: `reject_for_this_cycle`

## Experiment

The public MIT TRM checkpoint `step_723914` was test-time trained serially on
a fixed eight-task panel selected from small public-evaluation misses:

```text
20270e3b 7b5033c1 b0039139 78332cb0
28a6681f d35bdbdc dbff022c 446ef5d2
```

Configuration:

- one GPU process, world size `1`;
- `4000` TTT epochs;
- evaluation at `2000` and `4000` epochs;
- global batch size `112`;
- learning rate `8.75e-5`;
- warmup `229` steps;
- `128` colour/geometric augmentations;
- no remote run, dev push, dataset upload or submission.

The run completed normally in about 15 minutes. Both checkpoints and both
final submission files were present and schema-valid.

## Results

The panel contains 14 test outputs.

| Arm | Exact outputs | Score |
| --- | ---: | ---: |
| Incumbent Koushik v1 + Astra top-two | 2 | `10.4167` |
| TRM epoch 2000 | 0 | `0.0` |
| TRM epoch 4000 | 0 | `0.0` |

All four audited merge policies were neutral:

- fill only duplicate attempt slots;
- early/final checkpoint agreement;
- final rank-one;
- final top-two.

Each policy preserved the incumbent's two exact outputs and gained none.

## Candidate-pool decomposition

The incumbent Pass-A archive contains 493 candidates for 13 of the 14 panel
outputs. Four truths already exist in that pool:

```text
20270e3b_0
78332cb0_0
78332cb0_1
d35bdbdc_2
```

Two of those are selection misses, while `78332cb0_1` and `d35bdbdc_2` are
already selected. No TRM exact prediction is outside the Qwen candidate pool.
Therefore this TRM run adds neither selected answers nor candidate-generation
coverage on the panel.

The epoch-2000 model had occasionally plausible near misses, including
`d35bdbdc_2` within two cells, but the final checkpoint did not convert any
into an exact answer and the task was already solved by the incumbent.

## Decision

Reject the public TRM checkpoint for this cycle. Do not attach it to the ARC2
candidate and do not request dev on the basis of this result.

This result does not prove TRM is universally useless for ARC-AGI-2. It shows
that this checkpoint and this TTT protocol do not add deployable coverage over
the current Qwen pool on the fixed screened failures.

## Evidence

- panel: `research/trm_screen_20261101/arc-agi_test_challenges.json`
- runner: `scripts/run_arc2_trm_panel.sh`
- runtime: `research/public_refresh_20261101/trm_source_cd/trm_runtime.py`
- audit: `src/audit_arc2_trm_panel.py`
- machine report: `research/ARC2_TRM_SCREEN_AUDIT_20261101.json`
- epoch-2000 submission SHA-256:
  `2df77be2f16d3ae38d7f05c65cdd5417c1df491f1ef010bd1cd6cc737fe67ff0`
- epoch-4000 submission SHA-256:
  `2ec8ec5108eab48788647205ba2d9e55447cf8b933cb53354d63344317ffe2ba`
- machine-report SHA-256:
  `6a37409a106b55a5cb8c6017562081385fd66c8bf8592efeee4777d76609af02`

The public-evaluation answers were opened only for post-prediction scoring.
