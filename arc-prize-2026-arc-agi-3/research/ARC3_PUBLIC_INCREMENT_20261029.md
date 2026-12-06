# ARC3 public increment scan

Recorded at `2026-10-29 11:25 Asia/Shanghai`.

## Collection boundary

One bounded NVIDIA-skill refresh:

- discussions sorted by creation: one page of 50, no comment fetch;
- kernels sorted by latest run: one page of 50;
- no polling, kernel push, remote run, or scoring submission.

Cached discussion rows were updated but no new discussion appeared. The kernel
refresh added six rows. Only three recent kernels warranted source reads.

## Exact score checks

### `laimerbotrolenk/lb-score-31-21`

| Version | Public LB | Seen at |
|---:|---:|---|
| v1 | 30.58 | recent public version history |
| v2 | 31.21 | recent public version history |
| v3 | 28.09 | current source version |

The notebook calls itself "Adaptive Duck" and describes:

- bounded JSON observation memory;
- component-aware click points;
- uniform-cost/A* search;
- exact binary toggle solving;
- checks against observed transitions;
- action-by-action plan verification.

The source read confirmed reusable helpers for bounded search, grid routing,
XOR-toggle solving, observation notes, simulator checks, and a verified
executor that stops on first mismatch.

Evidence interpretation:

- v2 is a legitimate `31.21` public observation;
- v1 is only `+0.35` above our `30.23` baseline;
- v3 is `3.12` below v2 with largely the same presentation;
- version scores alone do not isolate any of the six mechanisms;
- the notebook itself states its local measurements cover integration and
  interface checks, not a full-model hidden score.

### `naileafalcon/arcmx`

The kernel has 93 versions but no numeric public score in the archive query.
Its latest version started after the scan. It is a large, highly encoded
heuristic agent. No score evidence supports adopting its architecture.

### `kai57sh/arc-agi3-vlm-test`

The best observed archived score is `0.12`; several versions score around
`0.06-0.10`, and the latest version has no public score. The optional local-VLM
hook is not competitive evidence and is rejected.

## Decision

No whole-notebook migration is justified.

Potential later transfer, behind current completion gates:

1. exact toggle/XOR helper when the model has explicitly measured button
   effects;
2. a small verified-executor wrapper that stops a plan on first observed
   mismatch;
3. reusable A*/BFS helpers only if traces show the model repeatedly
   reimplementing them.

These overlap substantially with H73 and the model's existing Python tool.
Adding them before H73 passes would create another multi-mechanism stack with
no attribution.

## Sources

- <https://www.kaggle.com/code/laimerbotrolenk/lb-score-31-21>
- <https://www.kaggle.com/code/naileafalcon/arcmx>
- <https://www.kaggle.com/code/kai57sh/arc-agi3-vlm-test>

Local read-only source cache:

`/root/.codex/skills/nvidia-kaggle-skill/data/notebooks/arc-prize-2026-arc-agi-3/`
