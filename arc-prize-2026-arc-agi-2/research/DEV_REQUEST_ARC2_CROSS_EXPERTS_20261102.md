# ARC2 cross-expert dev request

Recorded:

- UTC: `2026-11-02T13:32:35Z`
- UTC+8: `2026-11-02T21:32:35+08:00`

Status: `superseded_by_safe_structural_semantic_candidate_no_push`

Candidate:

`kaggle_kernels/candidate_arc2_evgen_structural_cross_experts/`

Kernel:

`intoxicatinglips/arc2-evgen-structural-cross-experts`

Notebook SHA-256:

`a11cdcbb7782665a55dc82fbbc13ad73c98df8719c4edd5189ae01163992fd18`

Manifest SHA-256:

`73fed9a7024714db3b66b2afa0abb8248fec05c66774cfe6d69afcf895a26b4f`

## Why request dev

- exact scored Evgen V21 base;
- remote-dev-validated selector and sparse-expert family;
- frozen public-pool reference improves `34.8333 -> 39.8333`;
- versus the previous `37.3333` structural-sparse composite, the new package
  adds three outputs worth `+2.5` task units on the same frozen surface;
- seven net-new known exact outputs and zero known losses;
- seven independent panels are also zero-loss;
- pixel consensus and horizontal semantics each transfer to independent panels;
- static validation and full regression pass.

## Main risks to inspect

- 25 attempt-2 changes from the conservative guard;
- one public horizontal-semantics trigger and zero provided-test triggers;
- full 120-task A/B scheduler parity is not established.

## Approval boundary

No command below may run without explicit user approval. This request does not
authorize scoring.

```bash
cd /root/autodl-tmp/arc-prize-2026-arc-agi-2
kaggle kernels push -p kaggle_kernels/candidate_arc2_evgen_structural_cross_experts
```

Dev acceptance:

- terminal `COMPLETE`;
- `120` tasks / `172` outputs;
- both A/B pool counts present;
- attempt-1 changes `0`;
- every changed output exact;
- changed-wrong outputs `0`;
- no timeout, OOM, traceback, missing mount, or malformed grid;
- pixel-guard and horizontal diagnostics present.
