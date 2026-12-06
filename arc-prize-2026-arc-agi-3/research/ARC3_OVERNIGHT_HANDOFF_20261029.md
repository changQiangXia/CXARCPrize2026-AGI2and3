# ARC3 overnight handoff

Recorded at `2026-10-29 10:30 Asia/Shanghai`.

## 2026-10-30 01:26 H86 auto-evidence challenger

H86 is the most feature-complete local challenger:

- kernel: `intoxicatinglips/arc3-adaptive-toolkit-auto-evidence`;
- SHA-256:
  `7f3dfd49d9ee75b8923d65322dd6fbc367e0d46e6010ffaedfe482c1a64c4014`.

It adds one automatic behavior to H85: when the exact visible board repeats
within the same level, the next user prompt receives one compact line with:

- observed action effects;
- valid actions not yet tried in the matching history.

Novel states receive no additional line. The evidence is read-only and the
system prompt remains static.

Real ToolAgent rendering verifies exact repeat/no-op/untried output, clean
novel-state behavior, scoring-prefix preservation and all H84/H85 guards.

H86 passes 49/49 package checks and 7/7 host rendering checks. The staged
ablation is H85 control versus H86 treatment:

`research/experiments/plans/arc3_effect_table_vs_auto_evidence_dev_1p.json`

No push, remote dev, or scoring submission occurred.

Full report:
`research/ARC3_AUTO_EVIDENCE_20261030.md`

## 2026-10-30 01:24 H85 effect-table ablation

H84 remains the primary finalist. H85 adds one read-only helper on top:

- kernel: `intoxicatinglips/arc3-adaptive-toolkit-effect-table`;
- SHA-256:
  `aa068fd83b590aa23a0474baf52f8bbf2de402b508ff677e3abee9cc8602b11a`.

`effect_table()` summarizes, for the current exact visible board:

- actions already executed from that state;
- their visible effects;
- valid actions not yet observed in the current-level history window;
- a caveat for hidden timers/counters/inventory.

Real sandbox checks pass 9/9. A repeated state returns `UP -> noop` and the
remaining untried actions; a novel state returns all valid actions. The helper
does not call `action()` or mutate game state.

H85 passes 48/48 package checks. The staged ablation is H84 control versus H85
treatment:

`research/experiments/plans/arc3_click_guard_vs_effect_table_dev_1p.json`

No push, remote dev, or scoring submission occurred.

Full report:
`research/ARC3_EFFECT_TABLE_20261030.md`

## 2026-10-30 01:20 H84 primary candidate

The primary treatment is now:

- kernel: `intoxicatinglips/arc3-adaptive-toolkit-click-guard`;
- SHA-256:
  `4f0f63d39b6365de61ec36f253310e8645f76915cc454aaf98028f114c5ab8ee`;
- control:
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt`.

H84 contains:

- the exact v2 31.21 eight-tool planning/verification toolkit;
- level-1 overridable exact no-op guard;
- per-snippet exact repeat-state guard;
- per-snippet MOUSE-coordinate cap 10;
- the H70/H71 safety and scoring-prompt base;
- byte-exact original memory, harness patch, and gameplay policy.

Real sandbox behavior is verified:

- ten same-coordinate clicks execute;
- the eleventh is refused before action execution;
- the next snippet clears counts;
- an eleven-click batch is rejected before the host receives an action;
- both ordinary action calls and the verified executor use the guard.

Local evidence:

- repeat-state guard: 5 first-repeat groups and 146 post-repeat actions in the
  startup-hardened ten-game logs; zero in the adaptive logs;
- click cap 10: 1 startup group / 5 tail actions and 2 adaptive groups /
  2 tail actions;
- cap 6 was rejected because it would interrupt existing successful batches;
- death-repeat guard was rejected: only 58 repeated fatal actions in 68,682
  actions, and only 6 in the zero-score cohort.

H84 passes 52/52 package checks and 7/7 real sandbox checks. Deployment audit
passes through H84 and the matched-dev dry-run passes.

No push, remote dev, or scoring submission occurred.

Full report:
`research/ARC3_H84_COMPLETION_LOOP_STACK_20261030.md`

## 2026-10-30 00:58 H82 substantive treatment

H70/H71 are now treated as the safe control floor rather than the primary
treatment. The preferred next matched dev is:

- control:
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt`;
- treatment:
  `intoxicatinglips/arc3-adaptive-toolkit-cyclebreaker`;
