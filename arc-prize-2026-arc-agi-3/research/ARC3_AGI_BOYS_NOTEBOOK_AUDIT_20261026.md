# The AGI Boys Notebook Audit and Direct-Migration Record

Recorded:

- UTC: `2026-10-26T04:38:51Z`
- UTC+8: `2026-10-26T12:38:51+08:00`
- Kaggle kernel: `romantamrazov/the-agi-boys-i-am-better`
- Audited versions: historical best `v83` and URL-current `v86`
- Local archive:
  `research/external_notebooks/the_agi_boys/`
- Complete 86-version score table:
  `research/external_notebooks/the_agi_boys/version_scores.csv`
- Machine audit:
  `research/ARC3_AGI_BOYS_NOTEBOOK_AUDIT.json`

## 1. Executive Findings

1. The notebook URL currently resolves to v86, whose public score is `0.00`.
   The best historical version is v83 at `35.35`.
2. v83 and v86 have identical 23 cell sources, including an identical
   10,087-line harness patch. Their canonical source hash is identical.
3. The difference is execution state. v83 reached SGLang readiness after 535
   seconds. v86 reached the 721-second startup deadline with the server still
   loading, released the benchmark into connection failures, and only later
   became usable. Its final offline demo still reached `32.66`.
4. Our candidate base already contains all 16 files changed by the v83 patch.
   It also contains the public `setup_env` block byte-for-byte.
5. Our project patch adds one defensive hunk after the public patch: the
   expanded sandbox bootstrap is written to a temporary script instead of
   being passed through one Linux `argv` argument, which has a roughly 128 KiB
   limit.
6. The new treatment is therefore an exact public-v83 harness control plus one
   isolated mechanism: a cache-safe evidence playbook. The matched control
   retains the public harness/runtime settings and disables the evidence loop.
7. The exact public runtime cannot be reproduced on the local 32GB vGPU. Its
   pre-cache reads 185.40GB of target/draft files, and the observed Kaggle GPU
   is an RTX PRO 6000 with 95.6GB reported memory. Local work must use source
   audits, transition replay, schema tests, and small surrogate runs.
8. The two public executions of identical source do not justify fine-grained
   score attribution. They do justify treating cold start, timeout handling,
   and run telemetry as first-class candidate behavior.

## 2. Version History

The kernel has 86 versions:

- 62 `COMPLETE`;
- 17 `ERROR`;
- 7 `CANCEL_ACKNOWLEDGED`;
- zero-score scored versions: 9, 20, and 86;
- best public score: `35.35` on v83, created
  `2026-10-18T04:09:31.813Z`;
- current public score: `0.00` on v86, created
  `2026-10-21T09:23:00.207Z`.

Recent scored versions:

| Version | Public LB | Status |
|---:|---:|---|
| 81 | 30.13 | COMPLETE |
| 82 | 18.20 | COMPLETE |
| 83 | 35.35 | COMPLETE |
| 84 | 29.58 | COMPLETE |
| 85 | 28.73 | COMPLETE |
| 86 | 0.00 | COMPLETE |

The full untruncated history, including errors and cancelled versions, is in
`version_scores.csv`.

## 3. Source Equivalence

Audited source facts:

- cell count: 23;
- source characters: 540,268;
- v83 notebook SHA-256:
  `8221f1e64ad7d4c8b3ecbbcbd83f68c9469707246484b0bbcaa5254da809905e`;
- v86 notebook SHA-256:
  `4c81d0749bd3aa2a16f5ebbbdaa3fca453244110e85884a388d7ec0b6dca4feb`;
- canonical source-only SHA-256 shared by v83/v86:
  `fd2aacbce9d12da74fc884fbf52f49a1b982aa22980226222b46fa2af3b9ef49`;
- public patch SHA-256:
  `07fd859e7ce7ad8ac8a2f8f726d862660c1be1abc97560a63b5985703ddf7f4f`;
- project patched harness SHA-256:
  `357fefa93f0cc3c17c8f6117eeab3fab37624e791185e68c8e23c285bd63ef6e`.

The notebook files differ overall because outputs and execution metadata differ.
Every cell source is identical.

## 4. Running-Configuration Audit

### 4.1 Model and serving

- Target model: Qwen3.8-Flash-Next W4A16 AutoRound.
- Draft/MTP model: quantized Qwen3.8-Flash-Next draft checkpoint.
- Runtime: Pennyroyal SGLang fork, observed version
  `0.5.19+gd00d88efc8d6`.
- Torch: `2.13.0+cu130`.
- Hardware observed in public run: RTX PRO 6000 Blackwell, capability `(12, 0)`,
  95.6GB reported memory.
