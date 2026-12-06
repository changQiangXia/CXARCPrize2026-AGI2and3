# ARC2 local candidate-generator screen

Recorded:

- UTC: `2026-11-01T19:07:01Z`
- UTC+8: `2026-11-02T03:07:01+08:00`

Status: `pre_registered_before_arm_results`

## Question

Which of three local, non-regressive candidate-generation changes can produce
an exact output outside the frozen base candidate pool?

The selector space is already saturated. This screen changes what candidates
are generated rather than another threshold over the same Qwen likelihoods.

## Fixed screen panel

Panel:

`research/arc2_adapter_tail_public16/panel_manifest.json`

Tasks:

```text
8f3a5a89
31f7f899
332f06d7
800d221b
```

The four tasks are a fixed subset of the previously frozen 16-task public
evaluation panel. They cover two development cases for adapter novelty, one
confident base error, and one output whose exact grid exists only at base rank
4. No labels are passed to any generator.

## Arms

### 1. Full-data D4 adapter

- adapter:
  `/root/arc2_artifacts/models/arc2_nabidnur_full_d4_steps2000_rank256`;
- training data excludes all 120 public-evaluation tasks;
- adapter can change only `attempt_2`;
- require base top-1 support at least `75%`;
- require adapter top-1 to equal the primary top-1;
- candidate must be absent from the complete base pool and shape-compatible.

### 2. Per-task leave-one-demonstration-out TTT

For every visible demonstration, hold it out once, keep the remaining
demonstrations as context, and use the held-out visible output as the
completion. Add one D4/colour-permutation augmentation block per held-out
demonstration to the ordinary 128-sequence TTT corpus.

- change only `attempt_2`;
- candidate must be absent from the base pool and shape-compatible;
- same 75% support gate.

### 3. Verified Python-program agent

- model: local `Qwen2.5-Coder-7B-Instruct`;
- four sampled Python `transform` programs per task;
- execute every program in a timeout-bounded subprocess;
- accept only programs reproducing every demonstration exactly;
- use an output only when at least two verified programs agree;
- candidate must be outside the frozen base pool.

## Kill gate

An arm is killed on this screen unless it has:

1. at least one exact output outside the frozen base pool;
2. zero known exact-output losses;
3. byte-identical `attempt_1`;
4. all four tasks terminal;
5. no timeout;
6. valid schema.

An arm that passes advances to the full frozen 16-task panel before any
candidate integration. An arm with zero raw exact coverage is stopped without
threshold tuning on these four tasks.

## External authorization

No kernel push, dataset upload, dev run, scoring submission, or other external
write is authorized by this screen.
