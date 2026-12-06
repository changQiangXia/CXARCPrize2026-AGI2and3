# ARC3 Cache-Safe Noop Guard Dev Request

Recorded: `2026-10-26T08:41:00Z`

Updated: `2026-10-26T09:55:00Z`

## Status

Promoted as the next local enhancement candidate, frozen and **not authorized**
for push or scoring. Offline replay found only one potential full-frame guard
block across 111 recorded game files, so the candidate still requires a matched
Stage-0 activation/A-B check and makes no score claim. See
`research/ARC3_NOOP_GUARD_ENHANCED_FREEZE_20261026.json`.

## Proposed matched pair

Control:

- kernel:
  `intoxicatinglips/arc3-agi-boys-cache-safe-playbook`
- candidate:
  `kaggle_kernels/candidate_duck_agi_boys_cache_safe/`
- notebook SHA-256:
  `8e36353a80bdddfe96a92135b1476e78fbd1b104fe0ded32cab2ea4ef02f7d8b`
- `ARC3_NOOP_REPEAT_GUARD=0`

Treatment:

- kernel:
  `intoxicatinglips/arc3-agi-boys-cache-safe-noop-guard`
- candidate:
  `kaggle_kernels/candidate_duck_agi_boys_cache_safe_noop_guard/`
- notebook SHA-256:
  `fc72ea6eacb4180ee94a1a3492cf69f55eed5c9838a4ed0784f150afff6c1255`
- `ARC3_NOOP_REPEAT_GUARD=1`

The candidate and control differ only in title and profile cells `[0, 30]`.
Replacing the single no-op-guard value `1 -> 0` makes the profile cell identical
to the cache-safe parent.

## Scope

- one pass per arm;
- panel: `dev_default_10`;
- RTX PRO 6000;
- internet disabled;
- no competition scoring submission;
- no model training;
- no scheduler, concurrency, model, or serving changes;
- no retry unless a new explicit user instruction is received.

## Required safety checks

- both arms reach the analyzer and issue actions;
- `startup_preflight.json` reports the requested RTX and non-empty, complete
  target/draft shard graphs before heavy setup;
- control and treatment target/draft asset fingerprints match exactly;
- `server_health.json` reaches `ready`;
- generated tokens are positive and actions exceed warmup;
- all ten games produce valid records;
- no level-1 coverage regression;
- no game loses two levels;
- treatment exposes `known_noop` only for exact repeated failed state/action
  pairs;
- immediate override count never exceeds refusal count;
- a successful override removes the corresponding no-op record;
- per-game request logs must parse for both arms;
- control must contain no `known_noop` event;
- treatment activation/inertness is quantified rather than inferred from score;
- no timeout, first-action, telemetry, or artifact regression.

## Local evidence

- focused builder/validator tests: pass;
- guard behavior:
  - first matching no-op is blocked;
  - one immediate reissue is allowed;
  - third attempt is blocked again;
  - success clears the record;
  - level change clears all records;
  - mouse signatures canonicalize;
- full Kaggle Python suite: `506/506`;
- full base Python suite: `506/506`;
- static readiness:
  `research/ARC3_CACHE_SAFE_NOOP_GUARD_READINESS.json`.

## Authorization

```text
kernel_push_authorized=false
remote_dev_authorized=false
competition_submission_authorized=false
```

No kernel push or scoring submission has occurred.
