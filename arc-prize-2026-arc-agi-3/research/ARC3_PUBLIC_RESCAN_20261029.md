# ARC3 Public Rescan

Recorded at `2026-10-29 09:15 Asia/Shanghai`.

## Scope

Read-only search of the locally cached NVIDIA Kaggle discussion database. The
cache contains 148 ARC3 discussions through `2026-10-28`. No Kaggle API poll,
kernel run, submission, or upload occurred.

## Actionable evidence

### 1. Scoring and pacing prompt

Discussion `743060` reports a bundled scoring-formula and wall-clock pacing
prompt changing one hidden run from `1.12` to `1.43` on Qwen3.8-27B FP8.
The level-score formula and budget wording are concrete. This is source-claimed
single-run evidence on a different model.

Action:

- H71 adds only the 550-character prompt to H70;
- no temperature, context, archetype, or other co-treatment is added.

### 2. Startup readiness remains a first-class failure mode

Discussion `753007` reports:

- older Duck/Franzen notebooks use a 720-second server-start deadline;
- recent Flash-Next mounts became ready around 700-760 seconds;
- starting games after the deadline produced 0.00 in roughly 35-40 minutes;
- raising the deadline recovered one run to about 29.

Discussion `753489` separately reports stock Franzen M2 plus a 90-minute
server wait at `26.16`.

Our H70/H71 already contain:

- `ARC3_SERVER_STARTUP_TIMEOUT_S=3300`;
- gateway wait `3600s`;
- game-list retry `5`;
- start-RESET retry `4`;
- health-aware keepalive `540s`;
- warmup RESET retry.

These protections remain byte-exact in H71.

### 3. More streams and hard stall cutoffs regress

Discussion `750885` reports two identical Franzen M2 runs at mean
`47.30/48.92`, with per-game difference SD `24.0`. Seven of 25 games differed
by more than 20 points.

The same controlled report finds:

- 14 active streams: mean `29.90` versus `47.30`, 7 wins versus 17;
- terminating a level after 110k tokens: `-9.1`, with 10 wins, 11 losses,
  4 ties;
- tokens spent after a game's last level-up were 19.3%, but some later
  level-ups still occurred after large gaps.

Action:

- keep the public AGI Boys ten-stream scheduler;
- keep no hard per-level token stop;
- do not treat the favorable ten-game dev panel as a hidden-score estimator.

### 4. No new source release beats the current online baseline

Discussion `753447` releases an entry-lifecycle wrapper reporting `27.05`.
This is below the memory-v3 `30.23` observation. Its lifecycle supervision
overlaps protections already present in H70/H71 and does not justify replacing
the policy base.

## Negative evidence

The `743060` write-up also reports:

- context `32k -> 64k` plus a 4096 output cap: `1.20`;
- temperature `0.6 -> 0.3`: `0.95`;
- fixed game-archetype playbook: `1.54`, below its pre-registered line.

These are not added to H71. In particular, lower temperature and premature
archetype classification reduce exploration and can lock an agent into a wrong
early hypothesis.

## Decision

Priority order for the next local/remote evidence:

1. H70 versus H71 scoring/pacing prompt as a one-variable matched pair;
2. H68 summary branch only after the expanded local checkpoint evaluation;
3. keep startup hardening, ten streams, and no hard stall cutoff fixed;
4. continue enlarging local checkpoint and rare-event samples instead of
   increasing remote polling or repeated scoring runs.

H71 validation, deployment audit, and launcher dry-run pass. No remote action
or submission is authorized.

## Sources

- `https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/743060`
- `https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/750885`
- `https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/753007`
- `https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/753447`
- `https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/753489`
