# H72: Deferred Balanced Summary and Scoring-Prompt Stack

Registered at `2026-10-29 09:15 Asia/Shanghai`.

## Candidate

- Directory:
  `kaggle_kernels/arc3_balanced_summary_scoring_prompt/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-balanced-summary-scoring-prompt`
- Control: H69
  `intoxicatinglips/arc3-memory-v3-pure-summary-current-balanced`
- Notebook SHA-256:
  `52f54bbae2ca0607c459ddb6427e3bb6252167dcb70495531e5601ad4dd24002`
- Notebook bytes: `629,909`

H72 preserves H69 and adds only the 550-character competition scoring and
pacing system prompt. H69 already contains:

- 12,288-token summary interval;
- 4,096-token summary output cap;
- seven-field handoff summary;
- deterministic CURRENT repair;
- H57 length retry;
- H58 dead-reasoning stub;
- solved-level memory and startup lifecycle hardening.

## Why this stack

The components target different failure modes:

- summary compaction preserves state across long contexts;
- the 12k interval reduces summary wall-clock exposure versus 8k;
- the handoff prompt improves state retention;
- CURRENT repair removes runtime metadata contradictions;
- scoring/pacing tells the model that actions are quadratic cost and that
  repeated near-identical hypotheses should be abandoned;
- length/stub fixes prevent truncated reasoning from wasting whole turns.

## Sequencing

H72 is deliberately **not ready for dev**. It is a deferred finalist stack and
must not advance until:

1. H71 (scoring prompt on the no-summary base) passes its matched-safety gate;
2. H69 or H68 (summary branch) passes its matched-safety gate;
3. expanded summary checkpoint evaluation has no unresolved generation-cap
   artifact;
4. a fresh static audit confirms the stack is unchanged.

This avoids using the daily scoring slot to discover an interaction caused by
two unvalidated mechanisms.

## Validation

All 33 fail-closed checks pass:

- H69 hash unchanged;
- only title and activation cell `24` changed;
- exact scoring prompt appears once;
- 12,288 summary interval and 4,096 cap remain exact;
- handoff prompt and CURRENT repair remain present;
- length patch and dead-reasoning stub remain present;
- adaptive controller remains absent;
- solved memory, harness patch, and gameplay policy spans are byte-exact;
- code compiles, notebook validates, metadata is private/offline/RTX/pinned
  BYOD, and no submission call or remote authorization exists.

The shared runtime rendering check also executes H72's activation cell and
confirms the scoring prompt begins the rendered system prompt exactly once.

## Status

Locally validated but intentionally deferred. No push, remote dev, or scoring
submission exists.
