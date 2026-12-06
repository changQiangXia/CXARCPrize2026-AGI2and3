# ARC2 D4 adapter eight-task pilot

Recorded:

- UTC: `2026-11-01T04:37:00Z`
- UTC+8: `2026-11-01T12:37:00+08:00`

Status: `pilot_passed_independent_24_task_confirmation_running`

## Result

The treatment completed all eight tasks and eight selected B tails with no
timeout.

| Arm | Score | Solved outputs |
| --- | ---: | ---: |
| Frozen control | `22.9167` | `3/12` |
| D4 adapter + TTT | `35.4167` | `4/12` |
| Confident-novelty composite | **`35.4167`** | **`4/12`** |

Composite:

- gained `31f7f899_0`;
- lost `0`;
- changed one output;
- control `attempt_1` remained byte-identical;
- schema valid;
- adapter loaded `506` tensors for every task.

For `31f7f899_0`, the control top-1 had `12/16` view support. The exact truth
was absent from the control pool, appeared in the D4 adapter pool, and ranked
second by KGMon. This is exactly the intended confident-contract case.

The adapter also placed `1ae2feb7_1` exact at adapter rank `4`, but the
confident-novelty gate correctly ignored that low-rank case.

## Other diagnostics

- `28a6681f_0`: no exact truth in either pool; D4 top-1 moved from `10` to `2`
  wrong pixels;
- `2b83f449_0`: no exact truth; control best remained a one-pixel near miss,
  while D4 best differed by three;
- `dd6b8c4b_0/1`: no exact truth; no selected output changed;
- all three control-solved outputs stayed solved under the D4 pool.

## Decision

Advance only to the pre-registered 24-task test-shaped panel.

The 24-task confirmation is running control and treatment serially on the same
GPU. No threshold is being tuned on the eight-task screen.

## Candidate and artifact preparation

A local candidate has been generated but is not authorized for push:

- `kaggle_kernels/candidate_arc2_d4_adapter_diversity_astra/`;
- kernel `intoxicatinglips/arc2-d4-adapter-diversity-astra`;
- notebook SHA-256:
  `6a15d9805db9389f505c918ce882d4ec13213144a47efc0b16e4e13963c94029`;
- metadata SHA-256:
  `6669ca41cda0ee2b730e359e01aec5e298062fb59e495e3b26ac2cc7d874f8f6`;
- static validator: all checks pass;
- adapter dataset slug:
  `intoxicatinglips/arc2-nabidnur-holdout760-d4-r256`;
- adapter SHA-256:
  `2d4d09798c6f279db4d5f0e6e1c9019d38c36451b66d2dde7ac2fcf048fa6d82`;
- compressed artifact SHA-256:
  `43a2dfd4bb0c9e7a1646cc72fefaa5c6901f4f66683a80bcf2669b93b2e2063b`.

The private artifact upload is in progress. No kernel has been pushed.

## Evidence

- machine result: `research/ARC2_D4_PILOT8_RESULT_20261101.json`;
- run telemetry:
  `/root/arc2_artifacts/runs/arc2_d4_pilot8/treatment_telemetry.jsonl`;
- candidate validator output:
  `kaggle_kernels/candidate_arc2_d4_adapter_diversity_astra/candidate_manifest.json`;
- confirmation panel:
  `research/arc2_nabidnur_sft_confirmation24/panel_manifest.json`.
