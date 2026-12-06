# ARC Candidate Release Checklist

Last updated:

- UTC: `2026-10-31T14:23:02Z`
- UTC+8: `2026-10-31T22:23:02+08:00`

No external action is authorized by this document. Kaggle dev push/run and
competition submission remain separate approval gates.

Kaggle quota state is user-managed and must not be polled automatically. Every
dev push, including a retry or a kernel switch, requires user approval for that
specific action before the command is run.

## Shared gates

- [x] Do not request a remote dev slot for a small mechanism delta, mere
  mechanism installation, an unpaired local mean, or a public-panel-only
  score change. First require behavioral activation, a matched control,
  independent task/game evidence, and a reproducible breakthrough result.
- [x] Competition submissions are treated as one-slot-per-day actions. No
  retry, exploratory submission, or blind resubmission is allowed.
- [x] Separate competition workspaces and local evaluators.
- [x] No foundation-model training from random initialization.
- [x] Training/TTT is serial; only one training process was started.
- [x] Candidate kernels are private and offline.
- [x] No credentials are embedded in candidate artifacts.
- [x] ARC3 submissions are scored: `57514138` = `25.78`, `57567132` =
  `30.23`, and `57815385` = `22.47`. The H84 click-guard run is rejected;
  no further submission is authorized without a new candidate.
- [x] ARC2 submission `57568963` is scored at `29.03`.
- [x] Explicit user approval is required before dev push/run.
- [x] Explicit user approval is separately required before any submission.

## ARC-AGI-2

Candidate:

`arc-prize-2026-arc-agi-2/kaggle_kernels/candidate_nvarc_adaptive/`

Frozen notebook SHA-256:

`d009f9f4b23677521e784c92264f177b35e490d2fc3313975f61190291dbef57`

Current local evidence:

- [x] Pixel-supermajority is held pending independent evidence; no dev request
  follows from the public-panel gain.
- [x] Attempt-1-wrong audit: 134 outputs have a wrong first attempt; 18 of
  those contain an exact A/B top-four oracle, 11 have both incumbent attempts
  wrong, and the frozen top-two rule recovers 3 of the 11. The remaining 8 are
  lower-rank selector targets, not permission to resweep thresholds.
- [x] Support-verifier OOF was positive but rejected: mean `+0.861`, zero
  losses, precision `21%`, but only one stable net-new output versus the
  pre-registered three-output and `+2.5` gates.
- [x] Frozen q=0.4 stress run was stopped at 79 preserved partial outputs to
  prioritize a verified public `31.94` source over the stale `29.03` lineage.
- [x] Archived exact verified `woguoat` triple-pass source and metadata; it
  uses the same local Qwen3-4B checkpoint.
- [x] Freeze the exact `31.94` source as an 11-cell control.
- [x] Reject q=0.4 rank fusion on that control (`-0.417`, one loss).
- [x] Build the hierarchical pixel-guard + Astra composite: local `+2.5`,
  three disjoint gains and zero losses; bootstrap `[0,+5.833]`.
- [x] Local four-task one-worker TTT smoke passed: control `3/4`, composite
  `4/4`, 130 candidates, three tail reruns, valid schema, attempt 1 unchanged,
  expert and pixel fail-open paths preserved.
- [x] Integration and selected CPU/GPU checks pass with `81` local tests.
- [x] Independent transformed stress panel passed after adding an A/B
  top-1-agreement rank-2 structural fallback: control `25.0`, treatment
  `50.0`, one recoverable gain, zero losses.
- [x] A second independent seed failed to replicate the stress gain: control
  `25.0`, treatment `25.0`, zero losses, but the only oracle was Pass-A rank-5
  and absent from Pass-B. Readiness is revoked:
  `held_seed2_failed_replication`.
- [x] Close the pixel / rank-2 selector after seed 3 placed truth at Pass-A
  rank `4` and Pass-B rank `3`, still outside both top-2 pools.
- [x] Validate an ID-blind horizontal framed-object motion expert on all 120
  public tasks: one exact trigger (`b5ca7ac4`), zero misses, and no other
  task touched.