- Static memory fraction: `0.96`.
- Maximum running requests: `10`.
- CUDA graph maximum decode batch: `10`.
- Context length: `139264`.
- Analyzer context budget: `(116 + 12) * 1024`.
- Maximum output: `12 * 1024`.
- KV cache: `fp8_e4m3`.
- SSM/Mamba cache: `bfloat16`, 60 entries.
- Speculative decoding: NEXTN, 3 steps, 4 draft tokens.
- Pre-cache: 211 wheelhouse files, 6.70GB; 62 model/draft files, 185.40GB.

### 4.2 Public enabled settings

| Area | Public setting |
|---|---|
| Fault deadline | one warmup RESET before analyzer is ready |
| Retry | `ARC3_HTTP_RETRY_INITIAL_SECONDS=900` |
| Context | 128k analyzer window, 58k drain target |
| History | 150 assistant messages, 30-turn deep drain, coalesce |
| Output | 3,072-token tool output, middle truncation |
| Action output | action echo on |
| Prompt | gameplay-change explanation, new no-op wording, level-transfer guidance, action semantics, multicall dedupe, frame-diff hint |
| Vision | current grid, 10x upscale, diff image, game-over diff image |
| Animation | animation chain and textual timeline on |
| Guards | batch no-op stop and stale-state stop from level 2 |
| Memory sections | Tufa world-model sections off |
| Persistent functions | on, game scope, explicit imports restored |
| UNDO | advertised and executable |
| Scheduler | ten active streams, queue repricing, tail fade, remaining-level lookup, score normalization |

### 4.3 Important mechanisms left off

The public profile does not enable:

- `ARC3_NOOP_REPEAT_GUARD`;
- `ARC3_REPEAT_STATE_GUARD`;
- `ARC3_DEATH_REPEAT_GUARD`;
- `ARC3_DEATH_GUARD_LOOKAHEAD`;
- `ARC3_DEATH_LEDGER`;
- `ARC3_ANIMATION_IMAGE`;
- `ARC3_ANIMATION_DEATH_IMAGE`;
- automatic textual frame diff (`ARC3_AUTO_FRAME_DIFF`);
- automatic level inventory (`ARC3_LEVEL_INVENTORY`);
- rolling summaries (`ARC3_SUMMARY_INTERVAL_TOKENS=0`);
- control-message pruning;
- forced tool-call preference;
- RESET advertising (`EXPOSE_RESET` defaults off).

This distinction matters: the public patch contains substantially more
mechanisms than the public 35.35 run activated.

## 5. Cell-by-Cell Audit

| Cell | Type | Content and effect |
|---:|---|---|
| 0 | Markdown | Provenance, Tufa Duck credit, model, Pennyroyal and license statement. |
| 1 | Markdown | Introduces the monolithic harness patch. |
| 2 | Code | Writes `/kaggle/harness-changes.patch`; 498,799 source characters and 10,087 lines. |
| 3 | Markdown | Explains run-mode and submission-mode environment setup. |
| 4 | Code | Defines model/data paths, copies the source bundle, applies the patch, sets submission flags, analyzer/serving/context/prompt/vision/guard/scheduler configuration. |
| 5 | Markdown | Introduces pre-caching. |
| 6 | Code | Reads wheelhouse then target/draft files into page cache using a 16-thread wheel pass and a delayed 3-thread model pass. |
| 7 | Markdown | Introduces ARC runtime installation. |
| 8 | Code | Installs `arc-agi` offline from competition wheels. |
| 9 | Markdown | Introduces bundled source imports. |
| 10 | Code | Prepends source roots to `sys.path`, writes a `.pth` for child processes and command setup. |
| 11 | Markdown | Introduces Pennyroyal serving. |
| 12 | Code | Builds an isolated offline venv, validates model shards and draft metadata, constructs CUDA/library/JIT caches, launches SGLang detached, and waits for health. |
| 13 | Markdown | Introduces benchmark unpickling. |
| 14 | Code | Restores deployment target and benchmark, records real-submission state, and redirects outputs to `/kaggle/working`. |
| 15 | Markdown | Documents the safe one-off customization hook. |
| 16 | Code | Sets per-game timeout/action/concurrency behavior, one pass, demo exclusions, and submission overrides. |
| 17 | Markdown | Introduces the system monitor. |
| 18 | Code | Daemon prints RAM/Swap/process/GPU/disk every ten minutes; every two minutes in interactive runs. |
| 19 | Markdown | Explains live Arcade versus offline environment execution. |
| 20 | Code | Builds live/offline game lists, waits for the gateway, runs TAAF, and writes a dummy offline submission parquet. |
| 21 | Markdown | Introduces diagnostics rendering. |
| 22 | Code | Embeds `diagnostics.html` in an iframe or reports suppressed minimal diagnostics. |

