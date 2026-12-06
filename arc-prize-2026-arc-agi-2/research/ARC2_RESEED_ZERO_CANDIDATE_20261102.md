# ARC2 third-seed zero-candidate experiment

Recorded:

- UTC: `2026-11-02T05:07:54Z`
- UTC+8: `2026-11-02T13:07:54+08:00`

Status: `reject_after_complete_7_task_run`

## Panel

Both independent full-public NVARC seed pools had zero candidates on seven
tasks / twelve outputs:

`271d71e2  446ef5d2  4e34c42c  5dbc8537  6e4f6532  cbebaa4b  f560132c`

The third pass used:

- LoRA seed `911`;
- training-augmentation seed `53`;
- evaluation-augmentation seed `71`;
- scoring-seed offset `23`;
- 64 TTA sequences;
- 16 evaluation views;
- DFS probability floor `0.15`;
- 950-second task cap;
- one GPU worker.

## Runtime result

- tasks completed: `7 / 7`;
- budget hits: `0`;
- wall time: `3,599.49s` (`59.99m`);
- candidate shards: `19`;
- candidate samples: `20`.

Per-task candidate shards:

| Task | Seconds | Shards |
|---|---:|---:|
| `271d71e2` | 556.8 | 0 |
| `446ef5d2` | 500.9 | 13 |
| `4e34c42c` | 240.8 | 1 |
| `5dbc8537` | 390.5 | 0 |
| `6e4f6532` | 927.4 | 1 |
| `cbebaa4b` | 644.8 | 2 |
| `f560132c` | 310.4 | 2 |

## Score result

No truth grid was present among the generated candidates for any output.

- exact outputs: `0 / 12`;
- new selected outputs: `0`;
- wrong unique candidates were generated for five outputs.

Decision: reject the third-seed reseed mechanism as a score lever. It does not
justify a remote dev run.

The seven-task panel remains useful as a model-failure diagnostic set and led
directly to the independently validated connector-assembly expert.