- [x] Confirm the expert recovers the transformed task under three independent
  A/B TTT seeds with zero losses.
- [ ] Do not request dev for the current two-gain expert+Astra composite. It is
  `+1.667` with only two unsolved outputs covered, below the `+2.5` / three
  gain breakthrough gate.
- [x] Build and statically validate the local 15-cell semantic + Astra +
  guarded-pixel candidate.
- [x] Replay the finalizer through existing four-task TTT output: control
  `3/4`, composite `4/4`, attempt 1 unchanged, all output/schema checks pass.
- [ ] Do not request dev. The semantic gain still covers one underlying public
  task family and lacks a genuinely task-disjoint holdout.
- [x] Apply the provided-test coverage gate. The semantic expert triggers on
  `1/120` evaluation tasks, `0/1000` training tasks, and `0/240` test
  challenge inputs.
- [x] Reject the semantic/pixel/Astra candidate as
  `no_provided_test_coverage`; retain the build and replay only as negative
  evidence.
- [x] Audit Astra on all 240 provided-test tasks / 259 outputs: zero confident
  predictions and zero errors. Both symbolic overlays have zero hidden-test
  sample coverage.
- [x] Record that all 240 provided-test IDs and test inputs are duplicated in
  the public training split; do not describe this audit as private-rerun
  evidence.
- [ ] Require every future deterministic postprocessor to show positive
  provided-test and independent evaluation coverage before dev review.
- [x] Audit a strict simple-program portfolio: 18/1,000 training, 0/120
  evaluation, and 7/240 provided-test tasks, all triggered predictions exact.
- [x] Run real serial Qwen TTT on six covered tasks: baseline `6/6`, DSL
  composite `6/6`, zero incremental gain and zero loss.
- [x] Reject the simple-program hybrid. Do not integrate easy symbolic rules
  already solved by Qwen.
- [x] Audit zero-parameter KGMon/augmentation-NLL top-2 consensus:
  public `+2.083`, three gains, zero losses; targeted panel `+25`, zero
  losses; transformed seeds non-regressive.
- [ ] Do not promote the metric-consensus selector alone. It changes 45
  attempt-2 outputs with only three correct changes and has no uniform
  independent gain.
- [x] Reject local pixel-level ExtraTrees/RandomForest transforms. Although
  40-67 tasks fit their demonstrations exactly, none produced an exact
  held-out evaluation output.
- [x] Forced extra views recovered `8e5c0c38_0` on a six-task failure panel
  with zero loss and unchanged attempt 1.
- [x] Reject forced-all extra views: five of six tasks hit their budget.
- [ ] Do not integrate confidence-gated extra views until a second independent
  TTT seed reproduces the gain.
- [x] Simulate the matched combination of extra `.x` candidates, metric
  consensus and Astra: `27.361 -> 30.694`, five gains, zero losses,
  bootstrap `[+0.833, +6.667]`.
- [ ] Do not treat the combined simulation as an end-to-end result. The extra
  run was forced-all, timed out on five tasks, and used one seed.
- [x] Build the local gated-metric-Astra candidate with exact control hashes,
  original confidence-gated extra views, fixed attempt 1 and fail-open Astra.
- [x] Static validator passes and existing four-task TTT replay improves
  `3/4 -> 4/4` with all output/schema checks clean.
- [ ] Keep remote dev closed until second-seed extra-view replication and a
  runtime-feasibility check both pass.
- [x] Project gated runtime: base `24.33 GPU-h` for 240 tasks, conservative
  total `35.52 GPU-h`, about `74%` of the four-L4 twelve-hour budget.
- [ ] Treat runtime projection as supporting evidence only; actual remote
  admission, startup and completion remain unverified.
- [x] Second extra-view seed triggered 14 `.x` files without timeout but
  produced no exact `8e5c0c38_0`; control and treatment both scored `50.0`.
- [x] Withdraw the gated-extra candidate dev request. Do not push despite the
  user's conditional dev approval because the evidence gate failed.
