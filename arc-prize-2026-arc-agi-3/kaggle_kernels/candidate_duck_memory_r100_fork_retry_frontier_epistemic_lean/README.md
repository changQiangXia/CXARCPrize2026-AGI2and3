# ARC3 R100 Epistemic Lean Memory Candidate

This private candidate is the single-variable R100 memory variant of
`candidate_duck_memory_fork_retry_frontier_epistemic_lean`.

The only behavioral change is:

```text
ARC3_SLM_REASONING_CHARS=100
```

The solved-level memory still keeps each level's rule and winning action tail.
It keeps only the final 100 characters of each reasoning tail.

## Public prompt audit

The audit uses the saved memory-v3 dev prompts, not a hidden or scored run.

- original mean memory-block size: `4,617.2` characters;
- R100 mean size: `3,022.4` characters;
- mean reduction: `34.5%`;
- original maximum: `5,522` characters;
- R100 maximum: `4,717` characters;
- maximum reduction: `14.6%`;
- full reasoning removal (M3): `43.8%` mean reduction.

The final 100 characters often contain a concrete plan, action budget, or
verification instruction. R100 therefore retains a compact end-of-reasoning
handoff while still crossing the pre-registered 30% reduction threshold.

## Claim boundary

R100 is a prompt-resource hypothesis, not a score result. It has no remote dev
or competition score. The 30.23 result belongs to memory-v3, not this candidate.

Build:

```bash
python3 -m src.build_arc3_memory_r100_epistemic_lean_candidate --force
```

Validate:

```bash
python3 -m src.validate_arc3_frontier_epistemic_candidate \
  --candidate kaggle_kernels/candidate_duck_memory_r100_fork_retry_frontier_epistemic_lean \
  --output research/ARC3_MEMORY_R100_CANDIDATE_READINESS.json
```

No kernel push, remote dev, competition submission, polling, or training is
performed.