- H82 SHA-256:
  `4ce0b632a8e8b19d18910e662cea6d5688e92f0256c0f8469c6bfa64a5064139`.

H82 adds the eight-tool public 31.21 planning/verification toolkit and an
overridable exact whole-frame level-1 no-op cycle breaker.

The exact public v2 source was archived:

- LB `31.21`;
- notebook SHA-256:
  `7b7f3f45271cc94bc0794ae555c226d87a6d8d064cefa5379d9eed9c46039090`;
- all 32 cell source strings are identical to the 28.09 v3 notebook.

The 500-history exact replay found:

- 1,885 level-1 repeated exact no-op state-action pairs (`2.74%`);
- 1,735 in zero-score runs (`4.57%`);
- 94/248 zero-score runs exposed;
- only 13/252 positive-score runs exposed.

H82 validation currently passes 47/47 checks. The toolkit installation smoke
passes with eight tools and a 16 KiB notes cap. Deployment audit passes for
H66-H82 and the matched-dev dry-run passes for both arms.

No push, remote dev, or scoring submission occurred.

Full analysis:
`research/ARC3_ADAPTIVE_TOOLKIT_CYCLEBREAKER_20261030.md`

## 2026-10-30 00:45 local dev-ready gate

H70 and H71 are locally ready for an explicitly authorized matched dev run:

- H70 control SHA-256:
  `6f18fa265630cea0d500a52f4877ceb8e1399609f30409530bc40c220fb4b3a4`
- H71 treatment SHA-256:
  `97c9e8d6cac67e4969eb32fce562bae3783684c6c3c88c0676e94904d8a85fe8`

The H70/H71 validators now compare directly against the original scored
memory-v3 notebook, not only against intermediate controls:

- original notebook SHA-256:
  `7aec70b7e32ba81d1cd69c85f3facad8ab158676b79fe1e034f487aa4b7f0faf`;
- solved-memory, harness patch, and gameplay-policy spans are byte-exact;
- H70 passes 33/33 checks;
- H71 passes 35/35 checks;
- deployment audit passes for H70-H79;
- prompt runtime rendering places the 550-character prefix once at the start;
- launcher dry-run validates both arms without pushing.

The project now has a root `pytest.ini` restricting bare `pytest` to `tests/`
with the repository root on `PYTHONPATH`. This prevents accidental collection
of third-party SGLang tests under `external/`.

Full regression:

```text
656 passed, 6 subtests passed in 74.82s
```

The H80 manifest was regenerated from its deterministic builder so its
10-field local no-op exposure block matches the current 500-run cycle audit.

No kernel was pushed, no remote dev was run, and no scoring submission was
made. The exact approval phrase is:

`批准 ARC3 length-stub-safe vs scoring-prompt matched dev，不提交`

Local readiness report:
`research/ARC3_LOCAL_DEV_READINESS_20261030.md`

## 2026-10-30 00:33 update

The latest submission receipt is now:

- ref `57746633`;
- candidate `intoxicatinglips/arc3-memory-v3-adaptive-floor`;
- public score **23.40**;
- best memory-v3 remains `30.23`;
- candidate is online-rejected.

The `0.00` record belongs to the separate v13 submission `57676764`; it must
not be assigned to adaptive-floor. Local adaptive dev was `77.801` versus
`67.493` but already verdict-inconclusive with a game-cluster interval
crossing zero. The hidden adaptive result has the opposite sign. Full analysis:

`research/ARC3_ADAPTIVE_FLOOR_23_40_ANALYSIS_20261030.md`

## Local candidate update
H76 is locally ready:

`kaggle_kernels/arc3_length_stub_scoring_memory_off/`