- [x] Prepared a seed-X screen / seed-Y confirm stress panel with 8 source
  tasks and 12 transformed outputs. The task list is recomputed from the
  fixed candidate-recall rule, and the panel has no dev authorization.
- [x] Complete the active targeted panel. Its deployable overlay found one
  true seed-X-control opportunity, the frozen rule missed it, and the panel
  returned `kill`; the larger screen-confirm panel is cancelled.
- [x] Two-seed 120-task archive audit reproduced.
- [x] Fixed task-disjoint five folds.
- [x] Rank-fusion selector at `q=0.4`: `30.56%`, three gained outputs, none lost.
- [x] Threshold sensitivity is a no-loss `q=0.40–0.70` plateau; nested
  threshold-selection OOF is `28.89%`, so the headline gain is not treated as
  unbiased.
- [x] Paired bootstrap: `+2.08` points, 95% CI `[0, 5]`.
- [x] Matched ten-output local replay: `5.0` task units.
- [x] Generic learned and hard-constraint rerankers rejected.
- [x] Selection never leaves implicit `[[0]]` placeholders: missing outputs
  use an explicit, deterministic, shape-aware fallback and are counted.
- [x] `25/25` tests and static readiness pass.
- [x] Complete serial 120-task local TTT: A `120/120`, B tail `100/100`,
  zero timeout.
- [x] Complete local A+B submission replay: `26.944%` at default selection;
  selected candidate coverage `164/172`.
- [x] Freeze the runnable dev notebook and its fail-closed output checks.

ARC2 dev status:

- [x] Version 1 completed but was rejected: its 32-minute dev budget expired
  before model startup, so it trained zero tasks and selected zero adaptive
  candidates.
- [x] Reject v1 with the artifact audit in
  `arc-prize-2026-arc-agi-2/research/ARC2_DEV_V1_REJECTED.json`.
- [x] Fix the v2 dev budget, output directory, and fail-closed candidate checks.
- [x] Push private kernel v2 without creating a competition submission.
- [x] v2 trained all four tasks and produced five adaptive outputs.
- [x] Diagnose v2 terminal failure as a parent-process
  `ARC_COMMIT_TASKS` lookup, not a model/inference failure.
- [x] Replay the downloaded v2 candidates locally without another GPU run:
  all four known correct outputs reproduced, `3.0` task units (`2.5%`).
- [x] Fix the environment propagation in the local notebook; `25/25` tests
  and static readiness pass with SHA
  `d009f9f4b23677521e784c92264f177b35e490d2fc3313975f61190291dbef57`.
- [x] Obtain approval to push and run corrected ARC2 dev v3.
- [x] Push ARC2 kernel version 3 at `2026-10-23T17:15:16Z`.
- [x] v3 reached `COMPLETE`.
- [x] Download and audit v3 outputs: all checks pass, `valid=true`.
- [x] Reproduce five selected outputs, 167 fallbacks, and all four known correct
  outputs; local task-weighted replay is `3.0` task units (`2.5%`).
- [x] Obtain explicit approval for the ARC2 competition submission step.
- [x] Create ARC2 submission ref `57568963`; status `COMPLETE`, public score
  `29.03`.
- [x] Retrieve the leaderboard snapshot: rank `1667/3269`.

The full local report is
`arc-prize-2026-arc-agi-2/research/FULL_EVAL_FINAL.json`; the current static
report is `research/CANDIDATE_VALIDATION_RUNTIME_V2.json`.

## ARC-AGI-3

Early goal-fork branch:

`arc-prize-2026-arc-agi-3/kaggle_kernels/candidate_duck_memory_early_fork/`

- [x] Preserve the memory/H14 model, serving, scheduler, and existing
  action-effect operators.
- [x] Add one level-1 fork after eight actions.
- [x] Add at most one contradiction retry after `noop` or `border_only`.
- [x] Keep both calls inside the existing two-probe-per-level budget.
- [x] Audit early offsets: rank-1 successful-route canonical state selection
  rises from `25.0%` to `32.0%` at offset 4 and from `20.9%` to `37.9%` at
  offset 8; offset 8 is selected with bootstrap lower `+8.1` points.
