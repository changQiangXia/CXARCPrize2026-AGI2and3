# ARC3 Deterministic Epistemic Lean Candidate

Recorded:

- UTC: `2026-10-25T06:21:00Z`
- UTC+8: `2026-10-25T14:21:00+08:00`

## Decision

Create a risk-reduced arm from the full epistemic candidate:

`kaggle_kernels/candidate_duck_memory_fork_retry_frontier_epistemic_lean/`

The default keeps every deterministic evidence/control mechanism and disables
the two learned priors:

```text
ARC3_EPISTEMIC_EFFECT_MODEL=0
ARC3_EPISTEMIC_CLICK_MODEL=0
```

This is a response to matched negative evidence, not a claim that fewer tools
automatically score better. The learned models remain embedded behind explicit
switches for future ablation.

## Why this arm

The deterministic stack has mechanism-level evidence:

- exact public transition ledger and bounded retrieval;
- role hypotheses tied to real motion evidence;
- goal hypotheses tied to transition IDs;
- hierarchical lookup above the action-only baseline;
- prediction-checked queues and reversible runtime guards;
- exact observed-history world-model verification.

The learned complete-game policies failed:

- Logistic effect highest-probability and random-veto;
- ExtraTrees high-specificity veto;
- component click reranking;
- goal-aware route-equivalence click reranking;
- scene-routed control/click fallback.

Keeping those priors on by default adds prompt/tool surface without a
complete-game gain. The lean arm removes that unproven default risk.

Static prompt delta:

| Surface | Full | Lean |
|---|---:|---:|
| enabled tools | `11` | `9` |
| rendered prompt chars | `2,437` | `1,991` |
| learned-prior instructions | `2` | `0` |

The lean default removes 446 prompt characters and both learned score tools.

## Default switches

| Switch | Default |
|---|---:|
| `ARC3_EPISTEMIC_CONTROLLER` | `1` |
| `ARC3_EPISTEMIC_ROLES` | `1` |
| `ARC3_EPISTEMIC_GOALS` | `1` |
| `ARC3_EPISTEMIC_ROUTING` | `1` |
| `ARC3_EPISTEMIC_SUPERVISOR` | `1` |
| `ARC3_EPISTEMIC_CANDIDATES` | `1` |
| `ARC3_EPISTEMIC_WORLD_MODEL` | `1` |
| `ARC3_EPISTEMIC_EFFECT_MODEL` | `0` |
| `ARC3_EPISTEMIC_CLICK_MODEL` | `0` |

## Artifact hashes

| Artifact | SHA-256 |
|---|---|
| Notebook | `f66994822d6f04563f7ba8121ccaae84402b133e506ab3bacc4ab22a5b29e03e` |
| Manifest | `d0db8f4fc84d5bc5047c59f01a54be49c438c442fe88894c451ace81c0c488d4` |
| Epistemic module | `0b831049a5efd701f117b20f99893d2c5e9896799ae22ffe2fa154ae43d42b77` |
| Embedded effect model | `10d749cab9e82fafd27fc1720270d5c5ebb1e9da55c39f0532870acaab305040` |
| Embedded click model | `bd39ca3b6ec8867dfec2f13bdcc395bab22f00e44a5f5b70d6d533b2eb7d9ea9` |

## Verification

- static candidate validator passes;
- deterministic tools installed;
- learned tools absent from the lean tool list;
- lean prompt omits both learned-prior instructions;
- sandbox role/goal/candidate/supervisor execution passes;
- no action or reset is executed by any helper;
- no remote dev, kernel push, submission, polling loop, or training.

## Promotion gate

This arm is local-ready but unmeasured. A minimal remote comparison should use
identical model, data, game set, pass duration, and scheduler:

`control` vs `deterministic epistemic lean` vs current `full`.

The lean arm has now also been added to the matched factorial itself:

`kaggle_kernels/epistemic_factorial/deterministic_lean/`

All six factorial arms pass static validation and the dynamic switch matrix.
Notebook hash for the factorial lean arm:
`f8f7657d6636f0c95b1af69d5a27439b7750d91843f1cbfcf73a140302e6fa12`.

Promotion still requires the existing `+1.0` mean paired RHAE, `+2` net levels,
positive game-cluster lower bound, no game losing two or more levels, and no
coverage/timeout/artifact regression.

Artifacts:

- `research/ARC3_EPISTEMIC_LEAN_READINESS.json`
- `research/ARC3_EPISTEMIC_LEAN_INTEGRATION.json`
- `kaggle_kernels/candidate_duck_memory_fork_retry_frontier_epistemic_lean/README.md`
