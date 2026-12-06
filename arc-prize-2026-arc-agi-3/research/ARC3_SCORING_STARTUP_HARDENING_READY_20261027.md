# ARC3 Scoring Startup Hardening Readiness

Recorded: `2026-10-27T16:28:50Z`

## Candidate

- kernel: `intoxicatinglips/arc3-agi-boys-cache-safe-playbook`
- next version: 14
- notebook bytes: 670095
- notebook SHA-256:
  `3ae94c18d8e68bd0db9eaa45678ba694b63dfa5ae33201b4f30bbd325250a67c`
- model profile and policy remain unchanged from v13.

## Scoring startup protection

- gateway readiness timeout: 600 -> 3600 seconds;
- competition game-list creation: up to 5 attempts;
- start RESET of every game: up to 4 attempts;
- warmup RESET: up to 3 attempts;
- startup keep-alive RESET every 540 seconds while server health is unavailable;
- analyzer initial grace: 3300 -> 9000 seconds;
- late gateway arrival cannot push games beyond the normal scoring end.

The KA solver edits are verified to match exactly once against the current
patched bundle. The generated KA and GW code compiles.

## Verification

- focused tests: `20/20` pass;
- base Python full suite: `513/513`;
- isolated Kaggle Python full suite: `513/513`;
- candidate static validator: pass;
- guard validator: pass;
- launcher scoring-hardening mode validates metadata;
- unauthorized execute remains fail closed;
- competition scoring remains unauthorized.

## Boundary

The dev panel cannot exercise Kaggle's live shared scorecard. It can verify:

- exact solver patching;
- KA and GW startup hardening installation;
- preflight/server-ready behavior;
- ten-game telemetry;
- absence of policy regressions.

Any later scoring attempt requires a separate explicit approval.
