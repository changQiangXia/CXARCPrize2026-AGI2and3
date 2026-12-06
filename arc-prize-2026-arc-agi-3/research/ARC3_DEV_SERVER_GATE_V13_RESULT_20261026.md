# ARC3 Dev Server Gate v13 Result

Recorded: `2026-10-26T19:33:49Z`

## Result

Kernel version 13 completed and passed the single-arm dev validator.

Runtime:

- exact NVIDIA RTX PRO 6000;
- 38 target shards and 2 draft shards;
- server ready after `621.071s`;
- benchmark released after a `624.054s` dev gate;
- 10 of 10 games produced clean records;
- no fatal log or trim-refresh exception;
- competition scoring was not submitted.

Behavior:

| Metric | Value |
| --- | ---: |
| Mean score | 71.34 |
| Median score | 72.32 |
| Completed levels | 61 |
| Fully completed games | 4 |
| Actions | 2,280 |
| Generated tokens | 1,490,153 |
| Context trims | 39 |
| Retrieval turns | 3 |

Per-game levels:

- `ar25`: 8/8
- `ft09`: 4/6
- `lp85`: 8/8
- `r11l`: 6/6
- `re86`: 5/8
- `sb26`: 8/8
- `sc25`: 5/6
- `tr87`: 4/6
- `tu93`: 7/9
- `vc33`: 6/7

## Evidence-loop status

- all 10 evidence metric files parsed;
- all evidence schema fields were present;
- retrieval was active (`3` retrieval turns);
- the trim-refresh config error did not recur;
- state-effect hints rendered 10 times;
- fact retention was not activated in this run.

This validates the telemetry-repair path, but it is still a single-arm result.
It does not by itself establish a score gain over another candidate.

## Decision

- accept v13 as the current healthy dev candidate;
- retain the dev-only server-ready gate;
- keep scoring unauthorized;
- use v13 as the control or treatment base for the next single-variable
  comparison, rather than continuing with the inert no-op guard.

Artifacts:

- run directory: `remote_outputs/arc3_dev_server_gate_v13_success`
- validation report:
  `research/ARC3_DEV_SERVER_GATE_V13_REPORT.json`
