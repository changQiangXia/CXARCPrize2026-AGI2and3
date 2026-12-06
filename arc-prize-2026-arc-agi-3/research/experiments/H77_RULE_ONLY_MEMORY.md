# H77: Rule-Only Solved-Level Memory

Registered at `2026-10-29 10:51 Asia/Shanghai`.

## Candidate

- Directory:
  `kaggle_kernels/arc3_length_stub_scoring_rule_only_memory/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-rule-only-memory`
- Control: H71
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt`
- Control notebook SHA-256:
  `97c9e8d6cac67e4969eb32fce562bae3783684c6c3c88c0676e94904d8a85fe8`
- Candidate notebook SHA-256:
  `d72ac18d43c5cfca6efc372b6d702f4dbd87bfcb8edfedb796be96b020fb75b9`
- Candidate bytes: `621,062`

The only behavioral treatment is:

```python
os.environ["ARC3_SLM_FULL_LEVELS"] = "0"
```

Solved-level memory remains enabled. Rules and per-level action counts remain.
The successful action trace and winning reasoning tail are no longer rendered.

All other cells are byte-exact, including the memory module, scoring prompt,
length-retry patch, dead-reasoning stub, model, scheduler, vision, harness
patch, and startup hardening. Summary and adaptive control remain disabled.

## Why

The measured memory block is around 1,607 surrogate tokens at the median.
Rule-only rendering reduces it to around 526 tokens, a `66.35%` aggregate
token reduction, without removing the compact statement of what worked.
Among the 22 distinct observed blocks, 87/93 rule-line instances state a
concrete goal/control/level mechanic; only six are `not stated`. Exact
deduplication leaves 51 distinct rules, 50 of them concrete.

This creates three increasingly aggressive memory policies on the same H71
base:

| Arm | Rule | Action count | Action trace | Winning reasoning |
|---|---:|---:|---:|---:|
| H71 | yes | yes | yes | yes |
| H77 | yes | yes | no | no |
| H76 | no memory block | no | no | no |

The experiment distinguishes two plausible failure modes:

- full memory may anchor the model to a previous layout or action sequence;
- complete memory-off may discard a useful cross-level rule.

H77 is the mechanistic midpoint; H78 is the more conservative
reasoning-only ablation.

Corrected transfer analysis further supports removing the trace. Across 45
adjacent level transitions, the previous level's last-30 trace matches the
next level's first action `17.78%` versus a `14.35%` action-frequency
baseline. The first-30 positional match is `14.56%`; action-set overlap is
high but ordering does not transfer.

`research/ARC3_ACTION_TRACE_TRANSFER_20261029.md`

## Validation

The fail-closed validator passes and confirms:

- only title cell `0` and memory activation cell `21` differ from H71;
- memory remains enabled and the installer patches hooks;
- `MemoryConfig.full_levels == 0`;
- the rendered block retains `Your rule` and the successful action count;
- rendered action traces and winning reasoning are absent;
- scoring, length retry, and dead-reasoning behavior are unchanged;
- metadata, RTX profile, BYOD digest, and offline scope are exact;
- no push, dev, or submission authority is granted.

Evidence:

- `research/ARC3_LENGTH_STUB_SCORING_RULE_ONLY_MEMORY_VALIDATION.json`
- `research/ARC3_SOLVED_MEMORY_EXPOSURE_20261029.json`
- `research/ARC3_RESCUE_DEPLOYMENT_AUDIT.json`

## Evaluation

Plan:
`research/experiments/plans/arc3_scoring_prompt_vs_rule_only_memory_dev_1p.json`

Dry-run:

```bash
python -m src.push_arc3_matched_dev \
  --mode length-stub-scoring-rule-only-memory
```

The first stage is one matched pass on `dev_default_10`. Primary endpoint is
paired official per-game score. Completed levels, full wins, actions, tokens,
context trims, and wall clock are safety/supporting endpoints.

## Status

Locally ready. H77 should be considered only after H71 has enough evidence to
serve as a stable control. It is a sibling of H76, not a stack. No push,
remote dev, or competition submission is authorized.
