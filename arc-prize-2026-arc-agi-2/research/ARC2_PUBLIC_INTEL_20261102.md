# ARC2 public intelligence refresh

Recorded:

- UTC: `2026-11-01T17:50:00Z`
- UTC+8: `2026-11-02T01:50:00+08:00`

## Scope

One bounded public refresh was performed after the existing cache reached
2026-10-30/31:

- local kernel DB: 126 competition kernels;
- local discussion DB: 131 discussions;
- one CLI kernel listing page containing the latest 100 rows;
- no repeated polling;
- no external submission, push, upload, or public write.

## Sources examined

| Source | SHA-256 | Decision |
| --- | --- | --- |
| `bakuyilang/arc-agi-2-solver-stdlib-cpu-offline-20261025` | `3e65e341b73b808bf58c4eaef3e251daefd43004f8625c6256b030b200460e6a` | Keep only the audited object-remap programme bank. Depth 3 and one-step primitive sweeps added no unique test-shaped output. |
| `vigneshalugunulla/arc-prize-2026-symbolic-synthesizer-v2` | `d07beef46c6b2420e8659e4f7790360f5743c3381226a2c0f6e63959c7e2632c` | Reject. 24 outputs had either-attempt exact answers, but only 8 had exact-program descriptions and the unique combined gain was zero. |
| `candiceevawilliams/arc2-demonstration-consistency` | `c829c38cb2175b611a9ec5c6299f448ccbdc87ed2a2ea1ef6d0e71bcd0248652` | Reject standalone demo-consistency reranking. |
| `candiceevawilliams/arc2-a-correct-answer-is-not-a-better-demo` | `cb4277638472fa8740e279dce6513d38f8f39d62be4288a115fcfd102e04b401` | Full public evidence: base DC 3W/12L, TTT DC 2W/5L, independent checker OL 1W/5L. |
| `candiceevawilliams/arc2-dc-indep-checker` | `5a4383413a3cf8ab9432b51fba7c24672c13aa8015cd3eab451214df9821e50e` | The blind spot is not specific to the generator model. Reject as a safe selector. |
| `candiceevawilliams/arc2-dc-label-control` | `dcf90446b17d909b18f42c3b3640e0fff6c96494cac716ad54ab38fd00562cb9` | Useful validity control; no selection gain. |
| `dalezhong/decision-relevant-solver-reconfiguration` | `bfde9144f2095b5708636c29e08e0072f0c6007dce0551728926891537acb968` | Cross-family P4 is identity on real ARC; reject as a real-ARC score lever. |
| `yangkuangou/arc-agi-2-copyable-program-search-atlas` | `b8f959105d81c2d6453892ab0b8e0fb01b48116b922e70036fa056ee404ee9d3` | Educational simple baseline; its outputs are subsumed by the rule portfolio. |
| `cosmorin/why-1-is-1-arc-agi-2-gap-analysis` | `0cbbacdb8e068c6eec0f01d51a5ad494515ea51f11a1e8a2e0b9e5d68c7e81e5` | Confirms that public inference tweaks plateau near 30; schedule and data scale dominate the frontier gap. |
| `woguoat/arc2-nvarc-trm-evidence` | `ab2cee01008e850108e3f414c214b5629a37120af98c34a9e148fcbf97aabb64` | TRM remains a candidate-generation experiment, not a selector fix; prior local TRM screen was zero-exact. |
| `tomdupuis24/arc-agi-2-frozen-learner` | `96fadae5b9bcefc73b5d369580dc43993538fb1e15b1b7ec47212c055cd29d95` | K2 frozen learner was already killed locally: zero exact outputs and weak ranking. |
| `vanductan/arc-agi-2-candidate-dump` | `dd19f622e24c7fd3f5e10935e0a06256f9ace6d44a271e68e96bc3d0cce7713d` | Contains the task-adapted/base demo-swap verifier and candidate dump; the existing 172-output replay kills attempt-2 use (7 losses, 2 gains). |

The mathematically safe duplicate-only version was also tested. S0's two
attempts are already distinct for every one of the 172 outputs, so DC-TTT,
DC-base and agreed-challenger fills change zero slots and gain zero.

## Actionable result

The only new rule-side mechanism that survived a full audit is the object
move/recolour programme family. It adds `342dd610_0` with:

- test-shaped `81 -> 82` exact outputs;
- `75 -> 76` fully covered tasks;
- task-normalized floor `31.25 -> 31.6667`;
- full training `346/346` exact and wrong `0`.

See `research/ARC2_OBJECT_REMAP_UNION_20261102.md`.

## Score-climb transfer

The relevant cross-case lesson is the metric tail, not another general
classifier:

- hard exact-match scoring rewards preserving already-correct answers;
- a programme family is admissible when the verifier proves every training
  fit and the output is unique;
- candidate selection should be nonregressive in an already-occupied slot;
- another likelihood threshold is low-value when the selector's public
  headroom is already exhausted.

The new candidate therefore extends coverage first and keeps `attempt_1`
frozen.

## Next high-value direction

Model candidate generation remains the bottleneck. The pre-registered
fill-only deep pass completed with zero net-new exact outputs, zero losses
and zero attempt-1 changes, so it was killed. Any next model-side experiment
must clear:

- one net-new exact output;
- zero incumbent losses;
- unchanged `attempt_1`;
- all tasks terminal with no timeout.

Anything weaker is killed rather than folded into the candidate.

## 2026-11-02 Guoxiang perfpatch check

One additional public source was pulled:

