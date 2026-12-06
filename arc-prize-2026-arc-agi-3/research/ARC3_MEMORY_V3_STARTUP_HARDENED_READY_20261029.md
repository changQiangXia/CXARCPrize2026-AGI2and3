# ARC3 Original Memory-v3 + Startup Hardening

Recorded:

- UTC: `2026-10-28T17:02:47Z`
- UTC+8: `2026-10-29T01:02:47+08:00`
- Candidate: `kaggle_kernels/arc3_memory_v3_startup_hardened`
- Kernel: `intoxicatinglips/arc3-memory-v3-startup-hardened`
- Status: local candidate ready; dev not pushed; submission not created

## Exact Base

The candidate starts from the local notebook that is byte-identical to the
scored memory-v3 artifact:

- source notebook:
  `kaggle_kernels/candidate_duck_memory/candidate_duck_memory.ipynb`
- notebook SHA-256:
  `7aec70b7e32ba81d1cd69c85f3facad8ab158676b79fe1e034f487aa4b7f0faf`
- original kernel:
  `intoxicatinglips/arc3-franzen-memory-candidate`, version 3
- submission: `57567132`
- public score: `30.23`

Preserved without changes:

- Franzen harness patch SHA-256:
  `07fd859e7ce7ad8ac8a2f8f726d862660c1be1abc97560a63b5985703ddf7f4f`;
- solved-level memory module SHA-256:
  `836d93c5f14fdfbbf24590068a0c4e1c40ae83e3f9b00d7869d64d006ccf9ba7`;
- `setup_env` gameplay policy span;
- scheduler environment span;
- model paths and model/draft sources;
- prompts, multimodal settings, guards, ten-stream concurrency, solved-memory
  activation, and all game-policy code.

## Startup-Only Changes

Only five original cells changed, plus one new title cell:

| Original cell | Change |
|---:|---|
| `5` | startup preflight and analyzer initial grace `900 -> 3300` |
| `7` | model precache `delay=60, threads=3 -> delay=0, threads=12` |
| `14` | duplicate precache start removed because cell 7 now starts it immediately |
| `18` | dev-only per-game runtime floor raised to 45 minutes |
| `23` | gateway/list/start-RESET retries and scoring deadline guard |

Startup additions:

- exact GPU and model/draft shard preflight;
- wheelhouse/source-bundle preflight;
- bounded warmup RESET retry;
- health-aware keepalive RESET every 540 seconds;
- gateway wait up to 3,600 seconds;
- competition game-list retry, five attempts;
- start-RESET retry, four attempts;
- same pinned private BYOD image used by the previously successful startup
  hardening line.

No optional gameplay mechanisms are present:

- no adaptive context/image budget;
- no evidence loop;
- no episodic memory;
- no top3 action prior;
- no staged retry;
- no no-op/repeat/death guard activation;
- no prediction gate;
- no epistemic tools;
- no goal predicate verifier;
- no tool-risk control;
- no learned model.

## Artifact

- notebook SHA-256:
  `fb16f76667f120f566e6419095739a24156989d22e465e7f68fd41721a73e5e1`
- notebook bytes: `615,307`
- validation:
  `research/ARC3_MEMORY_V3_STARTUP_HARDENED_VALIDATION.json`
- build:
  `src/build_arc3_memory_v3_startup_hardened_candidate.py`
- validator:
  `src/validate_arc3_memory_v3_startup_hardened_candidate.py`

## Validation

- original scored notebook hash unchanged;
- solved-memory module byte-exact;
- harness patch byte-exact;
- gameplay policy environment exact;
- only allowed startup cells differ;
- all notebook code cells compile;
- notebook valid and below the Kaggle upload limit;
- private/offline/RTX metadata correct;
- all remote authorization flags false;
- no competition-submit call.
- focused tests: `15 passed`;
- full project suite: `538 passed, 6 subtests passed`.

No confirmed delta over `30.23` exists. This candidate is an execution-hardened
version of the scored base, not a policy improvement claim.
