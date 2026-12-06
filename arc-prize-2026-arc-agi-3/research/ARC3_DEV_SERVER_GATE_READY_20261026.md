# ARC3 Dev Server-Ready Gate

Recorded: `2026-10-26T18:32:32Z`

## Failure being addressed

v12 reached kernel `COMPLETE`, but the benchmark started while the model was
still loading. The server was still in `loading` after `2670s`, only shards
`34/38` had loaded, and all ten games exhausted analyzer retries with zero
generated tokens.

The experimental start policy therefore needs to separate cold-start time from
behavioral evaluation time.

## Dev-only gate

Generated candidate v13 now has:

- `ARC3_DEV_WAIT_FOR_SERVER=1` by default for non-competition reruns;
- a bounded wait of up to `SERVER_STARTUP_TIMEOUT` (`3300s`);
- fail-fast handling for server process exit or startup timeout;
- benchmark release only after `server_health.json` reports ready;
- `benchmark_release` telemetry recording gate enablement, wait time, and
  readiness;
- analyzer initial grace increased from `2400s` to `3300s`.

Competition reruns retain the existing nonblocking release policy. This change
is for dev measurement only.

## Candidate

- kernel: `intoxicatinglips/arc3-agi-boys-cache-safe-playbook`
- next version: 13
- notebook bytes: 661295
- notebook SHA-256:
  `efce65d7d538d1229dba718c14ffda63169c5c49cf9322297f673f92f9eb1692`
- profile: `agi_cache`
- no-op guard: off

## Verification

- focused gate/build/validator tests: pass;
- base Python full suite: `512/512`;
- isolated Kaggle Python full suite: `512/512`;
- candidate static validator: pass;
- guard validator: pass;
- launcher dry-run: pass;
- scoring remains disabled.

The next dev run remains unauthorized until the user explicitly approves it.
