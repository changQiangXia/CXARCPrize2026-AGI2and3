# ARC3 matched dev request: memory without reasoning

Prepared at `2026-10-29 11:00 Asia/Shanghai`.

## Pair

- Control: H71
- Treatment: H78
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-memory-no-reasoning`

Single treatment:

```text
ARC3_SLM_REASONING_CHARS=0
```

Solved-level rules, action counts, and action traces remain; the winning
reasoning tail is omitted.

## Readiness

- candidate SHA-256:
  `517ef0129d21b5208f3778e86899fd11a4b410540a1c81e7507a2fbc47d35a7d`;
- actual renderer check confirms action trace remains and reasoning is absent;
- deployment audit, runtime prompt render, and launcher dry-run pass;
- no push, remote dev, or scoring has occurred.

## Requested use

This is the conditional second memory-content diagnostic. Approve only if H77
loses or is inconclusive:

`批准 ARC3 scoring-prompt vs memory-no-reasoning matched dev，不提交`

Dry-run:

```bash
python -m src.push_arc3_matched_dev \
  --mode length-stub-scoring-memory-no-reasoning
```
