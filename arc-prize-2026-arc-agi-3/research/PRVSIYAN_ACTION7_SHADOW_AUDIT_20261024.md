# Prvsiyan Action7 Shadow Source Audit

Time:

- UTC: `2026-10-23T19:08:22Z`
- UTC+8: `2026-10-24T03:08:22+08:00`

## Result

The archived `prvsiyan/arc-agi-3-stock-taaf-action7-shadow` v17 scored
`30.65`. Its executable harness patch is byte-identical to the patch used by
Franzen v1 and by our current ARC-AGI-3 candidates.

This closes the most important remaining identity question: our candidate is
not an unknown descendant of the 34-point notebook. It contains the exact same
499 KB patch body, the exact same MIT TAAF source bundle, and the same active
Franzen analyzer/scheduler settings. The memory candidate adds only its
explicit solved-level memory layer to that base.

## Exact identity

- Notebook:
  `prvsiyan/arc-agi-3-stock-taaf-action7-shadow`
- Audited version: `17`
- Version date: `2026-10-08T17:43:27Z`
- Public score: `30.65`
- Notebook source:
  `research/public_arc3/prvsiyan/v017__scriptVersionId-356491543/source.ipynb`
- Extracted patch:
  `research/public_arc3/prvsiyan/v017__scriptVersionId-356491543/harness-changes.patch`
- Patch SHA-256:
  `07fd859e7ce7ad8ac8a2f8f726d862660c1be1abc97560a63b5985703ddf7f4f`
- Patch scope: 16 ARC3-Inference files, 8,405 added lines, 197 removed lines.
- TAAF source: `jeroencottaar/taaf-kaggle-source-share`, MIT.
- TAAF source validation: the notebook pins 73 files by size and SHA-256; the
  local `research/vendor/taaf-bundle/` copy matches all 73 exactly, with no
  missing, mismatched, or extra files after excluding `__pycache__`.
  Aggregate size `1,518,896` bytes; path-plus-SHA manifest digest
  `f6aad47d7e870ff6b5dbdc75dfae7481d8b0a9fbde11b9cc2ca7e66332d74cfe`.
- Target model: `dfranzen/intel-qwen3.8-flash-next-w4a16-autoround`.
- Draft model: `dfranzen/albucino-qwen3-8-flash-next-drafter`.
- Serving wheelhouse: `dfranzen/pennyroyal-v253`.

The same patch hash appears in all 15 archived notebook versions collected in
this workspace. Their 14 selected numeric scores range from `29.08` to
`34.30`, with mean `31.961` and population SD `1.530`. These are selected
best-version views, so this is an upper-biased sample and cannot replace the
reported multi-copy submission distribution.

Franzen's own v1 and v3 add a second matched observation:

- v1: `34.30`, notebook SHA
  `0c1680f6ea68fd4fa8ec6d92f6588be82a58f58cc1e0e94cb612aead74af5e6c`;
- v3: `33.68`, notebook SHA
  `88a379f17c3a4ba8c98715fc23155346ccd6eb289bdafebadfc61a3178f9d9bd`;
- ten of eleven code cells are identical;
- the only changed code cell affects interactive demo passes and exclusions;
- the true-submission branch in both still forces one pass, concurrency 120,
  and a 532-minute per-game cap.

Thus the competition execution path is effectively unchanged across the
`34.30` and `33.68` observations.

Two distributions must not be conflated:

| View | Mean | SD | Range |
|---|---:|---:|---:|
| Selected best versions in this archive | 31.961 | 1.530 | 29.08-34.30 |
| Repeated submissions of copied Franzen-family code | 25.77 | 3.93 | roughly 20-34 |

The selected-best table answers “what did the best copy of this patch display?”
The repeated-run sample answers “what should one fresh copy expect?” Our
`25.78` observation is almost exactly the repeated-run mean and is therefore not
inconsistent with the exact base identity.

## What v17 actually ran

The active analyzer and scheduler settings are:

| Setting | Value |
|---|---|
| Analyzer context | `(116 + 12) * 1024 = 131,072` tokens |
| Context drain | `58 * 1024 = 59,392` tokens |
| Assistant history cap | 150 turns |
| History drain | 30 turns |
| Middle truncation | on |
| Output cap | `12 * 1024` tokens |
| Yield | 2,048 tokens |
| Tool output | 3,072 tokens |
| Image | current grid, upscale 10 |
| Diff/game-over images | on |
| Animation | on |
| Persistent functions | on, game scope, imports retained |
| Action echo / frame-diff hints | on |
| Guards | from level 2 |
| Batch no-op block | on |
| Stale-state block | on |
| Undo exposure | on |
| Memory sections | off |
| Active streams | 10 |
| Initial concurrency | up to 120 tasks |
| Per-game cap in competition rerun | 532 minutes |
| Passes | 1 |