- [x] Native Skyfall offset 8 reaches `9/16` canonical rank-1 probes with zero
  execution errors.
- [x] Tufa calibration gives `0.972` eligible level-1 forks per run at offset 8.
- [x] Pass `173/173` tests and `86/86` static checks.
- [x] Record the matched fork switch: control `ARC3_HP_EARLY_FORK=0`,
  treatment `ARC3_HP_EARLY_FORK=1`.
- [ ] Obtain approval for a matched remote control/treatment dev run.
- [ ] Do not submit this unmeasured mechanism.

Early fork plus coverage scheduler:

`arc-prize-2026-arc-agi-3/kaggle_kernels/candidate_duck_memory_early_fork_scheduler/`

- [x] Keep the non-rejected v1 early-fork operator branch.
- [x] Exclude the v2 mixed control/click stack after strict matched audit:
  any-state `293 -> 302`, rank-1 `243 -> 247`, both bootstrap lower bounds
  below zero.
- [x] Add a separately switchable level-1 priority floor: value `250` for the
  first `75` actions only.
- [x] Validate scheduler activation and idempotence against three scheduler
  modules.
- [x] Exact base-priority sensitivity rejects the floor: two-hour admission
  remains `95-97/110` for floor values `250-5000`, while the 9-hour proxy is
  neutral.
- [x] Do not promote or submit the scheduler candidate.
- [x] Pass `186/186` tests and `96/96` static checks.
- [x] Pre-register a 2x2 fork/scheduler factorial with four passes per arm.
- [ ] Scheduler branch is closed; do not spend remote dev on it.

Level-1 reset retry:

`arc-prize-2026-arc-agi-3/kaggle_kernels/candidate_duck_memory_level1_retry/`

- [x] Force exactly one `RESET` after `140` level-1 actions without a level
  change.
- [x] Limit retry to one per game and rebase the attempt after RESET.
- [x] Keep the failed hypothesis as a counterexample.
- [x] Open Tufa 25 x 20 proxy: level-1 coverage `12.40 -> 15.35`,
  gain `+2.955` (`+23.8%`), bootstrap lower `+0.085`.
- [x] Score proxy including RESET cost: `35.442 -> 35.834`,
  `20` wins, `0` losses, `5` ties.
- [x] Record `4/500` successful level-1 passes after the reset threshold as
  the principal risk.
- [x] Verify explicit RESET after up to `100` level-1 route actions on the
  public native engine: `25/25` exact visible initial-frame restores,
  `25/25` same-level, zero errors.
- [x] Pass `198/198` tests and `95/95` static checks.
- [ ] Obtain approval for a matched remote retry A/B.
- [ ] Do not submit this unmeasured mechanism.

Early fork plus retry stack:

`arc-prize-2026-arc-agi-3/kaggle_kernels/candidate_duck_memory_fork_retry_stack/`

- [x] Combine the surviving action-8 goal fork and action-140 one-shot retry.
- [x] Keep independent fork/retry switches for a 2x2 factorial.
- [x] Fix retry suppression after early-fork plus 50-action probes.
- [x] Pass `198/198` tests and `99/99` static checks.
- [ ] Measure both mechanisms independently and jointly on a matched remote
  factorial panel.
- [ ] Do not submit this unmeasured stack.

Current memory-only candidate:

`arc-prize-2026-arc-agi-3/kaggle_kernels/candidate_duck_memory/`

Frozen notebook SHA-256:

`7aec70b7e32ba81d1cd69c85f3facad8ab158676b79fe1e034f487aa4b7f0faf`

Current memory-candidate evidence:

- [x] Private RTX PRO 6000 v3 kernel reached `KernelWorkerStatus.COMPLETE`.
- [x] All 10 dev games ran, all 10 event/request streams parse, and every game
  has nonzero environment actions.
- [x] `solved_level_memory_status.json` reports `installed=true`,
  `enabled=true`.
- [x] Execution log records 47 solved levels, 48 memory queries, 46 captured
  rules, and 13 context-trim injections.
- [x] No fatal, traceback, CUDA, OOM, kernel-death, or benchmark-failure marker
  appears in the v3 execution log.
