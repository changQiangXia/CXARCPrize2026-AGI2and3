# H78: Solved-Level Memory without Winning Reasoning

Registered at `2026-10-29 10:58 Asia/Shanghai`.

## Candidate

- Directory:
  `kaggle_kernels/arc3_length_stub_scoring_memory_no_reasoning/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-memory-no-reasoning`
- Control: H71
- Control notebook SHA-256:
  `97c9e8d6cac67e4969eb32fce562bae3783684c6c3c88c0676e94904d8a85fe8`
- Candidate notebook SHA-256:
  `517ef0129d21b5208f3778e86899fd11a4b410540a1c81e7507a2fbc47d35a7d`
- Candidate bytes: `621,024`

Single treatment:

```text
ARC3_SLM_REASONING_CHARS=0
```

Rules, action counts, and successful action traces remain. The prior turn's
winning reasoning tail is omitted.

## Why

This is the most conservative memory-content ablation. On the observed memory
blocks, removing reasoning lines cuts the block from a median of 5,225 to
2,987 characters and from 1,607 to 878 surrogate tokens. Aggregate memory
tokens fall by about `44.66%`.

H77 removes both reasoning and actions; H78 isolates reasoning while keeping
the action trace. It is therefore useful when H77 is inconclusive or loses.

## Action-trace transfer correction

An initial action-trace analysis accidentally carried the current sequence
across a level boundary. The corrected analysis resets at
`level_completed=true`.

Corrected results over 45 adjacent level transitions:

- first action match: `17.78%`;
- random first-action distribution baseline: `14.35%`;
- first-three position match: `14.81%`;
- first-30 position match: `14.56%`;
- current-prefix action-set overlap: `43.63%`;
- sequence similarity: `0.2395`.

The action trace therefore carries little ordered cross-level signal. H77's
removal of both actions and reasoning is the more plausible context reduction;
H78 mainly tests whether retaining actions has any residual benefit.

## Validation

The fail-closed validator executes the real memory renderer and confirms:

- only title cell `0` and activation cell `21` differ from H71;
- memory remains enabled and patches hooks;
- rules, action counts, and action traces remain;
- winning reasoning is absent;
- scoring, length retry, dead-reasoning behavior, metadata, and harness remain
  exact;
- no remote authority is present.

Evidence:

- `research/ARC3_LENGTH_STUB_SCORING_MEMORY_NO_REASONING_VALIDATION.json`
- `research/ARC3_ACTION_TRACE_TRANSFER_20261029.json`
- `research/ARC3_SOLVED_MEMORY_EXPOSURE_20261029.json`

## Evaluation

Plan:
`research/experiments/plans/arc3_scoring_prompt_vs_memory_no_reasoning_dev_1p.json`

Dry-run:

```bash
python -m src.push_arc3_matched_dev \
  --mode length-stub-scoring-memory-no-reasoning
```

H77 remains the first memory-content test. H78 is the next diagnostic if
H77 loses or is inconclusive.

No push, remote dev, or competition submission is authorized.
