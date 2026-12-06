# H71: Length/Stub Safe plus Scoring/Pacing Prompt

Registered at `2026-10-29 09:15 Asia/Shanghai`.

## Candidate

- Directory: `kaggle_kernels/arc3_length_stub_scoring_prompt/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt`
- Control: H70
  `intoxicatinglips/arc3-memory-v3-length-stub-safe`
- Notebook SHA-256:
  `97c9e8d6cac67e4969eb32fce562bae3783684c6c3c88c0676e94904d8a85fe8`
- Notebook bytes: `620,816`

H71 preserves H70 byte-for-byte except for the title and one activation-cell
addition:

```python
os.environ["ARC3_SYSTEM_PROMPT_PREFIX"] = (
    "Competition scoring and pacing:\n"
    "- Completed levels score approximately "
    "`(human_baseline_actions / your_actions)^2 * 100`, capped at 115; "
    "later levels are weighted more heavily. RESET also consumes one action.\n"
    "- Probe only until the mechanic is identified. Then commit to the shortest "
    "reliable sequence and batch steps whose effects you can verify.\n"
    "- Use `time_remaining_seconds` when present to pace the per-game wall-clock "
    "budget. If several distinct hypotheses have failed, change the hypothesis "
    "class instead of repeating near-identical attempts.\n"
)
```

The exact prompt is 550 characters. Summary, adaptive control, model,
scheduler, solved-level memory, vision, guards, startup lifecycle protections,
and the embedded harness patch are unchanged.

## Evidence

Public discussion `743060` reports a bundled scoring-formula and budget-pacing
prompt changing one hidden run from `1.12` to `1.43` on Qwen3.8-27B FP8.
Evidence class is source-claimed single-run evidence, and the model differs from
the submitted Flash-Next candidate.

The same write-up reports negative results for:

- context `32k -> 64k` plus a 4096 output cap;
- temperature `0.6 -> 0.3`;
- a fixed game-archetype playbook.

Those three mechanisms are not added.

## Validation

All 31 fail-closed checks pass:

- H70 notebook hash unchanged;
- candidate matches the deterministic builder;
- only title and activation cell `22` differ;
- scoring prefix assignment occurs once and embeds the exact prompt;
- public AGI Boys v83 `setup_env` block remains byte-exact;
- H70 length patch and dead-reasoning stub remain exact;
- summary and adaptive control remain absent;
- solved memory, harness patch, and gameplay policy spans remain byte-exact;
- all code cells compile and the notebook is valid nbformat;
- competition/private/offline/RTX/pinned-BYOD metadata is exact;
- no competition submission call or remote authorization exists.

A patched local `ToolAgent` rendering check executes H71's activation cell and
confirms the exact 550-character scoring prompt begins the rendered 13,750
character system prompt and occurs once. Raw evidence:
`research/ARC3_SCORING_PROMPT_RUNTIME_CHECK.json`.

## Matched evaluation

Control: H70.

Treatment: H71.

Plan:
`research/experiments/plans/arc3_length_stub_vs_scoring_prompt_dev_1p.json`.

Launcher dry-run:

```bash
python -m src.push_arc3_matched_dev --mode length-stub-scoring-prompt
```

The dry-run passes and reports both arms as ready. It performs no Kaggle action.

Primary metric is paired mean official per-game score on `dev_default_10`.
Completed levels, full wins, actions, tokens, context trims, and wall clock are
supporting and safety endpoints. Reject if an incumbent full win or two or more
completed levels are lost, or if any systemic startup/worker failure occurs.

## Status

Ready for a future explicit dev approval. No push, remote dev, or competition
submission is authorized.
