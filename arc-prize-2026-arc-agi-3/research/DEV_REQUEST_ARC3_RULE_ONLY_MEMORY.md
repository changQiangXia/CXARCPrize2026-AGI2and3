# ARC3 matched dev request: rule-only memory

Prepared at `2026-10-29 10:55 Asia/Shanghai`.

## Pair

- Control: H71
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt`
- Treatment: H77
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-rule-only-memory`

## Single treatment

```text
ARC3_SLM_FULL_LEVELS=0
```

Memory remains enabled. Rules and successful action counts remain; action
traces and winning reasoning are removed.

## Local readiness

- candidate notebook SHA-256:
  `d72ac18d43c5cfca6efc372b6d702f4dbd87bfcb8edfedb796be96b020fb75b9`;
- validator executes the actual memory renderer and confirms only the intended
  content classes are removed;
- deployment audit and patched `ToolAgent` prompt rendering pass;
- launcher dry-run passes;
- full project regression: `635 tests` pass;
- no push, remote dev, or submission has occurred.

## Requested action

Approval phrase:

`批准 ARC3 scoring-prompt vs rule-only-memory matched dev，不提交`

Dry-run:

```bash
python -m src.push_arc3_matched_dev \
  --mode length-stub-scoring-rule-only-memory
```

Remote dev must remain limited to one matched pass on `dev_default_10`.
Competition scoring is not requested.
