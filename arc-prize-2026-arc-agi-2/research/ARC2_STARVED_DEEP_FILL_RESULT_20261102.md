# ARC2 starved fill-only deep pass result

Recorded:

- UTC: `2026-11-01T17:51:14Z`
- UTC+8: `2026-11-02T01:51:14+08:00`

Status: `kill_starved_deep`

## Experiment

Pre-registered panel:

- tasks: `4e34c42c`, `abc82100`, `f560132c`;
- target outputs: `4e34c42c_0/1`, `abc82100_1`, `f560132c_0`;
- one worker, one A-pass deep decode;
- fill-only merge: change attempt 2 only when the current two attempts are
  identical;
- attempt 1 byte-frozen;
- public source: prvsiyan fill-only deep pass, min probability `0.1`,
  600 seconds per four views.

The first A pass completed all three tasks:

| Task | Elapsed | Timeout | Distinct deep candidates |
| --- | ---: | --- | ---: |
| `4e34c42c` | `235.3s` | no | 4 DFS batches |
| `abc82100` | `552.4s` | no | 4 DFS batches |
| `f560132c` | `406.6s` | no | 4 DFS batches |

## Result

Audit:

`research/ARC2_STARVED_DEEP_FILL_20261101.json`

SHA-256:

`2a2bb4ff5f77492b6893adddef42c1f27f9b226d9aeb20b005cf189857868437`

- control score: `0.0`;
- merged score: `0.0`;
- delta: `0`;
- gains: none;
- losses: none;
- attempt 1 changes: `0`;
- timeouts: `0`;
- all tasks terminal: yes.

`f560132c_0` was the only output whose attempt 2 changed. The deep candidate
was not the truth, so the change had no score effect. No target deep pool
contained the truth.

Telemetry SHA-256:

`5fdfcd9d72d20e8871a97e970a060a5c9b869551f43ac29ac342a46a7ae1b28b`

## Decision

Kill. Do not integrate the fill-only deep pass into the current candidate.
The mechanism passed safety and runtime coverage but failed the required
net-new-exact gate.

The first pass was complete and frozen before labels were opened. The later
tail pass would only write `.p2` artifacts that the pre-registered audit
excludes, so the job was terminated after the audit to release the GPU.

## Consequence

The next model-side attempt must add a genuinely new candidate family.
Changing another decoder threshold, reranking the same candidates, or running
the same TTT lineage more deeply is not supported by this result.
