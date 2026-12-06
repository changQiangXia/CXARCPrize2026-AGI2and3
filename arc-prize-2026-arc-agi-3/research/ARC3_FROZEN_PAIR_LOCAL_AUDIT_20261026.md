# ARC3 Frozen Pair Local Audit

Recorded: `2026-10-26T09:20:00Z`

## Scope

This audit covers the frozen treatment/control pair in
`ARC3_CANDIDATE_FREEZE_20261026.json`. It used only local files and a previously
downloaded Stage-0 output. No kernel was pushed, no remote dev run was started,
and no competition submission was made.

## Authorization state

The Stage-0 plan and both candidate manifests had retained a historical
`kernel_push_authorized=true` value after the current pair was frozen. They were
changed to fail closed:

- `kernel_push_authorized=false`;
- `remote_dev_authorized=false`;
- `competition_submission_authorized=false`.

The plan now names the same non-clean kernel identities as the freeze manifest:

- treatment: `intoxicatinglips/arc3-agi-boys-cache-safe-playbook`;
- control: `intoxicatinglips/arc3-agi-boys-public-control`.

The local validator also compares freeze, plan, metadata, and manifest identity,
notebook hash, notebook size, and profile. Any disagreement fails local
readiness.

## Frozen artifact identity

| Role | Bytes | SHA-256 |
|---|---:|---|
| Treatment | `655158` | `8e36353a80bdddfe96a92135b1476e78fbd1b104fe0ded32cab2ea4ef02f7d8b` |
| Control | `654674` | `c874848dca1ed5683dff89b6c81c7c7fee95dbc54c4fbb7a84d9bc1d91b36660` |

The notebooks differ only in cells `[0, 30]`. No behavioral mechanism was added
by this audit.

Revision 16 adds bounded memory, prompt-budget, state-scope, evidence-recency,
update-normalization, reload recovery, fail-open load sanitation, and event-log
prefix recovery with idempotent recovery markers, per-fact utility telemetry,
shadow-only utility eligibility, backup-gated destructive repair, and retryable
persistence errors, plus a one-shot current-state action-effect advisory
enhancements:
playbook fact
retention prefers `scope=game`, support count, then recency; a trim-time digest
preserves recent current-level action effects; and plan-first assembly prevents
fact/evidence overflow from truncating the active plan; stale plans are cleared
at level and RESET boundaries; capped evidence lists prefer the newest IDs;
claims are deduplicated case-insensitively and retractions are idempotent;
restored plans from another level are cleared at load; malformed playbooks are
backed up and reduced to a safe fact subset; malformed event logs are backed up
and reduced to their contiguous valid prefix. Recovery markers are load-scoped
and no longer retrigger backups on healthy reloads; per-fact citation/effect
counters and shadow eligibility are observation-only. Destructive repair and
event appends are forbidden without a successful backup; save errors keep the
action loop alive and retry later; state-effect hints are advisory and
one-shot. No hard action policy is injected. The revision-16
hashes are shown in the table above. See
`research/ARC3_PLAYBOOK_RETENTION_ENHANCEMENT_20261026.md` and
`research/ARC3_TRIM_EFFECT_DIGEST_ENHANCEMENT_20261026.md` and
`research/ARC3_PROMPT_BUDGET_ENHANCEMENT_20261026.md` and
`research/ARC3_PLAN_INVALIDATION_ENHANCEMENT_20261026.md` and
`research/ARC3_LATEST_EVIDENCE_RENDERING_20261026.md` and
`research/ARC3_PLAYBOOK_UPDATE_HYGIENE_20261026.md` and
`research/ARC3_RELOAD_PLAN_INVALIDATION_20261026.md` and
`research/ARC3_PLAYBOOK_LOAD_RECOVERY_20261026.md` and
`research/ARC3_EVENT_LOG_RECOVERY_20261026.md` and
`research/ARC3_SANITIZATION_MARKER_IDEMPOTENCE_20261026.md` and
`research/ARC3_FACT_UTILITY_TELEMETRY_20261026.md` and
`research/ARC3_FACT_UTILITY_SHADOW_20261026.md` and
`research/ARC3_BACKUP_FAILURE_FAILSAFE_20261026.md` and
`research/ARC3_NONFATAL_SAVE_ERRORS_20261026.md` and
`research/ARC3_CURRENT_STATE_EFFECT_HINT_20261026.md`.

## Prior Stage-0 failure reproduced from saved output

The saved treatment output under
`remote_outputs/arc3_agi_boys_cache_safe_stage0_v3/` is an invalid,
pre-correction one-arm run:

- target model weight load: `1104.91s`;
- precache completed only after `1095.99s`;
- server health at benchmark end: `loading`, `ready=false`, elapsed `1170.15s`;
- generated tokens: `0`;
- actions: one warmup `RESET` only;
- all ten games: `analyzer failed 11 times consecutively`.

This is an infrastructure cold-start failure, not evidence about the episodic
evidence loop. The frozen candidate changes that condition by starting
precache earlier with 12 readers and granting the first analyzer request up to
`2400s` while the server comes up.

## Frozen-path verification

- Startup preflight executes before pip installation and the 185 GB model
  precache.
- Preflight verifies the physical RTX PRO 6000, target/draft indexes, all
  shards, wheelhouse, SGLang/uv wheel, and source bundle.
- `ARC3_HTTP_RETRY_INITIAL_SECONDS=2400` is set before the tool-agent source is
  loaded; the tool-agent's in-place first-request grace therefore covers a
  roughly 20-minute cold start.
- A regression test verifies that the 2400-second setting precedes
  `git apply` of the harness patch and that the embedded patch actually passes
  `initial_grace` into `_post_with_retries`.
- A fresh evidence-store replay produced a normalized report identical to the
  frozen audit: 10/10 games valid, 1,439/1,439 transitions stored with unique
  evidence IDs, and 1,413 unique frame files.
- Re-running the formal Stage-0 gate over the saved invalid cold-start output
  failed closed. It rejected the run for:
  `control_profile_matches_expected`, `startup_preflight_valid`,
  `matched_arm_assets_identical`, `model_server_ready_and_active`, and
  `evidence_retrieval_non_inert`.
- Stage-0 still requires `server_health.json` to end in `ready`, positive
  generated tokens, more than the warmup action, and auditable request logs.
- The exact-state no-op guard remains a secondary diagnostic branch and is off
  in both primary arms.

## Verification

- Base Python `3.10.8`: `506/506` passed.
- Isolated Kaggle Python `3.12.15`:
  `/root/miniconda3/envs/kaggle/bin/python`, `506/506` passed.
- Candidate/control static validator: pass.
- `ready_for_local_replay=true`.
- `ready_for_remote_dev=false`.
- Remote blocker: explicit user approval has not been granted for the current
  frozen pair after the freeze.

## Decision

No deterministic candidate bug was found in this audit. Keep the frozen pair
unchanged and wait for explicit user approval before any kernel push or dev
run.

## Promoted enhancement candidate

The next single-variable candidate is now the exact-state no-op guard:

- control: revision-16 cache-safe playbook, revision-16 SHA-256
  `8e36353a80bdddfe96a92135b1476e78fbd1b104fe0ded32cab2ea4ef02f7d8b`;
- treatment: same candidate with `ARC3_NOOP_REPEAT_GUARD=1`, SHA-256
  `fc72ea6eacb4180ee94a1a3492cf69f55eed5c9838a4ed0784f150afff6c1255`.

The promotion freeze is
`research/ARC3_NOOP_GUARD_ENHANCED_FREEZE_20261026.json`. It remains waiting
for explicit user approval.
