# ARC3 AGI Boys Cache-Safe Candidate

Recorded:

- UTC: `2026-10-26T05:02:30Z`
- UTC+8: `2026-10-26T13:02:30+08:00`
- Status: revision 2, locally validated and static-ready; waiting for explicit
  user dev approval
- Remote pushes: none
- Scoring submissions: none

## Decision

The candidate is a matched pair over the public
`romantamrazov/the-agi-boys-i-am-better` v83 harness:

- control profile: `agi_control`;
- treatment profile: `agi_cache`;
- only the treatment enables the cache-safe episodic evidence loop.

The public v83 notebook scored `35.35`. Its current v86 source is identical but
scored `0.00` after a cold-start failure. The candidate therefore retains the
public algorithm rather than treating the latest score as a source regression.

## Why this candidate

The complete public harness is already directly migrated:

- all 16 public patch files are present;
- the public 10,087-line patch is a strict prefix of our patched harness;
- the public `setup_env` block is byte-identical;
- one project-only safety hunk launches the expanded sandbox bootstrap from a
  temporary script instead of one oversized Linux `argv` argument.

The treatment adds only the bounded evidence stack relative to control:

1. bounded append-only transition evidence and retrieval helpers;
2. an evidence-linked playbook whose system-prompt view changes only at a
   context trim.
3. a one-shot bounded active-evidence delta in the next user prompt, so new
   facts become usable without changing the cached system prefix.
4. deterministic bounded fact retention: `scope=game` facts rank before level
   facts, then support count and recency decide the remaining prompt slots.
5. a bounded current-level action-effect digest rebuilt only when the playbook
   prompt is rendered at trim.
6. plan-first prompt assembly that reserves the current plan and footer before
   emitting ranked facts or the digest.
7. level/RESET invalidation of stale plans with a one-shot re-plan notice.
8. latest evidence IDs are rendered first when a fact's evidence list is capped.
9. case-insensitive claim deduplication, normalized evidence IDs, and
   idempotent retraction accounting.
10. load-time plan-level validation clears stale plans restored from another
    level.
11. fail-open playbook recovery with timestamped backup, safe fact filtering,
    evidence normalization, and monotonic fact IDs.
12. append-only event-log prefix recovery with backup, atomic rewrite, and
    recovery telemetry.
13. recovery markers are load-scoped and cannot retrigger repeated backups.
14. per-fact citation and observed-effect telemetry for future adaptive
    retention, without changing current ranking.
15. fact-utility shadow scoring with minimum-support eligibility and
    `behavior_change_applied=false`.
16. destructive recovery and event appends are blocked unless the pre-repair
    backup succeeds.
17. playbook persistence failures are nonfatal and retryable.
18. one-shot current-state action-effect advisories expose prior progress and
    known no-op actions without hard action masking.

At a level change or RESET, prior level-local facts are demoted to assumptions
instead of being erased. A one-time user-prompt notice tells the model that the
cached system-playbook view may be stale. Refuted facts remain refuted.

## Control contract

Both notebooks share:

- Qwen3.8-Flash-Next AutoRound target;
- quantized MTP draft;
- Pennyroyal SGLang runtime;
- 128k analyzer context;
- ten active streams;
- context-drain and priority scheduler;
- current-grid and diff images;
- animation timeline;
- persistent Python functions;
- public prompt, action, and guard settings.
- a nonblocking server health monitor: SGLang loading no longer prevents the
  benchmark from issuing its warmup action;
- a 2400-second first-request analyzer grace and a 45-minute dev game window;
- immediate 12-reader model precache.

Project-specific solved-level memory, hypothesis probes, prediction gate,
runtime postprocess, phase-failure guard, tool-risk control, epistemic
controller, and goal verifier are disabled in both profiles.

## Cache-safe lifecycle

```text
observe
  -> append transition evidence
  -> retrieve on demand
  -> write verified / assumed / retracted / plan
  -> keep system prefix invariant
  -> commit latest playbook at context trim
  -> demote stale level facts at level/RESET
  -> show one transition notice
```

