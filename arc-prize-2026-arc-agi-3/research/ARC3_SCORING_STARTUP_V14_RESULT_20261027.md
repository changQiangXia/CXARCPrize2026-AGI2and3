# ARC3 Scoring Startup Hardening v14 Result

Recorded: `2026-10-27T18:07:50Z`

## Outcome

Kernel version 14 reached `COMPLETE` and passed all startup-hardening hard
checks.

Runtime:

- exact NVIDIA RTX PRO 6000;
- `[KA] startup keep-alive installed (2 edits)`;
- `[GW] start retry installed: attempts=4, pause=5s`;
- server ready after `2451.234s`;
- dev gate released the benchmark after `2454.157s`;
- 10 of 10 games produced clean records;
- no fatal or trim-refresh log error;
- no scoring submission was made.

Behavior:

- mean score: `72.26`;
- completed levels: `61`;
- fully completed games: `5`;
- actions: `2,314`;
- generated tokens: `1,400,086` in the benchmark summary;
- context trims: `41`;
- retrieval turns: `0`.

The evidence metric files and schemas were complete, but model retrieval was
inert in this run. This does not invalidate the startup hardening, but it
prevents claiming an evidence-retrieval activation.

## Decision

- accept the gateway, game-list, start RESET, warmup, and keep-alive changes;
- retain v14 as the current scoring-startup-hardened candidate;
- request separate explicit approval before any new scoring attempt;
- do not infer hidden-score improvement from the dev result.

Artifacts:

- run directory: `remote_outputs/arc3_scoring_startup_v14_success`
- validator report: `research/ARC3_SCORING_STARTUP_V14_REPORT.json`
