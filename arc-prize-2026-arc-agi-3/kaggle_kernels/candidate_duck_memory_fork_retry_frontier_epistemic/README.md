# ARC3 Goal-First Epistemic Frontier

Private local candidate built on
`candidate_duck_memory_fork_retry_frontier`.

Added mechanisms:

- functional object roles from exact observable translations;
- competing evidence-linked goal hypotheses;
- K4-to-K-1 action-effect backoff;
- deterministic scene-route priors;
- bounded object/action/effect inverted retrieval;
- bounded advisory candidate generation;
- non-autonomous phase supervision;
- exact-history replay verification for model-authored transition functions.
- a goal-agnostic immediate-effect prior trained on official-public
  counterfactual controls.
- a goal-agnostic click-target prior trained on official-public component
  counterfactuals.

The model, serving stack, memory, fork/retry logic, prediction gate, and runtime
guards remain frozen. No helper may execute an action or reset a game.

Current evidence is local only. Historical scored reference remains ARC3
`30.23`; this candidate has no remote dev or submission result.

Build:

```bash
python3 -m src.build_arc3_frontier_epistemic_candidate --force
```

Validate:

```bash
python3 -m src.validate_arc3_frontier_epistemic_candidate
python3 -m src.verify_arc3_epistemic_integration
```

Do not push the kernel without explicit user approval.
