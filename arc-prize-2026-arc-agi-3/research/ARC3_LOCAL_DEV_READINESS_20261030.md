# ARC3 local matched-dev readiness

Recorded:

- UTC: `2026-10-29T16:45:42Z`
- UTC+8: `2026-10-30T00:45:42+08:00`
- Competition: `arc-prize-2026-arc-agi-3`

## Decision

H70 and H71 are ready for one explicitly authorized matched dev run. No kernel
has been pushed, no remote dev has been run, and no scoring submission has been
made.

## Candidate pair

| Arm | Kernel | Notebook SHA-256 |
|---|---|---|
| Control H70 | `intoxicatinglips/arc3-memory-v3-length-stub-safe` | `6f18fa265630cea0d500a52f4877ceb8e1399609f30409530bc40c220fb4b3a4` |
| Treatment H71 | `intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt` | `97c9e8d6cac67e4969eb32fce562bae3783684c6c3c88c0676e94904d8a85fe8` |

The pair changes only one behavioral variable at a time:

1. H70 preserves the original scored memory-v3 memory, harness patch, model,
   scheduler, vision, and gameplay policy while adding startup hardening,
   length retry classification, and the dead-reasoning stub.
2. H71 preserves H70 byte-for-byte except for the title and the 550-character
   competition scoring/pacing system-prompt prefix.

## Scored-baseline identity

Directly checked original scored notebook:

- submission: `57567132`;
- public score: `30.23`;
- notebook SHA-256:
  `7aec70b7e32ba81d1cd69c85f3facad8ab158676b79fe1e034f487aa4b7f0faf`;
- solved-memory module SHA-256:
  `836d93c5f14fdfbbf24590068a0c4e1c40ae83e3f9b00d7869d64d006ccf9ba7`.

Both H70 and H71 are byte-exact to that notebook for:

- solved-memory module;
- embedded harness patch;
- gameplay policy spans.

## Verification

- `pytest -q`: `650 passed, 6 subtests passed`;
- H70 fail-closed validator: 33/33 checks;
- H71 fail-closed validator: 35/35 checks;
- H70-H79 deployment audit: all candidates pass;
- H71 prompt runtime: prefix starts the rendered system prompt and occurs once;
- matched-dev launcher dry-run: both arms pass without pushing.

Artifacts:

- `research/ARC3_MEMORY_V3_LENGTH_STUB_SAFE_VALIDATION.json`
- `research/ARC3_LENGTH_STUB_SCORING_PROMPT_VALIDATION.json`
- `research/ARC3_RESCUE_DEPLOYMENT_AUDIT.json`
- `research/ARC3_SCORING_PROMPT_RUNTIME_CHECK.json`
- `research/experiments/plans/arc3_length_stub_vs_scoring_prompt_dev_1p.json`

## Next action

After explicit authorization, run:

```bash
python -m src.push_arc3_matched_dev \
  --mode length-stub-scoring-prompt \
  --execute
```

Authorization phrase:

`批准 ARC3 length-stub-safe vs scoring-prompt matched dev，不提交`

This authorizes exactly two dev kernels and no competition scoring submission.

## Claim boundary

The local gate proves packaging, identity, activation, and safety checks. It
does not prove hidden-score improvement. The scoring prompt's published
`1.12 -> 1.43` evidence is a source-claimed single run on a different model,
and this competition has large run-to-run variance.
