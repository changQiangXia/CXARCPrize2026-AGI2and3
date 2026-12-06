# ARC2 staged leave-one-demonstration-out TTT

Recorded:

- UTC: `2026-11-01T21:25:22Z`
- UTC+8: `2026-11-02T05:25:22+08:00`

Status: `selected_finalist_dev_running`

## Why staging replaces mixed LOO

The mixed-corpus LOO adapter trained directly on ordinary and LOO rows in one
shuffled run. It produced strong gains on the four-task screen, but it lost the
correct `eee78d87_0` solution:

- mixed LOO: exact output disappeared from a two-candidate pool;
- this is unacceptable for an already-correct control.

The staged variant instead:

1. runs the ordinary 128-sequence task TTT first;
2. continues from those weights on 24 LOO rows;
3. uses a lower LOO learning rate of `1e-5`;
4. decodes once.

The total LOO budget remains 24 steps, rather than a second full decode pass.

## Gain and preservation panel

Fixed task panel:

```text
31f7f899  8f3a5a89  800d221b  eee78d87
```

| Output | Control | Staged LOO |
| --- | --- | --- |
| `31f7f899_0` | miss | exact |
| `8f3a5a89_0` | miss | miss |
| `800d221b_0` | miss | exact |
| `eee78d87_0` | exact | exact |

Scores:

- control `25.0`;
- staged LOO `75.0`;
- delta `+50.0`;
- gains: `31f7f899_0`, `800d221b_0`;
- losses: none;
- all four A tasks terminal;
- no timeout.

Artifact:

`research/ARC2_STAGED_LOO_GAIN_PRESERVE4_A_ONLY_20261102.json`

## Eight-task preservation confirmation

An independent eight-task / fourteen-output A-only panel scored control and
staged LOO at the same `62.5`. All eight previously solved outputs were
preserved, with zero selected losses and no timeout. Staged LOO generated one
new oracle candidate (`d35bdbdc_1`) but the existing selector kept it outside
the top two.

Details:

`research/ARC2_STAGED_LOO_CONFIRM8_20261102.md`

## Learning-rate boundary

Two-rate probes were run:

- `1e-5`: preserves `eee78d87`, gains `31f7f899` and `800d221b`; misses
  `8f3a5a89`;
- `2e-5`: can recover `8f3a5a89` and preserve `eee78d87`, but loses
  `31f7f899` and does not recover `800d221b`;
- a base-loss-routed `1e-5/2e-5` policy did not reproducibly recover
  `8f3a5a89` and was not selected.

The `1e-5` staged policy is therefore the current low-variance finalist.

## Candidate

Kernel:

`intoxicatinglips/arc2-koushik-staged-loo-object-union-skip`

Path:

`kaggle_kernels/candidate_arc2_koushik_staged_loo_object_union_skip/`

- notebook SHA-256:
  `dd82856b94814098d5e26f8d495a6caa352c49c39d879d241b26071d35509a13`;
- metadata SHA-256:
  `e1a29ce29fcfce11f9424d326a1a55c3ad1ed5b5976524870762b84052e5f6d2`;
- manifest SHA-256:
  `8ac82780fafa4df45a2dd60fdc893bdd455d4d8dd75b3ea72296dd02c85ebb98`;
- notebook size: `927,760` bytes;
- static validator: all checks pass;
- complete regression: `218 passed`;
- dev tasks cover `31f7f899`, `800d221b`, and `eee78d87`.

Versions 1 and 2 of the identical validated package were pushed at
`2026-11-01T21:25:22Z` and `2026-11-01T21:25:58Z`; version 2 is the current
lineage.
Scoring remains pending because the daily scoring slot is already consumed by
ref `57882265`.

## Remote dev result

Version 2 reached `KernelWorkerStatus.COMPLETE` at `2026-11-01T22:25:22Z`.
The downloaded dev output was structurally valid, but only two of the three
expected outputs were exact:

| Output | Remote dev |
| --- | --- |
| `31f7f899_0` | miss |
| `800d221b_0` | exact |
| `eee78d87_0` | exact |

The local `31f7f899` gain did not replicate in the four-worker remote run.
The remote log reports `Reload score: 5.0` and the rule/expert overlays did
not change these three outputs. Do not submit scoring from this dev run.

Machine receipt:

`research/ARC2_STAGED_LOO_DEV_V2_RECEIPT_20261102.json`
