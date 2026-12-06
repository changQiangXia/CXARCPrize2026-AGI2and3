# ARC2 D4 adapter promotion path

Recorded:

- UTC: `2026-11-01T03:25:00Z`
- UTC+8: `2026-11-01T11:25:00+08:00`

Status: `staged_gate_plan`

## Purpose

Prevent a trained adapter from being promoted solely because it is novel or
has low training loss. Promotion proceeds through independent, increasingly
expensive gates.

## Gate 1: eight-task screening

The new D4 adapter is compared against the frozen full-evaluation control pool
on the eight tasks used by the earlier adapter pilot.

Required:

- at least one net-new exact output under safe or confident-novelty merge;
- zero incumbent solved-output losses;
- control attempt 1 unchanged;
- all tasks terminal and no timeout;
- adapter raw pool differs from the incumbent;
- exact gains are not already present in the full base pool.

Failure means stop the D4 branch. Do not tune thresholds on the same eight
tasks.

## Gate 2: fixed 24-task test-shaped confirmation

Only a Gate-1 success may proceed to:

`research/arc2_nabidnur_sft_confirmation24/panel_manifest.json`.

Required:

- one or more net-new exact outputs;
- zero solved-output losses;
- all 24 tasks complete;
- no control or treatment timeout;
- valid 27-output submission schema;
- adapter hash and training manifest retained.

This is the main local-promotion gate because the 240 task pool was excluded
from adapter training and matches the scored-test output-count distribution.

## Gate 3: full-data shadow adapter

If Gate 2 passes, train a separate shadow adapter on all 1,000 public training
tasks while still excluding the 120 public-evaluation tasks.

Data:

- path:
  `/root/arc2_artifacts/datasets/arc2_nabidnur_full_d4/train.jsonl`;
- rows: `8,000`;
- eight D4 views;
- evaluation overlap: `0`;
- dataset SHA-256:
  `27231accfdcc30eed3aa16943b076fcb748933741f0d49f82cdd45269c1ef0d9`.

The full-data adapter cannot be validated on the 240 test-shaped tasks because
they are now part of training. It must instead use a fixed public-evaluation
panel that was not used for tuning this adapter family.

## Gate 4: candidate integration

Only after Gate 2, and preferably Gate 3, build a new immutable candidate:

- preserve base A+B attempt 1;
- adapter C only fills a shape-compatible attempt 2 under the fixed confident
  novelty rule;
- Astra remains last and fail-open;
- no task-ID dispatch;
- adapter dataset, hash, notebook hash and metadata hash are pinned;
- static validator and complete regression pass.

No Kaggle push, dev run or scoring submission follows automatically. Each
external action still requires the user's explicit approval.

## Rejection rules

Reject without further threshold tuning if:

- the adapter loses an incumbent solved output;
- only changes are near misses rather than exact new candidates;
- adapter pool gains are entirely contained in the base pool;
- the identical adapter family fails the next independent panel;
- any arm times out or omits tasks;
- the gain cannot survive a task-disjoint merge rule.

## Current state

The D4 corpus adapter training and artifact audit are complete. Gate 1 is
running.