- [x] Complete downloaded output has no zero-byte files.
- [x] User explicitly approved one ARC3 competition submission.
- [x] Created ARC3 submission ref `57567132`; status `COMPLETE`, public score
  `30.23`.
- [x] Retrieve the leaderboard snapshot: rank `650/4770`.
- [ ] Run a matched base/memory control before claiming score uplift.

Prediction-gate branch:

`arc-prize-2026-arc-agi-3/kaggle_kernels/candidate_duck_memory_predgate/`

- [x] Add mandatory code-graded predictions to every paid action.
- [x] Reject missing/malformed predictions before any paid action.
- [x] Execute batches stepwise and stop at the first mismatch.
- [x] Preserve the existing base guards, memory layer, model, and serving stack.
- [x] Pass `105/105` local tests and static readiness.
- [x] Pre-register a paired stable-screen 4-pass control/treatment plan.
- [x] Prepare the fail-closed remote integration request and kill conditions.
- [ ] Obtain approval for a remote prediction-gate dev run.
- [ ] Do not submit this unmeasured mechanism.

Trigger-only hypothesis-probe candidate:

`arc-prize-2026-arc-agi-3/kaggle_kernels/candidate_duck_memory_hypothesis_probe/`

- [x] Preserve the memory-v3 model, serving, scheduler, and prompt stack.
- [x] Add only context-drain, persistent-cycle, and no-progress hypothesis
  checkpoints.
- [x] Carry the compact goal/alternative/expected-observation record to the
  next same-level checkpoint.
- [x] Inject deterministic connected-component, transition, HUD-border, and
  recent-cycle evidence at checkpoint turns.
- [x] Compile the last 32 transitions into a bounded control/click effect
  table, including untried controls and state-dependent mixed effects.
- [x] Infer unseen inverse-direction controls from stable observed movement
  and label them as hypotheses rather than commands.
- [x] Prefer observed control probes over object-center clicks when both are
  available; retain click probes for click-only states.
- [x] Cap checkpoint exposure to two control probes or one click probe.
- [x] Merge reason labels into the single primary-probe list and remove the
  duplicate `Probe rank` block.
- [x] Continue the last stable control when there is no cycle, HUD-only change,
  or no-op; retain `mixed`, changes, inferred, untried as the risky-state
  fallback.
- [x] Validate the ranker against 623 checkpoints from 24 verified optimal
  public routes: rank-1 canonical-state hit improved from `24.6%` to `39.8%`,
  game-bootstrap lower bound `+8.8` points, with 13 game wins and zero losses.
- [x] Exclude and document `m0r0` because one counterfactual action exceeded
  the bounded local engine timeout.
- [x] Re-run the native Skyfall audit: canonical-state hit improved from
  `36/95` to `42/95`, rank-1 from `25/65` to `39/65`, with zero probe errors.
- [x] Replace largest-object click ranking with large-span HUD filtering,
  all-component enumeration, compact edge-object support, and spatial-repeat
  click continuation.
- [x] Audit click operators on 701 verified next-click windows: canonical
  future-state hit `0/701 -> 218/701`, six-game bootstrap lower bound
  `+6.1`, six wins and zero losses.
- [x] Record click-continuation exposure, selected-action, effective, and noop
  telemetry per game.
- [x] Add an `INTERACT`-guarded mixed-modality rule: repeated click targeting
  may precede control fallback only when state is safe and `INTERACT` is
  unavailable.
- [x] Audit 1,298 consecutive-click windows: `237/1298 -> 315/1298`
  canonical hits, two game improvements, ten ties, zero regressions against
  control-first fallback; `bp35` excluded after a local 600-second timeout,
  while static replay found zero repeat or unique-successor triggers across
  its 152 clicks.
- [x] Reject unrestricted last-click priority after it reduced Skyfall
  canonical hits `42/95 -> 37/95`; the guard restores `42/95`.
- [x] Add a unique same-color/shape successor branch; guarded Skyfall then
  reaches `48/95`, with rank-1 `45/65`.