The long `532` minute per-game cap is not the total wall-clock budget; the
priority scheduler limits residency to 10 streams, and the notebook has an
8h55m last-resort watchdog before the 9-hour platform limit.

## Version evidence

| Version | Public score | Interpretation |
|---|---:|---|
| v13 | 2.95 | earlier shadow lineage |
| v16 | 27.83 | same recipe before robustness pack |
| v17 | 30.65 | same algorithm plus input checks, owned watchdog, checked placeholder, and timing log |

The notebook text says the scoring recipe and every analyzer/scheduler setting
were unchanged between v16 and v17. The large observed delta is therefore
evidence that run-level variance can be several points even when the policy
mechanism is nominally fixed. It is not a controlled estimate because the
wrapper and input validation code changed.

## What was new in v17

The v17 additions are primarily reliability controls:

1. Validate Python 3.12, model config/tokenizer/shards, draft model, FR-Spec
   map, competition wheels, and all 73 source files before GPU work.
2. Fall back to slower serving without the token map or draft model.
3. Write and verify the official one-row placeholder before an interactive run.
4. Refuse to export a demo run with zero actions or all games crashed.
5. Stop only the owned model-server process group at 8h55m.
6. Check startup-timeout and teardown reserves.
7. Time each HTTP request by game stream in interactive mode.

These controls reduce zero-score and deadline risk. They do not add a new
reasoning policy.

## Static compliance scan

The extracted patch and its exact 73-file base were scanned for hidden-source or
score-interface shortcuts:

| Check | Result |
|---|---:|
| Official game-ID references in patch | 0 |
| `/kaggle/input` or `environment_files` paths in patch | 0 |
| Scorecard references/writes in patch | 0 |
| Unsafe sandbox imports (`os`, `pathlib`, `subprocess`, `requests`, network, `importlib`) | 0 |
| Filesystem reads in patch | 1 |
| `open()` calls in patch | 1 |

The single filesystem read loads the bundled static
`priority_pace_reference.json` cost table. The single `open()` appends to the
harness's external analyzer transcript log; it is outside the model's Python
sandbox.

The sandbox import whitelist is computation-only: `bisect`, `collections`,
`copy`, `difflib`, `fractions`, `functools`, `heapq`, `itertools`, `json`,
`math`, `operator`, `random`, `re`, `statistics`, and `string`. The model
receives derived/object grids rather than raw internal game source. Actions
flow through the environment action interface, with
`game.current_state.available_actions` and transition results consulted for
legality and state tracking.

This static audit finds no official game ID, hidden environment source path,
scorecard manipulation, or direct filesystem/network capability in the agent
sandbox. It is not a formal sandbox-escape proof; local adversarial tests remain
necessary before any new sandbox code is released.

## Relationship to our candidate

The current `candidate_duck_memory`:

- uses the same patch SHA;
- copies the same MIT source bundle;
- keeps the same upscale-10 analyzer settings;
- keeps the same 10 active streams;
- keeps the same priority scheduler;
- keeps Action7/UNDO and persistent functions enabled;
- changes server startup timeout handling and adds the solved-level memory
  layer.

Therefore:

- `ACTION7`, undo exposure, priority scheduling, animation feedback, diff
  images, and persistent functions are already baseline capabilities, not new
  improvements we still need to add;
- the lower-risk novelty in the newer `lordhansolo` source is not persistence
  itself, but **atomic saved modules with executable regression tests**;
- the next mechanism decision should use paired experiments against this exact
  patch identity rather than another source hunt.

## Implications

1. Freeze the patch SHA and 73-file source bundle as the baseline identity.
2. Treat `25.78` as a draw from this exact base family plus memory, not as
   evidence that the base patch was misidentified.
3. Prioritize completion and variance controls before further prompt surgery.
4. Run upscale 4 as the first clean local/remote single-variable test.
5. Keep the memory submission as a separate observation; do not attribute its
   result to D-prime constants or an unknown notebook lineage.
6. Do not spend a new daily slot merely to sample this base again without a
   controlled hypothesis.

## Artifacts

- Extracted patch:
  `research/public_arc3/prvsiyan/v017__scriptVersionId-356491543/harness-changes.patch`
- Source notebook:
  `research/public_arc3/prvsiyan/v017__scriptVersionId-356491543/source.ipynb`
- Exact local TAAF bundle:
  `research/vendor/taaf-bundle/`
- Corresponding notebook:
  <https://www.kaggle.com/code/prvsiyan/arc-agi-3-stock-taaf-action7-shadow>