Telemetry distinguishes:

- updates, accepted facts, reinforcement, redundancy, and rejection;
- level transitions and RESET boundaries;
- level-fact demotions;
- transition notices emitted and consumed;
- active-delta emissions and included fact count;
- forced prompt renders;
- controller prompt refreshes and fallbacks;
- retrieval/evidence/fact adoption and subsequent effects.
- fact-ranking candidates, durable game-scope selections, and retention
  rescues relative to the old last-N policy.
- effect-digest render count, included event count, and character footprint.
- rendered/dropped fact lines and omitted evidence references under the shared
  prompt budget.
- plan demotions and one-shot plan-clear notices.
- playbook load recoveries, dropped facts, and evidence downgrades.
- event-log recoveries and discarded malformed lines.
- per-fact citation/action/effect counters.
- unknown-fact counts and utility-shadow eligibility.
- blocked repairs, suppressed saves, and event-append blocking.
- playbook persistence errors.
- current-state effect-hint renders and action-class counts.

## Artifacts

Treatment:

- directory: `kaggle_kernels/candidate_duck_agi_boys_cache_safe/`;
- kernel: `intoxicatinglips/arc3-agi-boys-cache-safe-playbook`;
- notebook bytes: `655158`;
- notebook SHA-256:
  `8e36353a80bdddfe96a92135b1476e78fbd1b104fe0ded32cab2ea4ef02f7d8b`.

Control:

- directory: `kaggle_kernels/arc3_agi_boys_public_control/`;
- kernel: `intoxicatinglips/arc3-agi-boys-public-control`;
- notebook bytes: `654674`;
- notebook SHA-256:
  `c874848dca1ed5683dff89b6c81c7c7fee95dbc54c4fbb7a84d9bc1d91b36660`.

The notebooks differ only in cells `[0, 30]`: title/identity and profile/default
settings. All runtime cells are identical.

Readiness:

- `research/ARC3_AGI_BOYS_CACHE_SAFE_READINESS.json`
- `research/ARC3_AGI_BOYS_NOTEBOOK_AUDIT.json`
- `research/ARC3_AGI_BOYS_NOTEBOOK_AUDIT_20261026.md`
- `research/ARC3_EIGHT_DAY_IMPROVEMENT_EXECUTION_20261026.md`
- `research/ARC3_WINNER_REPLAY_AUDIT.json`
- `research/DEV_REQUEST_ARC3_AGI_BOYS_CACHE_SAFE.md`

Stage-0 plan:

- `research/experiments/plans/composite_cache_safe_playbook_stage0.json`

## Local validation

- public v83/v86 cell sources: identical;
- public patch files: all 16 accounted for;
- public `setup_env`: exact match;
- project patch: contains the full public patch plus the sandbox launch fix;
- candidate/control static validation: pass;
- treatment/control difference: exactly cells `[0, 30]`;
- notebook size: below 1MB in both arms;
- evidence module: embedded once and exact;
- nonblocking server health monitor: present in both arms;
- first remote treatment run identified a 20-minute cold-load window; grace
  and dev runtime were extended accordingly;
- real `ToolAgent` install: pass;
- `CacheSafeEvidencePlaybook` focused tests: pass;
- winner-path replay technical audit: `10/10` games and `1,439/1,439`
  transitions exact; not integrated because scorecard run aggregation is not
  yet explicitly confirmed;
- completion-hazard model remains rejected because a simple level/action
  baseline had higher game-disjoint holdout AUC;
- full base Python suite: `506/506`;
- full isolated Kaggle Python suite: `506/506`;
- pre-existing frontier factorial regenerated for the shared episodic-source
  change and revalidated: all four arms pass.

## Remote boundary

No kernel has been pushed. No scoring slot has been consumed. The user owns the
current scoring observation and must explicitly approve any later Stage-0
remote run. The day's single scoring submission remains reserved for a
gate-A-passing finalist.
