# ARC3 Evidence-Loop Trim Fix v12 Result

Recorded: `2026-10-26T18:28:10Z`

## Outcome

Kernel version 12 reached `KernelWorkerStatus.COMPLETE`, but the run is a
functional cold-start failure:

- exact RTX PRO 6000 admission passed;
- target shards: 38;
- draft shards: 2;
- startup preflight passed;
- the model server never reached ready;
- final server health: `loading`, elapsed `2670.365s`;
- `serve.log` ended during target shard `34/38`;
- total model actions: one warmup action;
- generated tokens: zero;
- all ten games: zero levels, zero score;
- no competition scoring submission was made.

## What the fix verified

The v12 log contains no:

```text
EVIDENCE_LOOP trim refresh error ignored
```

The new config-contract fix therefore removed the previously observed trim
refresh exception.

However, no real analyzer turn occurred because the model server was not
ready. Consequently:

- context trims: zero;
- helper call sites: zero;
- retrieval turns: zero;
- playbook updates: zero.

This run cannot validate retrieval activation or candidate score behavior.

## Root cause

The target checkpoint loaded unusually slowly on this worker:

- 1-12 shards loaded within about five minutes;
- loading then slowed materially;
- shards 25-34 took roughly 18 additional minutes;
- shards 35-38 had not started when the dev window ended.

This is GPU-host storage/loading variance, not a trim-refresh or guard failure.
The control path intentionally releases the benchmark before server startup,
so a slow model load consumes the complete dev budget.

## Decision

- reject v12 for score comparison;
- retain the trim-refresh fix;
- do not submit scoring;
- do not rerun blindly on the same short dev window;
- the next dev design must wait for server ready and grant a post-ready
  evaluation window, or otherwise separate cold-start validation from
  behavioral evaluation.