- [x] The unique-successor branch adds nine public canonical hits over the
  repeat branch, all on `dc22`, with no game regressions.
- [x] Reject the learned 19-feature listwise click ranker: leave-one-game-out
  top-1 `15.4%` versus production fallback `32.0%`.
- [x] Return the previous checkpoint action's observed outcome at the next
  checkpoint.
- [x] Replay the evidence operator over all 13 recorded memory-dev drains;
  board evidence, action effects, and the combined block stay below the
  registered `1600`-character cap (`1251` observed maximum).
- [x] Require four consecutive observations of the same interior cycle after
  at least eight level actions before a cycle checkpoint.
- [x] Audit persistent-cycle triggers: `13/25` incomplete levels (`24`
  triggers) versus `5/17` completed levels (`8` triggers).
- [x] Force at most one environment action during a checkpoint turn.
- [x] Separate per-game status files for concurrent games.
- [x] Audit the public Tufa 25 x 20 trigger distribution.
- [x] Confirm the 50-action threshold is exercised by current recorded dev
  traces while remaining near one trigger per public run.
- [x] Pass `163/163` local tests and static readiness.
- [x] Record exact notebook and module hashes.
- [ ] Obtain approval for a matched remote control/treatment dev run.
- [ ] Do not submit this unmeasured mechanism.

The frozen notebook SHA-256 is
`8af63da75920b878da991fc69deb49e752f0812ff088343f81279212f7d918ab`.
The registered plan has four paired passes per arm on `stable_screen`, with a
minimum `+1.0` mean RHAE, `+2` net completed levels, no level-1 coverage
regression, and no timeout/artifact regression.

Independent visual-upscale branch:

- [x] Build `ARC3_MULTIMODAL_UPSCALE=4` with `10` retained as the matched
  control.
- [x] Confirm the memory candidate is otherwise preserved.
- [x] Pre-register a paired stable-screen 4-pass experiment.
- [x] Record the measured 10x image-token share of `13.47%`.
- [x] Prior memory mechanism now has a terminal result (`30.23`, rank
  `650/4770`); the visual branch is eligible for a controlled next run.

Research update from the public-notebook audit: run the visual-upscale branch
before prediction gating. Upscale 4 has a much smaller compliance surface and a
directly measurable token diagnostic; prediction gating remains the higher-
upside but higher-adoption-risk experiment. The memory result does not expose
an action-control failure, so the original ordering remains.

The complete verification record is
`arc-prize-2026-arc-agi-3/research/DEV_RUN_MEMORY_V3_VERIFICATION.md`;
the authoritative downloaded output is
`remote_outputs/memory_candidate_dev_v3_retry/`.

Previous D-prime candidate:

`arc-prize-2026-arc-agi-3/kaggle_kernels/candidate_duck_dprime/`

Frozen notebook SHA-256:

`15baefcc1fb68a6460789b8fe7e5e7817a890c279b582ab7504348c499c8b684`

Current local evidence:

- [x] Exact RHAE evaluator and v7 event audit.
- [x] 15-game, outer-15, inner-10 scheduler simulation.
- [x] Local D-prime formula matches the candidate notebook exactly.
- [x] Embedded harness patch chain applies after Jupyter `%%writefile`.
- [x] 1200 seconds is required to cover measured first-trim times.
- [x] Dev-only gate census and context-drop detection.
- [x] `36/36` tests and static readiness pass.
- [x] No local score claim is made; the completion-risk proxy does not show a
  D-prime advantage over FIFO.

Outstanding:

- [x] User approved the private non-submission v8 full-panel dev and v9
  targeted revalidation runs.
- [x] Push and run the frozen v8 configuration.
- [x] Wait for terminal status without polling; inspect once.
- [x] Download outputs once and verify all sessions started.
- [x] Verify context trim and gate handover.
- [x] Record the result in `research/DEV_RUN_v8.md`.
- [x] Resolve the `g50t` zero-action boundary anomaly with targeted v9
  revalidation: 191 environment actions and one completed level.
