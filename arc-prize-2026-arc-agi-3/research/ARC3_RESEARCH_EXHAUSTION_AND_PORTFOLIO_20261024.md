# ARC-AGI-3 Research Exhaustion and Candidate Portfolio

Time:

- UTC: `2026-10-23T19:23:47Z`
- UTC+8: `2026-10-24T03:23:47+08:00`

## Scope

This audit consolidates the completed public-notebook, exact-version,
source-dataset, generated-game, rule, and license exploration. It records what
is resolved, what is externally unavailable, and which candidate should be
tested next.

## Evidence universe

- 56 competition discussions;
- 99 deduplicated competition-scoped kernel records;
- 19 immutable notebook versions archived;
- 15 archived notebooks sharing the exact 499 KB Franzen harness patch;
- exact 73-file MIT TAAF source bundle;
- exact `lordhansolo` v293 data input at dataset version 297;
- 11 independently generated Skyfall games covering 85 levels;
- official rules, data description, and code requirements fetched and audited.

## Consolidated findings

### 1. Base identity is resolved

- Franzen v1 scored `34.30`.
- `prvsiyan` v17 scored `30.65`.
- Our memory candidate uses the exact same harness patch and byte-identical
  73-file source bundle.
- Patch SHA-256:
  `07fd859e7ce7ad8ac8a2f8f726d862660c1be1abc97560a63b5985703ddf7f4f`.

The candidate's low `25.78` result is not explained by “wrong base source”.
The remaining explanations are run variance, hidden-set transfer, memory
integration, or allocation/terminal-state behavior.

### 2. Score distributions must be separated

Two different samples answer different questions:

| Sample | Mean | SD | Interpretation |
|---|---:|---:|---|
| Selected best versions sharing the patch | 31.961 | 1.530 | upper-biased archive view |
| Repeated copied submissions | 25.77 | 3.93 | one-run expectation |

Additional direct controls:

- `prvsiyan` v16 `27.83`, v17 `30.65`: nominally the same recipe, with v17
  adding reliability/input validation.
- `lalalia9` v1 `31.46`, v2 `26.70`: all 11 code cells byte-identical.
- Franzen v1 `34.30`, v3 `33.68`: 10/11 code cells identical; the sole change
  affects interactive demo setup and is overridden during a true submission.
- Sujan v9 `31.93`: memory hook reads disabled/wrong-shape state and the
  watchdog counts prompts, not actions. Only the level-1 priority floor remains
  a defensible later mechanism.

This is why a single public number cannot select a mechanism.

### 3. The public score record itself can be stale

The earlier local `lalalia9` snapshot showed v2 `0.00`. A fresh exact-version
archive now shows `26.70`. A processing-time zero must be re-read after scoring
terminates and must never be used immediately as a policy failure.

### 4. Existing capabilities are already in the base

Do not re-add these as “new” ideas:

- Action7/UNDO exposure;
- priority scheduler and tail fade;
- animation frames and diff images;
- frame-diff hints and action echo;
- stale-state and batch no-op guards;
- game-scoped persistent functions;
- upscale-10 current-grid multimodal history.

The candidate already contains them through the exact Franzen patch.

### 5. Public checks miss hidden transfer risk

The `lalalia9` paper-track summary reports that prompt compaction and 12
streams instead of 10 looked neutral on public simulations but lost roughly
7-8 hidden points. Keep the 10-stream control and require cold hidden evidence
or a defensible simulator.

### 6. The generated game panel is useful but incomplete

Skyfall panel:

- 11 games / 85 levels;
- 2,266 canonical actions replay frame-for-frame;
- 11/11 reach `WIN`;
- all 55 validated seed instances start deterministically;
- official offline Arcade scorecard reaches `100.0` on canonical replay;
- exact TAAF `GameAPI` start/action/finish/score smoke passes on 11/11.

Limits:

- only one winning trajectory per game;
- no failed/recovery trajectories;
- all exploration labels empty;
- 30/46 official vocabulary terms covered;
- missing static hazards, topology wrap, plate gates,
  swapping/terraforming, and program composition;
- all refusal feedback is visible.

Use as a secondary OOD/tool-stress panel, never as a hidden-LB estimator or
direct exploration-SFT source.

### 7. Licensing is an execution risk, not only a research detail

- Competition rules permit external data/models under the Reasonableness
  Standard.
- Winners need CC-BY 4.0 and open-source AI deliverables, with limited
  exemptions for incompatible pretrained models/data.