## 6. Complete Harness-Patch Audit

The patch changes exactly 16 files, adding 8,405 lines and removing 197.

| File | Mechanism |
|---|---|
| `inference/agent/action_names.py` | Model/engine action mapping; opt-in RESET; `UNDO` exposure modes. |
| `inference/agent/noop_repeat_guard.py` | Per-level state/action no-op table, one-shot insist override, separate death override slots, coordinate-aware action signatures. |
| `inference/agent/priority_pace_reference.json` | Per-level expected token cost reference, not hidden contest metadata. |
| `inference/agent/priority_scheduler.py` | Expected remaining-score formula; level-tail tables; progress pace; endgame and score normalization. |
| `inference/agent/prompts.py` | Level transfer, action meanings, object segmentation, persistent functions, frame diff, animation, game-over, tool-session prompts. |
| `inference/agent/python_tool_sandbox.py` | Frame/history/transition views; guarded actions; persistent helpers; frame diff; animation; safe imports; timeout/process cleanup. |
| `inference/agent/runtime_state.py` | Serializes frame/history result state for each Python tool invocation. |
| `inference/agent/tool_agent.py` | Main integration: context, priority, vision, diffs, death ledger, animation, retention, action guards, calibrated token counting, persisted history. |
| `inference/agent/vision_context.py` | ARC palette rendering; 10x current-grid image; diff image; animation peak/composite images. |
| `inference/framework/run.py` | Generated-token-per-game framework plumbing. |
| `inference/framework/solver.py` | Warmup action, guarded per-position batches, terminal stopping, animation capture, richer action payloads, history and viewer events. |
| `inference/utils/animation.py` | Collapses raw engine frames, detects changed-and-reverted cells, builds compact timelines and images. |
| `inference/utils/frame_diff.py` | Object-level diff: appeared, disappeared, moved, rotated, resized, changed color; Hungarian positional matching. |
| `inference/utils/openai_compat.py` | vLLM top-k/template/seed payloads; OpenRouter routing; robust SSE assembly and fragmented tool-call reconstruction. |
| `inference/utils/retained_functions.py` | AST/bytecode-safe retention of plain functions and explicit imports; rejects global mutation, unsafe dependencies, decorators, annotations, and non-literal defaults. |
| `inference/utils/segmentation.py` | Connected components, adjacency/nesting, contour corners, rotation-canonical `hash`, `rotation`, symmetry, pose hash and shape hash. |

## 7. Key Mechanism Details

### 7.1 Active scheduler

The public scheduler starts with a deterministic untrimmed band, then admits at
most ten games through a local gate. The server receives at most ten active
requests. A game normally keeps its slot so its KV prefix remains reusable.
Handover is considered at a context trim, when the prefix has already been
invalidated.

Priority is an expected remaining-score proxy:

```text
current-level value A
  + future-level tail value B
  multiplied by continuity/hazard proxy C
  divided by relative cost pace
```

The public profile:

- retires the old flat untrimmed ordering;
- reprices waiting games;
- keeps a separate untrimmed band;
- uses the fixed future-level tail `8, 7, 5, 0`;
- fades the tail during the final 20% of usable run time;
- normalizes immediate score to a ten-level reference;
- leaves pace correction off.

### 7.2 Active context policy

- Token trimming starts near 58k rather than waiting for the full context.
- Trimming drops a deep history band, not one message per turn.
- Assistant history retains up to 150 assistant messages.
- A one-turn token trim forces the turn cap to drain 30 assistant messages.
- Current-grid images remain in retained history; no image window is set.
- Tool output keeps both the beginning and end, dropping the middle.
- The public profile disables Tufa's persistent world-model sections.
- The model may use unlimited tool steps (`LOCAL_ANALYZER_TOOL_STEPS=0`) but
  yields after 2,048 generated tokens and then resumes.

### 7.3 Active action policy

- One Python call may submit one action or a batch.
- Batch execution stops on `game_over`, `level_completed`, or `run_complete`.
- A multi-action batch also stops after the first action whose change is only
  inside the four-cell HUD border.
- A later action in the same snippet is blocked if the preceding action changed
  nothing; the model must re-read state or explicitly insist on that exact
  action.
- Guards start at level 2, preserving exploratory freedom on level 1.
- Terminal actions latch the snippet so it cannot act on a board that no longer
  exists.
- Action echo tells a running snippet what each action did.

### 7.4 Active persistent Python support

Eligible plain functions are retained for the whole game, including across
levels. Explicit supported imports are restored. The retention model:

- rejects decorators, annotations, non-literal defaults, mutable imported data,
  wildcard imports, and global assignment;