- [x] User conditionally approved submitting v9 only after repair/revalidation.
- [x] ARC3 v9 submission reached `COMPLETE`; public score `25.78`.
- [x] Record the receipt, source identity, and post-mortem.
- [x] Archive recent high-score versions with exact source hashes and full
  version-score histories.
- [x] Verified our harness patch hash
  `07fd859e7ce7ad8ac8a2f8f726d862660c1be1abc97560a63b5985703ddf7f4f`
  matches Franzen v1 and the `30.65` `prvsiyan` v17 source.
- [x] Verified all 73 files in the pinned MIT TAAF source bundle by size and
  SHA-256.
- [x] Static compliance scan of the exact 499 KB patch found no official game
  IDs, environment-source paths, scorecard access, or unsafe sandbox imports.
- [x] Re-archived `lalalia9` v2 and corrected its stale `0.00` score to the
  current terminal `26.70`; its 11 code cells are identical to v1 (`31.46`).
- [x] Split Sujan v9's bundled changes and rejected its disabled/title-case
  memory hook and prompt-count watchdog as written; retained only the
  level-1 priority floor for a later matched experiment.
- [x] Re-read the official rules: external data/models are conditionally
  allowed, winner code is CC-BY 4.0 with open-source AI requirements and
  limited incompatible-pretrained-model exemptions.
- [ ] Resolve or explicitly accept the `pennyroyal-v253` unknown-license and
  MTP-drafter license risk before selecting a Final Submission.
- [x] Confirm the candidate D-prime cell is byte-identical to recent public
  versions scoring `30.80` and `32.59`.
- [x] Refresh public discussions and frontier ARC-AGI-3 research; record the
  public-25 saturation, runtime-zero, visual-memory, and prediction-gate
  evidence in `research/FRONTIER_STRATEGY_20261023.md`.
- [x] Add the model-free local experiment platform for fixed panels, prediction
  gating, visual evidence, layered memory, and repeated-pass comparisons.
- [x] Prepare and smoke-test the fixed-seed parametric-25 transfer environment.
- [x] Resolve the `lordhansolo` v293 source input to TAAF dataset v297
  (commit `d660724`) and preserve it separately from the later v305 head.
- [x] Add the 11-game Skyfall-generated OOD panel with source hashes.
- [x] Replay all 2,266 generated-game canonical actions frame-for-frame and
  smoke all 11 through the offline Arcade.
- [x] Replay all canonical trajectories through the official offline Arcade
  scorecard: 11/11 wins, actions `2,266`, panel score `100.0`.
- [x] Smoke the exact TAAF `GameAPI` over all 11 Skyfall games:
  start/action/finish/score passed with zero errors.
- [ ] Freeze exact base and D-prime controls in the same runtime/config.
- [ ] Add fail-closed input, model-server, game-count, first-action, and
  artifact canaries.
- [ ] Pre-register prediction-gated action, visual-memory, and structured-memory
  experiments against the same control.
- [ ] Add the frozen parametric-25 seed edition as a transfer validation panel;
  never train on it.
- [ ] Complete a paired 25-game local/replay panel before one-factor memory or
  scheduler tests.
- [ ] Reproduce the exact public base control and test one scheduler/memory
  change at a time before another one-slot submission.

Requested configuration and pass criteria:

`research/DEV_REQUEST_v8.md` and `research/DEV_REQUEST_v9.md`

## ARC2 global meta-SFT pilot

- [x] Build 256 leave-one-demonstration-out samples from training tasks only.
- [x] Exclude all evaluation and provided-test task IDs.
- [x] Train a 256-step rank-256 LoRA from the existing checkpoint.
- [x] Save only a `1.01 GiB` adapter, with no merged base checkpoint.
- [x] Pass a real adapter-load plus A/B TTT smoke.
- [ ] Do not promote the adapter until the fixed eight-task panel has at least
  one exact gain, zero losses, and no timeout.

## Stop conditions

- Any missing output must be filled only through the explicit deterministic
  fallback and counted; malformed or incomplete schema must fail closed.
- Any timeout-truncated run is censored, not a normal score sample.
- Any configuration mismatch invalidates the scheduler comparison.
- A dev run is not a leaderboard experiment and cannot create a submission.