It changes H71 only by setting `ARC3_SOLVED_LEVEL_MEMORY=0`. The embedded
installer is verified as an exact no-op under that config. Notebook SHA-256:

`ef4d4e1c149795d77f4f3af2055797e68ac432521fa01f14f8822f8683275d23`

Memory exposure is material: 441/836 recorded dev requests contain the block;
median block size is 5,225 characters / about 1,607 surrogate tokens, and
1.77% of the complete request. The ten games contain only 22 distinct blocks.
Evidence:

`research/ARC3_SOLVED_MEMORY_EXPOSURE_20261029.md`

H77 is the conservative memory midpoint:

`kaggle_kernels/arc3_length_stub_scoring_rule_only_memory/`

It sets only `ARC3_SLM_FULL_LEVELS=0`, retaining memory rules and action counts
while omitting action traces and winning reasoning. Against the same observed
441 blocks, rule-only rendering cuts aggregate block tokens by `66.35%`.
Notebook SHA-256:

`d72ac18d43c5cfca6efc372b6d702f4dbd87bfcb8edfedb796be96b020fb75b9`

Plan:

`research/experiments/plans/arc3_scoring_prompt_vs_rule_only_memory_dev_1p.json`

The four-arm decision tree is:

`research/ARC3_MEMORY_ABLATION_TRIANGLE_20261029.md`

H78 adds the reasoning-only removal arm:

`kaggle_kernels/arc3_length_stub_scoring_memory_no_reasoning/`

It sets only `ARC3_SLM_REASONING_CHARS=0`, retains rules/action counts/action
traces, and removes the winning reasoning tail. Notebook SHA-256:

`517ef0129d21b5208f3778e86899fd11a4b410540a1c81e7507a2fbc47d35a7d`

Corrected action-trace transfer is weak:

- 45 adjacent transitions;
- first-action match `17.78%`;
- random distribution baseline `14.35%`;
- first-30 positional match `14.56%`.

An earlier parse accidentally carried actions across level boundaries; the
saved parser resets after `level_completed=true` and has a regression test.

`research/ARC3_ACTION_TRACE_TRANSFER_20261029.md`

H79 is the deferred combined finalist:

`kaggle_kernels/arc3_rule_only_memory_action_loop/`

It combines H77 rule-only memory, H73 plan verification, and H74 automatic
frame diff. Notebook SHA-256:

`a9900e371c0af38c78e1f142b59c87eea17fc32c4052442d6205bc41bb5c28f8`

`ready_for_dev_request=false` until all three components pass independently.

H80 is the exact overridable no-op guard on H71:

`kaggle_kernels/arc3_length_stub_scoring_noop_guard/`

The 500-history replay exposes substantial cycle behavior:

- 68,682 actions;
- exact no-op `11.44%`;
- positive-score no-op `6.06%`;
- zero-score no-op `15.79%`;
- repeated state-action `9.68%`.
- actionable repeated-noop state-action `3.31%`;
- positive / zero actionable rates `1.75% / 4.57%`.
- applying the actual level-2/non-RESET scope leaves only 387 actions
  (`0.56%`), all in already-positive runs;
- zero-score runs have zero H80-guardable actions because they never reach
  level 2.

Notebook SHA-256:

`bc2a442060b6ff6a717bb8e767b0e5a14c14b8529702b59c6d76876eaba054b2`

H80 uses whole-frame identity and permits immediate override, but it is
deprioritized because it cannot address the level-1 zero-score tail.

## 11:35 public increment

One bounded NVIDIA-skill scan found no new discussions and six new/updated
kernel rows.

- `laimerbotrolenk/lb-score-31-21`: versions `30.58`, `31.21`, `28.09`;
- `naileafalcon/arcmx`: no numeric public score;
- `kai57sh/arc-agi3-vlm-test`: best archived public score `0.12`.

The 31.21 notebook includes bounded A*/BFS, component clicks, exact XOR toggle
solving, simulator checks, and a first-mismatch executor. Its score spread
prevents whole-notebook adoption; the deterministic helpers are deferred until
H73 passes.

