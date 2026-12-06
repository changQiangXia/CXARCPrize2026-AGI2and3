# ARC3 structured-summary matched dev request

> Status: rejected locally. The Qwen3-1.7B surrogate raised summary length
> by 61.97%, above the pre-registered 25% gate. Use H62 instead.

Prepared at `2026-10-29 04:09 Asia/Shanghai`.

## Requested approval phrase

`批准 ARC3 semantic-replacement vs structured-summary matched dev，不提交`

## Exact pair

- control:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-semantic-replacement`;
- control notebook SHA-256:
  `cd49f7231af26aece2735dcb0f089795fbc8bcc4ecd6d75b66d71542c008edcf`;
- treatment:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-structured-summary`;
- treatment notebook SHA-256:
  `c5648d47304bb2764c2c21da4214e14b46328189174fa9bf968e678ae64adbcf`;
- treatment notebook bytes: `671027`.

## Treatment

The treatment preserves H60 exactly except for one source patch and one
environment value. Summary requests receive a structured continuation contract:

- current level/action;
- verified mechanics with action evidence;
- refuted alternatives;
- unresolved hypotheses;
- active plan and next probes;
- counters, cooldowns, budget, irreversible state, and last outcome;
- explicit observation-versus-assumption separation.

## Evidence

- public S1 summary replacement with notes: mean RHAE 63.08;
- same setup without notes: mean RHAE 36.32;
- removing notes cost 26.76 mean RHAE;
- the source explicitly warns summaries must stand on their own because earlier
  history and summaries are discarded.

## Authorized scope if approved

- push the private treatment once;
- run one non-competition-rerun dev pass on the exact ten-game panel;
- monitor at intervals of at least 300 seconds;
- compare summary lengths/fields, replacement frequency, actions, wall-clock,
  completed levels, wins, and score.

Paired auditor:

```bash
python -m src.audit_arc3_semantic_compaction_pair \
  --control <H60-run-dir> \
  --treatment <H61-run-dir> \
  --require-replacement \
  --require-structured-summary \
  --output <report.json>
```

## Prohibited

- No scoring submission or competition rerun.
- No automatic retry while queued or running.
- No interval, replacement-policy, or field-list change under this request.
