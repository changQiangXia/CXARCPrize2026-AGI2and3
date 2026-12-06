# ARC3 semantic-replacement matched dev request

Prepared at `2026-10-29 03:59 Asia/Shanghai`.

## Requested approval phrase

`批准 ARC3 semantic-compaction vs semantic-replacement matched dev，不提交`

## Exact pair

- control:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-semantic-compaction`;
- control notebook SHA-256:
  `b2ddfa80b6064ef11285c4e941863649d8317b1bc7dad04a3c1691271e8637e1`;
- treatment:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-semantic-replacement`;
- treatment notebook SHA-256:
  `cd49f7231af26aece2735dcb0f089795fbc8bcc4ecd6d75b66d71542c008edcf`;
- treatment notebook bytes: `668114`.

## Treatment

The treatment preserves H59 except for one switch:

```text
ARC3_SUMMARY_REPLACES_HISTORY=1
```

After a usable summary, the summarized history is replaced by the summary
request/reply pair. Failed, empty, or rejected summaries leave history
unchanged and fall back to normal behavior.

## Evidence

- public `persistgym` commit
  `a1d0e6195b64003b6554bffd68f3c88cb0ac9143`;
- summary trigger 175k in a 1,048,576-token context, ratio `0.166893`;
- public S1 runs made 120 compactions over 758 steps, one every 6.3 steps;
- public S1 mean RHAE 63.08 versus direct truncation 9.24 on four games;
- H59 uses an 8,192-token interval, projecting about 26.7 compactions per game,
  close to the public S1 rate of 30.

## Authorized scope if approved

- push the private treatment once;
- run one non-competition-rerun dev pass on the exact ten-game panel;
- monitor at intervals of at least 300 seconds;
- compare summary acceptance, history replacement, action throughput,
  wall-clock, completed levels, wins, and score.

Paired auditor:

```bash
python -m src.audit_arc3_semantic_compaction_pair \
  --control <H59-run-dir> \
  --treatment <H60-run-dir> \
  --require-replacement \
  --output <report.json>
```

## Prohibited

- No scoring submission or competition rerun.
- No automatic retry while queued or running.
- No interval or summary-prompt change under this request.
