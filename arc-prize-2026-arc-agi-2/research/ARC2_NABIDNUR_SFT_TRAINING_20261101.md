# ARC2 public-corpus SFT pilot

Recorded:

- UTC: `2026-11-01T00:25:00Z`
- UTC+8: `2026-11-01T08:25:00+08:00`

Status: `pilot_passed_requires_independent_confirmation`

## Dataset

Public source:

- `Nabidnur/arc-agi-2-grids`;
- `sft/train_sft128.jsonl.gz`;
- 128,000 completion-only transcripts from 1,000 public ARC2 training tasks;
- no overlap with the 120 public-evaluation task IDs.

This is materially broader than the prior 256-example leave-one-demonstration
meta-SFT pilot.

The pilot uses four fixed augmented views per task:

```text
views 0, 32, 64, 96
4,000 rows
1,000 tasks
```

Dataset subset SHA-256:
`8f1485ddce39aa4659818a5de3839cff3c73e4a5b964bff8edc5611b71e86fb1`.

## Training

- starting checkpoint: `models/qwen3_4b_grids15_sft139`;
- completion-only loss;
- LoRA rank `256`, alpha `32`;
- attention, MLP, embedding and LM-head targets;
- learning rate `3e-5`;
- 2,000 steps, batch size `1`, max sequence length `8,192`;
- one GPU process;
- elapsed: `1,010.97s` (`16.85 min`);
- train loss: `0.04919`;
- peak allocated GPU memory: `12,142 MiB`;
- adapter tensors: `506`;
- adapter parameters: `528,564,224`;
- adapter bytes: `1,057,197,744`;
- adapter SHA-256:
  `e975ff4847fba125b210546ea9090d4466fabab22828dc108eb37b49ac3b8546`.

## Evaluation

The fixed eight-task matched panel uses the same task TTT, DFS, selection and
time policy as the previous global-adaptation audit. The adapter loads all 506
tensors before task processing.

## Completed eight-task panel

| Arm | Score | Solved outputs |
| --- | ---: | ---: |
| unmodified checkpoint + task TTT | `22.9167` | 3 |
| global adapter + task TTT | `35.4167` | 4 |

The adapter gained `31f7f899_0` with no selected-output or oracle loss.
It also placed `1ae2feb7_1` in the raw candidate pool, but the final top two
did not select it. Six uncertain tasks received the independent B tail pass;
there were no timeouts.

The confident-slot adaptive selector changed only `31f7f899_0`: control
top-1 had 12/16 view support, and the best adapter grid absent from the entire
control pool was retained for `attempt_2`. It preserved control `attempt_1`
and added exactly the same one-output gain.

A composite replay that treats the existing base passes as A/B and the
adapter's first pass as C reproduces the result: base `22.9167`, composite
`35.4167`, one changed output, one gain, zero loss, `attempt_1` unchanged.

This is strong screening evidence, not hidden-test confirmation. The 16-task
independent panel registered before its treatment run is the next gate.

Current project regression after adding the adapter, scheduler, selector,
dataset-package and candidate validators: `142 passed`.

## Evidence

- plan: `research/experiments/plans/arc2_nabidnur_sft_pilot.json`
- subset builder: `src/build_arc2_nabidnur_sft_subset.py`
- trainer wrapper: `src/train_arc2_nabidnur_sft_pilot.py`
- manifest:
  `models/arc2_nabidnur_sft4000_steps2000_rank256/manifest.json`
- panel runner: `src/run_arc2_nabidnur_sft_panel.py`
- completed report: `research/ARC2_NABIDNUR_SFT_PANEL_20261101.json`
- adaptive selector audit:
  `research/ARC2_NABIDNUR_SFT_NOVELTY_PANEL_20261101.json`
- composite A/B/C replay:
  `research/ARC2_ADAPTER_DIVERSITY_COMPOSITE_20261101.json`
- next panel:
  `research/arc2_nabidnur_sft_confirmation16_eval/panel_manifest.json`