Report:

`research/ARC3_PUBLIC_INCREMENT_20261029.md`

The H71-vs-H76 one-pass plan is:

`research/experiments/plans/arc3_scoring_prompt_vs_memory_off_dev_1p.json`

The Tufa 500-history corpus has also been converted into 5,998 replayable
event anchors over 25 game clusters, with the existing 17/8 game split:

`research/ARC3_TUFA_EVENT_ANCHOR_BANK_20261029.json`

All 5,998 anchors have now been replayed against the exact public
environments:

- 500/500 runs replayed;
- 5,998 state hashes captured;
- 4,069 unique states;
- 1,929 repeated state rows;
- 0 level mismatches;
- 300/300 rich event boards match;
- no train/validation state-hash overlap.

`research/ARC3_ANCHOR_STATE_REPLAY_20261029.md`

Recommended matched-dev order after authorization:

1. H70 vs H71 scoring prompt;
2. H71 vs H77 rule-only memory;
3. H71 vs H73 step verification;
4. H71 vs H74 automatic frame diff;
5. H71 vs H78 no-reasoning memory as a conditional diagnostic;
6. H71 vs H76 memory-off endpoint;
7. H68/H69 summary/context branch;
8. H71 vs H80 only if revisiting action efficiency.
9. defer H72, H75, and H79 until their components pass.

## Hard boundaries

- Best observed online baseline remains memory-v3 `57567132`, public `30.23`.
- No kernel was pushed, no remote dev was run, and no submission was made.
- All candidate manifests still set push, remote dev, and competition
  submission authorization to `false`.
- Local training was not started. The only GPU job was serial summary
  inference with Qwen3-1.7B.

## Readiness

### H70: low-risk process branch

- Kernel:
  `intoxicatinglips/arc3-memory-v3-length-stub-safe`
- SHA-256:
  `6f18fa265630cea0d500a52f4877ceb8e1399609f30409530bc40c220fb4b3a4`
- Startup-hardened memory-v3 plus length retry and dead-reasoning stub.
- 29 checks pass.

### H71: low-risk score branch

- Kernel:
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt`
- SHA-256:
  `97c9e8d6cac67e4969eb32fce562bae3783684c6c3c88c0676e94904d8a85fe8`
- H70 plus the 550-character scoring and pacing prompt.
- 31 checks, deployment audit, and launcher dry-run pass.
- This is the first new candidate to consider after user approval.

Approval phrase:

`批准 ARC3 length-stub-safe vs scoring-prompt matched dev，不提交`

Dry-run command:

```bash
python -m src.push_arc3_matched_dev --mode length-stub-scoring-prompt
```

### H68: summary/context branch

- Kernel:
  `intoxicatinglips/arc3-memory-v3-pure-summary-current-bounded`
- SHA-256:
  `2af8ddac66135d6924cc9ea4031cad2a90927703eb95e67e8ef8747a4e4badc6`
- Summary handoff/CURRENT repair with a 4096-token summary cap.
- 30 checks and deployment audit pass.
- The expanded prompt evaluation strongly supports the handoff contract.

Approval phrase if this branch is chosen:

`批准 ARC3 memory-v3-startup vs pure-summary-bounded matched dev，不提交`

Dry-run command:

```bash
python -m src.push_arc3_matched_dev --mode summary-rescue
```

### H72: deferred finalist stack

- Kernel:
  `intoxicatinglips/arc3-memory-v3-balanced-summary-scoring-prompt`
- SHA-256:
  `52f54bbae2ca0607c459ddb6427e3bb6252167dcb70495531e5601ad4dd24002`
- H69 balanced summary plus the H71 scoring prompt.
- 33 static checks pass.
- `ready_for_dev_request=false` until both component branches pass.

### H73: step-verification prompt

- Kernel:
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-step-verify`
- SHA-256:
  `658d0c1f34d292398a3f0dc39c952a661801dc92f6ba56a643d2934a6101d1e7`
