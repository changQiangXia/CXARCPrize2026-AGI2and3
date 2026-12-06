# ARC3 memory-v3 vs adaptive-floor matched dev request

- Recorded at: 2026-10-29 01:11 Asia/Shanghai (UTC+8)
- UTC equivalent: 2026-10-28T17:11Z
- User decision: `批准 ARC3 original memory-v3 vs exact adaptive_floor matched dev，不提交`

## Authorized remote scope

Exactly two private kernels may be pushed and run once as non-submission dev:

| Arm | Kernel | Notebook SHA-256 | Bytes |
| --- | --- | --- | --- |
| Control | `intoxicatinglips/arc3-memory-v3-startup-hardened` | `fb16f76667f120f566e6419095739a24156989d22e465e7f68fd41721a73e5e1` | 615307 |
| Treatment | `intoxicatinglips/arc3-memory-v3-adaptive-floor` | `696f82dd71b34a79c4a77317e20ca06f39e13976e7b4e028008bcdc950910c26` | 664702 |

The matched comparison isolates one treatment: bounded per-agent adaptive
context, image scale, and drain allocation. Both arms retain the original
memory-v3 solved-memory module, harness patch, prompts, vision settings,
scheduler, ten streams, guards, model configuration, and startup hardening.

## Prohibited in this approval

- Do not create or submit a competition scoring submission.
- Do not run `kaggle competitions submit ...`.
- Do not push or run the older posterior adaptive-floor candidate.
- Do not treat the ten-game dev result as a hidden score or finalist-selection
  score.
- Do not use this approval for an unlisted kernel or a further version without
  fresh user approval.

## Local gates completed

- Deterministic builder reproduced the treatment exactly.
- Control and treatment preserve memory and harness patch byte-for-byte.
- Gameplay policy environment spans are exact.
- Treatment changes only the title and inserts four cells in total.
- Inserted cells are breaker module, original-method capture, adaptive module,
  and adaptive installation.
- Adaptive environment is bounded to context tokens 65,536-118,272, initial
  106,496, image scale 4-10, and drain tokens 24,576-58,368.
- No hard action stop or hard token stop is active.
- No top3, evidence loop, episodic memory, staged retry, no-op guard,
  runtime/phase guard, tool-risk control, prediction gate, epistemic
  controller, goal verifier, learned model, or fine-tuning code is enabled.
- Metadata is private, internet-disabled, RTX PRO 6000, and BYOD digest-pinned.
- No competition-submit call exists in the notebooks.
- Focused validation: `16 passed`.
- Full project regression: `540 passed, 6 subtests passed`.

## Monitoring contract

Remote monitoring intervals must be at least 300 seconds. Dev passes only if
startup succeeds, the original memory module initializes, adaptive telemetry is
written, the expected ten actions per selected game complete without a
fatal-path fallback, and no resource-bound assertion or crash occurs.
