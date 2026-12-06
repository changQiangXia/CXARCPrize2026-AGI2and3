# ARC3 Safe Evidence Loop Candidate

> Superseded for the current candidate by
> `research/ARC3_AGI_BOYS_CACHE_SAFE_CANDIDATE_20261026.md`. This file is
> retained as the historical record of the earlier safe-profile artifact.

Recorded:

- UTC: `2026-10-26T04:00:00Z`
- UTC+8: `2026-10-26T12:00:00+08:00`
- Status: locally ready; not pushed
- Predecessor: safe v3 no-progress removal; scoring ref `57641741` completed at
  public score `27.83`.

## Decision

The next candidate isolates one mechanism:

```text
frozen safe-v3 action policy
  + bounded lossless episodic evidence
  + evidence-linked playbook
  + on-demand programmatic retrieval
  + retrieval/adoption telemetry
```

It does not change the scheduler, active-stream count, model, serving stack,
prediction gate, early fork, epistemic tools, goal verifier, or no-progress
policy.

This directly implements the persisted requirement for a closed memory loop:

```text
observe -> store -> retrieve -> use -> validate -> invalidate or reinforce
```

## Why this candidate

- Safe v3 fixed the two hard regressions (`sb26`, `ft09`) but still had
  per-game RHAE instability.
- The rule-only memory result indicates that context helps only when irrelevant
  action/reasoning material is excluded.
- Public evidence identifies compaction and retained evidence as high-value
  harness levers, while also showing that adding a tool without measuring its
  use can yield a score-neutral result.
- The existing episodic controller already provides lossless event storage,
  stable evidence IDs, bounded retrieval, an evidence-linked playbook, level
  invalidation, and RESET-scoped demotion.
- The missing piece was adoption telemetry: whether the model actually invoked
  retrieval, cited evidence, referenced facts, and reached an action or effect
  after doing so.

## Treatment profile

Profile: `safe_evidence`

Retained from safe v3:

- rule-only solved-level memory;
- frequency-gated success-UCB top-3 prior;
- staged level-1 retry;
- runtime postprocess;
- phase failure guard;
- optional-tool risk control.

Added:

- episodic evidence enabled;
- evidence loop enabled;
- prompt cap `900` characters;
- at most six verified and two assumed facts;
- fact cap `140` characters;
- 32-transition retrieval window;
- per-game evidence-loop adoption metrics.

Still disabled:

- generic no-progress threshold;
- 180-action repeat probe;
- context-drain forced-action checkpoint;
- prediction grammar;
- early fork;
- epistemic controller;
- goal predicate verifier;
- scheduler/concurrency changes;
- training or fine-tuning.

## Adoption telemetry

Per game, the candidate emits:

```text
/kaggle/working/evidence_loop_metrics/<game>.json
```

Tracked fields:

- total model turns;
- retrieval turns;
- calls to `history_search`, `inspect_frame`, `read_pixels`,
  `state_action_lookup`, `scene_profile`, and `frontier_graph`;
- distinct transition IDs and playbook fact IDs referenced;
- retrieval turns containing an action call;
- retrieval turns followed by a new transition;
- retrieval turns followed by gameplay change;
- retrieval turns followed by level completion;
- retrieval turns followed by no-op/HUD-only effects;
- context-trim count;
- playbook prompt refresh/fallback count;
- active fact count;
- a bounded list of recent retrieval-turn records.

This is call-site/adoption telemetry, not a claim that retrieval caused a later
effect.

## Artifacts

Treatment:

- directory:
  `kaggle_kernels/candidate_duck_memory_safe_evidence_loop/`;
- kernel id: `intoxicatinglips/arc3-safe-evidence-loop`;
- notebook bytes: `628136`;
- notebook SHA-256:
  `17126e5faebb09c1d9be597d7e9df42abdaa1aeecc510016819be35cb1d431a8`.

Same-source control:

- directory:
  `kaggle_kernels/arc3_safe_evidence_loop_v3_control/`;
- kernel id:
  `intoxicatinglips/arc3-safe-evidence-loop-v3-control`;
- notebook bytes: `627092`;
- notebook SHA-256:
  `2f9282ad6c5759ea18fdcb3a706ede2d5007824b75b59bd5f07e7d31efee7e8e`.

The two notebooks differ only in:

- cell `0`: title/identity;
- cell `30`: default/profile settings.

All runtime cells are identical.

Evidence-loop module SHA-256:

`35bf46b2791e8dd6ba71e611ce11bec6abbbafc024ac4f80e3306f7f41c92e12`

Plan:

`research/experiments/plans/composite_safe_evidence_stage0.json`

Readiness:

`research/ARC3_EVIDENCE_LOOP_CANDIDATE_READINESS.json`

## Local validation

Completed:

- treatment/control static validation: pass;
- evidence-loop installation on the real `ToolAgent`: pass;
- evidence module embedded exactly once in each notebook;
- retrieval/adoption self-test: pass;
- no-progress and context-drain settings remain disabled;
- control/treatment difference contract: exactly `[0, 30]`;
- base Python suite: `467/467`;
- isolated Kaggle Python suite: `467/467`;
- recorded safe-v3 replay:
  - 10/10 games valid;
  - 1,439 actions replayed;
  - 1,439 stable evidence transitions;
  - 1,413 unique deduplicated frames;
  - no evidence-ID collisions or malformed events.

Replay audit:

`research/ARC3_EVIDENCE_LOOP_REPLAY_AUDIT.json`

## Remote gate after score observation

The score gate is closed: `57641741` completed at `27.83`. If this historical
branch is explicitly authorized later:

1. run one-pass Stage-0 safety;
2. require per-game episodic and evidence-loop telemetry;
3. require non-inert retrieval adoption on the treatment arm;
4. run four matched passes for screening;
5. run eight matched passes before promotion;
6. require completed-level wins > losses;
7. require RHAE wins > losses;
8. require positive net completed levels;
9. reject any stable control game regression or two-level loss.

The latest public-area scan is recorded at:

`research/ARC3_PUBLIC_SCAN_20261026.md`

## Main risks

- the model may ignore the retrieval instructions;
- a 900-character system block may still displace useful recent context;
- evidence citations may be performative and not affect action choice;
- playbook facts may be correct in one level and misleading in another;
- the event store may be adopted without improving level completion;
- the new wrapper may interact badly with the circuit breaker or sandbox
  process cleanup despite static/unit coverage.

## Claim boundary

This is a locally validated candidate, not a remote or hidden-score result.
Retrieval adoption is an instrumentation endpoint, not an RHAE claim.