- Franzen source, Pennyroyal source, TAAF sources, and Skyfall are verified
  Apache/MIT components.
- The Pennyroyal Kaggle dataset aggregates dependencies under an `unknown`
  metadata license, and the Kaggle target/drafter model pages have no declared
  licenses.
- Qwen weights use the Qwen Community License rather than Apache-2.0.

A dependency/SPDX inventory or Host clarification is required before treating
the current candidate as Final-Submission-ready.

## Remaining external gaps

These cannot be resolved from the current workspace without external state:

1. Displayed `45+` scores could not be matched to immutable sources because the
   latest bounded enumeration returned HTTP 429 and prior attempts were also
   rate-limited.
2. The `lalalia9` paper-track writeup could not be found through one targeted
   search; only its executive summary in notebook v2 is available.
3. Exact `lordhansolo` v298 source could not be archived after a 90-second
   request and one 180-second retry; no further retry was made.
4. Hidden per-game allocation and terminal logs for our prior public scores
   (`25.78`, `30.23`)
   submission are not exposed.
5. The pending-result gap is closed: ARC3 memory-only scored `30.23` and ARC2
   scored `29.03`. Private-LB outcomes and hidden allocation logs remain
   unavailable.

No further broad public source crawl is justified at this point. Additional
requests would repeat the same evidence or risk another rate limit.

## Candidate portfolio by information per unit cost

### 1. Read the pending memory-only result

Completed: memory-only `57567132` scored `30.23` (rank `650/4770`).

The score is now terminal. Compare `30.23` against the same-code
`31.46 / 26.70` sample and the repeated-copy distribution. It is above the
three-run memory mean but cannot isolate memory because D-prime was removed at
the same time.

### 2. Visual upscale 4 A/B

Controls:

- base: upscale 10;
- treatment: upscale 4;
- everything else frozen.

Why first:

- one runtime variable;
- direct image-token evidence (`13.47%` of prompt at 10x);
- exact high-iteration `lordhansolo` v297 also uses 4x and a 65,536-pixel cap;
- no new model-format compliance.

Gate on completion first, then image tokens, actions, cache behavior, and RHAE.

### 3. Soft prediction ledger

Do not make the mandatory prediction gate the default. First record whether the
model supplies a usable prediction and truncate only a supplied batch after its
first mismatch.

Why:

- exact v297 asks for a clear probe or plan;
- later v305 explicitly permits action without full certainty;
- mandatory formatting risks reducing action throughput.

### 4. Test-backed persistent modules

The Franzen base already has persistent functions. The incremental idea is
atomic module saves with frozen-observation tests, counterexamples, and
`load_module`/`read_module`.

This should be ported only as a separate mechanism after the visual branch.

### 5. Priority floor / tactical watchdog

Keep the level-1 priority floor behind stronger mechanisms. Public evidence is
confounded and the same-code variance is large. Do not port Sujan's memory or
watchdog wrappers: the memory input is effectively constant and the watchdog is
prompt-count based rather than action-count based.

### 6. Exploration-rich fine-tuning

Do not train on winning-only trajectories. Any later fine-tune needs
game-disjoint evaluation and actual probe/contradiction/recovery segments.

## Release rule

A candidate advances only when:

1. source and input identities are frozen;
2. only one behavior variable differs from the matched control;
3. every game starts and acts;
4. artifact/schema checks pass;
5. the paired panel shows a completion-first gain larger than the observed
   noise;
6. the licensing package is acceptable;
7. the user explicitly approves any dev push or competition submission.

## Current state

The accessible public-information search is exhausted for the immediate
decision, and the two pending scores have now been integrated (`ARC2 29.03`,
`ARC3 30.23`). The next useful action is a controlled experiment, not another
pass over the same notebooks.

## Primary records

- `research/PUBLIC_NOTEBOOK_STRATEGY_20261023.md`
- `research/PRVSIYAN_ACTION7_SHADOW_AUDIT_20261024.md`
- `research/LORDHANSOLO_TAAF_SOURCE_AUDIT_20261024.md`
- `research/LALALIA9_MEMORY_RESCORE_AUDIT_20261024.md`
- `research/SUJAN_V9_MECHANISM_AUDIT_20261024.md`
- `research/SKYFALL_GENERATOR_AUDIT_20261024.md`
- `research/ARC3_RULES_AND_LICENSE_AUDIT_20261024.md`
- `research/ARC3_SOURCE_IDENTITY_20261024.json`
