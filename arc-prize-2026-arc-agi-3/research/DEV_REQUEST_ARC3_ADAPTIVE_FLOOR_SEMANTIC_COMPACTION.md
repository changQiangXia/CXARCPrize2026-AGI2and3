# ARC3 semantic-compaction matched dev request

Prepared at `2026-10-29 03:52 Asia/Shanghai`.

## Requested approval phrase

`批准 ARC3 dead-reasoning vs semantic-compaction matched dev，不提交`

## Exact pair

- control:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-dead-reasoning`;
- control notebook SHA-256:
  `e07a151ab2138daf804983db82ae61e3d82e1f66bd0f01445a99b77a3162c80e`;
- treatment:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-semantic-compaction`;
- treatment notebook SHA-256:
  `b2ddfa80b6064ef11285c4e941863649d8317b1bc7dad04a3c1691271e8637e1`;
- treatment notebook bytes: `667803`.

## Treatment

The treatment preserves H58 byte-for-byte except for the title and activation
cell. It enables the existing rolling-summary mechanism:

```text
ARC3_SUMMARY_INTERVAL_TOKENS=8192
ARC3_SUMMARY_TURN_CONTEXT=1
ARC3_DRAIN_STOP_AT_SUMMARIES=1
ARC3_SUMMARY_REPLACES_HISTORY=0
```

Normal context history is not immediately replaced. A usable summary becomes a
potential eviction boundary; failed summaries fall back to ordinary behavior.

## Evidence

- public discussion `752191`: four-game mean RHAE 9.24 for direct truncation
  versus 63.08 for summary compaction;
- same post warns of single-run noise, another model, and one replaced run;
- public S1 runs compact once every 6.3-6.9 actions;
- request-log growth at 8,192 gives a coarse proxy of 267-294 summary
  intervals per ten-game run, about 26.7-29.4 per game.

## Authorized scope if approved

- push the private treatment once;
- run one non-competition-rerun dev pass on the exact ten-game panel;
- monitor at intervals of at least 300 seconds;
- compare accepted/rejected summaries, prompt growth, actions, wall-clock,
  completed levels, and score.

Prepared paired auditor:

```bash
python -m src.audit_arc3_semantic_compaction_pair \
  --control <H58-run-dir> \
  --treatment <H59-run-dir> \
  --output <report.json>
```

## Prohibited

- No scoring submission or competition rerun.
- No automatic retry while queued or running.
- No summary interval change or summary-replaces-history variant under this
  request.
