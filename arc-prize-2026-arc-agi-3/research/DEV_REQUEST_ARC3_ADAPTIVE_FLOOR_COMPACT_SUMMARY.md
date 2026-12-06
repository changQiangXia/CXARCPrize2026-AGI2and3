# ARC3 compact-summary matched dev request

Prepared at `2026-10-29 04:25 Asia/Shanghai`.

## Requested approval phrase

`批准 ARC3 semantic-replacement vs compact-summary matched dev，不提交`

## Exact pair

- control:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-semantic-replacement`;
- control notebook SHA-256:
  `cd49f7231af26aece2735dcb0f089795fbc8bcc4ecd6d75b66d71542c008edcf`;
- treatment:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-compact-summary`;
- treatment notebook SHA-256:
  `fe3edd8afaab98d79f9e578d801441c0929c395b2de2b5f5ca8f5e1f96a54f3d`;
- treatment notebook bytes: `670981`.

## Treatment

After a usable summary, H60 replaces prior history. H62 additionally asks the
summary call for 7-10 concise bullets covering seven continuation field classes,
without repetition or board dumps, under a 900-character target.

## Local surrogate evidence

Public Qwen3-1.7B, four controlled ARC3 histories, greedy decoding:

| Metric | Compact vs generic |
|---|---:|
| exact fact recall | `+10.56pp` |
| field coverage | `+7.14pp` |
| mean summary chars | `-11.55%` |

Original H61 was rejected because length rose 61.97%.

## Authorized scope if approved

- push the private treatment once;
- run one non-competition-rerun dev pass on the exact ten-game panel;
- monitor at intervals of at least 300 seconds;
- compare summary fields/length, replacement frequency, actions, wall-clock,
  completed levels, wins, and score.

Paired auditor:

```bash
python -m src.audit_arc3_semantic_compaction_pair \
  --control <H60-run-dir> \
  --treatment <H62-run-dir> \
  --require-replacement \
  --require-structured-summary \
  --output <report.json>
```

## Prohibited

- No scoring submission or competition rerun.
- No automatic retry while queued or running.
- No prompt interval or field-list change under this request.