`guoxiangwangs/arc-agi2-lb33-89-perfpatch-v3-envrepair`
(SHA-256 `ce71da45cc2ff271f8614b9c38779aaee0cce4d9383206a826ddb938b3fd6df9`).

It is an environment-repair/perfpatch fork of the 33.89 lineage: the source
has the same loader/decoder/solver shape and no new TTT, symbolic, postprocess,
or candidate-generation mechanism. It does not provide a migration lever
beyond the exact-source Koushik baseline already audited.

## 2026-11-02 11:13 UTC bounded discussion refresh

One latest-created discussion page (`30` rows, comments skipped) was fetched
through the NVIDIA skill cache. One new item was found:

`754830` `Please let last submissions through! + Deadline Solution`.

It concerns queue and deadline handling, not candidate generation,
validation, or postprocessing. It contains no notebook, score receipt, or
independently reproducible technical lever, so no candidate change was made.

## 2026-11-02 12:00 UTC symbolic-source follow-up

Two newly checked public notebooks claim gains above the 33.89 lineage. Their
symbolic components were audited separately on the public evaluation and on
the provided train-derived test-shaped sample.

### Three-pass adaptive controller plus certified LOO DSL

Source:

`sushanthtiruvaipati/arc-agi-2-triple-pass-nvarc-sota-35-9-lb`

The title claims a `35.9` score, but the notebook contains no result receipt or
independent per-task evidence for that number. Its standalone
`symbolic_loo.py` pre-pass was run with its published `0.12 s/task` budget:

| Split | Tasks | Runtime | Train-consistent | LOO-verified | Method |
| --- | ---: | ---: | ---: | ---: | --- |
| public evaluation | 120 | 15.39 s | 0 | 0 | all fallback |
| transformed stress | 4 | 0.51 s | 0 | 0 | all fallback |
| targeted two-seed | 4 | 0.51 s | 0 | 0 | all fallback |
| provided test-shaped sample | 240 | 44.40 s | 23 | 18 | 20 outputs |

On the 18 verified test-shaped tasks, 19/20 output predictions were exact and
one was wrong. All 19 exact outputs are already present in the audited
`82`-output exact-rule union, so the symbolic pre-pass adds zero net-new
test-shaped coverage. It also fired on zero ARC2 public-evaluation and zero
independent stress outputs. The `35.9` claim is therefore not evidence for this
component, and it is not promoted into the finalist.

Artifacts:

- `research/ARC2_PUBLIC_SYMBOLIC_LOO_EVAL_PREDICTIONS_20261102.json`;
- `research/ARC2_PUBLIC_SYMBOLIC_LOO_TESTSHAPED_PREDICTIONS_20261102.json`;
- `research/ARC2_PUBLIC_SYMBOLIC_LOO_STRESS_PREDICTIONS_20261102.json`;
- `research/ARC2_PUBLIC_SYMBOLIC_LOO_TARGETED_PREDICTIONS_20261102.json`.

### Strictly monotonic geometric program injection

Source:

`yuvrajlamba01/arc-agi2-sota-33-89-plus-cognitive-solver`

Its `Arc2SymbolicSolver.solve_verified_geometry` produced three exact public
evaluation outputs:

- `0934a4d8_0`;
- `36a08778_0`;
- `36a08778_1`.

All three are already exact in the incumbent neural/Astra path, and the source
only injects into missing or duplicate slots. It produced zero verified tasks
on the provided test-shaped sample. Net public or test-shaped gain is therefore
zero. The implementation is useful as a fail-open timeout fallback, but it does
not support the title's `33.89+` claim.

### Independent 31.11 reimplementation

The 151-vote `junaid512/arc-agi-31-11` source is an independently written
Qwen/TTT/DFS implementation with a different decoder and starter, not a new
frontier mechanism. Its public score is below all retained Qwen lineages and it
contains no symbolic, adapter, or structural overlay. No migration is retained.

### Synthetic-data global adaptation evidence

`dmitriigluzdov/fine-tuning-nvarc-with-six-added-layers` reports controlled
global adaptation on a 342,049-example mixture:

| Frozen model | Familiar rules /120 | Held-out families /372 | Public evaluation /172 | Public LB |
| --- | ---: | ---: | ---: | ---: |
| base NVARC | 27 | 83 | 17 | 30.83 |
| LoRA adapter | 76 | 106 | 18 | 27.92 |
| six-layer block expansion | 69 | 108 | 17 | 29.17 |

This is the strongest public evidence that global synthetic-data adaptation can
increase broad held-out-family recall without reliably raising the exact-match
LB score. It supports keeping the private adapter as a candidate-diversity
branch behind a nonregressive selector, while rejecting a wholesale replacement
of the scored base checkpoint. The source also reports informal same-code
leaderboard variability of about `+/-2-4` points.

### Half-cost dual-pass source

`luxluxshan/arc2-nvarc-v1` is a genuinely different scheduling arm:

- 64 TTT sequences and 8 decoded views per pass;
- two independent A/B seed pools;
- cheap-first ordering and separate catch-up budget;
- source-reported identical-notebook runs of
  `29.7 / 31.8 / 26.9 / 32.2 / 31.4`, plus longer runtime observations at
  `33.89` and `35.97`.

The notebook SHA-256 is
`4886c34bfbf38ca8e919b66e83d4b05b3d1844c1bcf15187e79a729365d46a61`.
It is archived under `research/public_refresh_20261102/lux_nvarc/` and is being
tested as a local A/B schedule challenger. The reported long-run scores are
source claims, not a stable expected value.