- walks function bytecode to identify dependencies;
- drops functions whose dependencies will be unavailable;
- never replays arbitrary assignments or old actions;
- exposes refreshed provided globals on every call.

### 7.5 Active visual context

- The current board is rendered using the ARC palette and upscaled 10x.
- A diff image highlights only cells changed since the prior analyzer turn.
- A game-over turn receives the actual death frame and a fatal-step diff.
- Raw animation frames are collapsed and summarized.
- Whole animation frames are fetched lazily from the sandbox only when code
  asks for them.

### 7.6 Off-by-default guards retained in source

- Known-no-op exact-state guard.
- Known-death and fatal-prefix guard.
- Per-snippet repeated-state guard.
- Death ledger and fatal-continuation advisory.
- Animation peak/composite images.
- Automatic object-level text diff and level inventory.
- Rolling summary and control-message pruning.

These are useful follow-up ablation branches, but none is part of the public
35.35 profile.

## 8. v83 Versus v86 Execution

Both versions run the same 10-game offline demo after applying the same patch.

| Game | v83 level / score | v86 level / score |
|---|---:|---:|
| ar25 | 4 / 27.78 | 4 / 27.78 |
| ft09 | 4 / 47.62 | 6 / 100.00 |
| lp85 | 5 / 40.46 | 5 / 41.67 |
| r11l | 3 / 28.57 | 1 / 4.76 |
| re86 | 5 / 41.67 | 3 / 15.41 |
| sb26 | 6 / 58.33 | 7 / 77.78 |
| sc25 | 4 / 47.62 | 3 / 28.57 |
| tr87 | 5 / 71.43 | 1 / 4.76 |
| tu93 | 4 / 20.93 | 2 / 4.45 |
| vc33 | 4 / 35.71 | 3 / 21.43 |

Offline aggregates:

| Version | Mean score | Levels | Actions | Result |
|---|---:|---:|---:|---|
| v83 | 42.01 | 44 | 1,537 | server ready at 535s |
| v86 | 32.66 | 35 | 846 | startup deadline hit; early connection failures |

The hidden public-LB run is a different 110-game panel, so the offline demo is
not a direct estimate of the `35.35` leaderboard score.

## 9. Direct-Migration Result

The migration is not merely conceptual. The current candidate base:

- embeds the complete v83 harness patch;
- embeds the exact public `setup_env` block;
- uses the same Qwen3.8-Flash-Next target and draft inputs;
- uses the same SGLang launcher and public runtime settings;
- preserves all active public prompt, vision, scheduler, action, and persistent
  function behavior.

The project adds these deployment protections outside the public patch:

- unique mounted-input resolution across legacy and compact Kaggle layouts;
- a 3,300-second server startup allowance by default;
- the temporary-script sandbox launch fix for Linux `MAX_ARG_STRLEN`;
- explicit local status and provenance files.

The newly generated treatment/control pair is:

- treatment profile: `agi_cache`;
- control profile: `agi_control`;
- treatment kernel:
  `intoxicatinglips/arc3-agi-boys-cache-safe`;
- control kernel:
  `intoxicatinglips/arc3-agi-boys-public-control`.

Both retain the public harness configuration. The treatment enables only the
cache-safe evidence lifecycle:

```text
append-only evidence
  -> on-demand retrieval
  -> explicit verified/assumed/retract/plan update
  -> prefix-stable system prompt
  -> commit at context trim
  -> demote level-local facts at level/RESET boundaries
  -> one user-prompt transition notice
```

## 10. Risks and Non-Claims

- The public `35.35` is one stochastic public-LB run, not a stable expected
  score.
- The same-source v86 execution scored `0.00`; code identity alone does not
  guarantee service readiness or hidden-test reproducibility.
- The candidate has no new remote or hidden-score evidence.
- The local 32GB GPU cannot host the exact 95.6GB-class serving configuration.
- Cache-safety is a mechanism-level improvement, not evidence of score gain.
- Do not enable several off-by-default mechanisms at once. Exact no-op,
  repeat-state, death guard, auto diff, rolling summary, and animation images
  each need their own matched branch.
- Qwen, Intel AutoRound, Pennyroyal, and bundled third-party source retain
  their upstream licenses; keep model/data-derived artifacts private unless
  redistribution rights are established.

## 11. Reproduction Commands

```bash
python -m src.audit_arc3_agi_boys_notebook
python -m unittest tests.test_arc3_evidence_loop -v
python -m src.build_arc3_evidence_loop_candidate --role both
python -m src.validate_arc3_evidence_loop_candidate
```

The audit command is read-only apart from its JSON report and requires no
Kaggle or GitHub network access.