- H71 plus the existing `ARC3_STEP_VERIFICATION_HINT=1` switch.
- 30 static checks, deployment audit, runtime prompt render, and launcher
  dry-run pass.
- `94.83%` of startup-run paid actions and `94.92%` of adaptive-run paid
  actions occur inside multi-action plans, so the prompt is not exposed as an
  empty mechanism.
- Source: public `pbshgthm/arc-skill` commit
  `aebfe39f4bcae4a5c9216fa422c3d26ee8ee31cf`.

Approval phrase:

`批准 ARC3 scoring-prompt vs step-verification matched dev，不提交`

### H74: automatic textual frame diff

- Kernel:
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-auto-diff`
- SHA-256:
  `ee008c590d6c1a1039e46f73b13c96a46beaab37c1cba3fccc635fef6f703a10`
- H71 plus the existing `ARC3_AUTO_FRAME_DIFF=1` switch.
- 31 static checks, deployment audit, runtime prompt render, and launcher
  dry-run pass.
- Public Tufa proxy: 1,073 analyzer turns, mean 91 estimated prompt tokens,
  max 299; 8.79% of existing tool calls explicitly use `frame_diff()`.

Approval phrase:

`批准 ARC3 scoring-prompt vs auto-frame-diff matched dev，不提交`

### H75: deferred action-loop stack

- Kernel:
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-action-loop`
- SHA-256:
  `1ff25d2ea1a2fd3d2ea3a45415f648050802183cd47b13ae5a0b26a53de1b4f4`
- H71 plus both H73 and H74.
- 30 static checks, deployment audit, and runtime prompt render pass.
- `ready_for_dev_request=false` until H73 and H74 pass independently.

## New local evidence

Expanded summary checkpoint evaluation:

- 25 games;
- four positions per game;
- 100 checkpoints;
- fixed 17-game tune / 8-game holdout split.

Handoff versus compact:

- overall fact recall `+17.93pp`;
- overall field coverage `+41.57pp`;
- holdout fact recall `+18.78pp`, W/T/L `8/0/0`;
- holdout field coverage `+40.18pp`, W/T/L `8/0/0`.

Four checkpoints hit the initial 384-token cap. At 1024 tokens:

- handoff had no cap hits and a natural maximum of 407 tokens;
- compact still hit 1024 on two cases and produced 2399/2492 characters.

The 4096 production cap therefore has approximately 10x local headroom, but
production Flash-Next remains unverified.

Rare-event bank:

- 830 startup-hardened responses;
- seven output-limit responses;
- all seven recovered on the immediate retry;
- 86,016 failed completion tokens;
- seven positives and twelve unique matched controls.

## Verification

- full project suite: `641 tests`, all pass;
- H70, H71, H68, H69, H72, H73, H74, and H75 validators pass;
- patched `ToolAgent` rendering confirms the scoring prompt begins
  H71/H72/H73/H74/H75's system prompt exactly once and the H73/H74/H75 specific
  addenda are present;
- deployment audit passes for H66-H79;
- H71, H73, and H74 launcher dry-runs pass;
- P3 top-8 perception hints were rejected as a deterministic candidate pool:
  exact `2.75%`, within-2 `14.84%` on 182 public route clicks;
- H76 memory-off and H77 rule-only memory both pass their actual installer
  behavior checks, runtime prompt rendering, deployment audit, and launcher
  dry-runs;
- H78 no-reasoning memory also passes its actual renderer check; the corrected
  action-trace audit includes a level-boundary reset regression test;
- the 5,998-anchor exact state replay, its 15-check validator, and H79's
  deferred stack validation all pass;
- multi-action exposure audit passes across both recorded controller runs;
- score-climb skill doctor: `16 PASS / 1 external-link WARN / 0 FAIL`;
- GPU is idle after the serial evaluation.

## Recommended next action

Request approval for the H70 versus H71 matched dev first. After H71, H73 and
H74 are independent low-risk prompt branches. Keep H68/H69 as the next context
branch. Do not test H72 or H75 until their component branches pass.
