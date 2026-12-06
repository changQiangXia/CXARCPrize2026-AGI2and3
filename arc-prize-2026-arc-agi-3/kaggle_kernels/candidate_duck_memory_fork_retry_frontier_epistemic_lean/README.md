# ARC3 Deterministic Epistemic Lean Arm

This private candidate is the risk-reduced arm derived from
`candidate_duck_memory_fork_retry_frontier_epistemic`.

It keeps:

- frozen Franzen/Duck/Qwen serving;
- solved-level memory;
- level-1 early fork and one-shot retry;
- lossless evidence/playbook;
- prediction-checked queues and reversible runtime guards;
- deterministic object roles and competing goals;
- hierarchical lookup/routing and bounded candidate generation;
- advisory supervisor and observed-history world-model verifier.

It defaults off:

- `ARC3_EPISTEMIC_EFFECT_MODEL=0`;
- `ARC3_EPISTEMIC_CLICK_MODEL=0`.

The failed learned policies remain embedded behind explicit switches for a
future controlled ablation. They are not required by the default prompt or tool
set.

Build:

```bash
python3 -m src.build_arc3_frontier_epistemic_lean_candidate --force
```

Validate:

```bash
python3 -m src.validate_arc3_frontier_epistemic_candidate \
  --candidate kaggle_kernels/candidate_duck_memory_fork_retry_frontier_epistemic_lean \
  --output research/ARC3_EPISTEMIC_LEAN_READINESS.json

python3 -m src.verify_arc3_epistemic_lean_integration
```

The notebook filename intentionally matches the full epistemic candidate so the
existing static validator can audit all embedded modules and model hashes.

No remote dev, kernel push, submission, polling loop, or training is performed.
