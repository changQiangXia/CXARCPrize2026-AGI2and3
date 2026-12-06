# ARC3 overnight candidate shortlist

Updated at `2026-10-29 09:15 Asia/Shanghai`.

## Online baseline

Best observed online score remains original memory-v3:

`57567132`, public `30.23`.

### Online-rejected base

`intoxicatinglips/arc3-memory-v3-adaptive-floor` v1

- matched dev mean `77.80`;
- 63 completed levels;
- 6 full wins;
- scoring submission ref `57746633`;
- user-confirmed public score **`0.00`**.

Adaptive-floor v1 is online-rejected. Its descendants require de-adaptation
before remote promotion.

## Rescue priority

Low-risk score challenger: **H71 length/stub plus scoring prompt**.

Deep context challenger: **H68 bounded summary/current**. H66 is its uncapped
A/B control; H67 is the conservative loss-policy arm.

Low-risk prerequisite challenger: **H70 length/stub only**.

### H70: length retry and dead-reasoning stub only

Candidate:
`kaggle_kernels/arc3_length_stub_safe/`

Notebook:
`6f18fa265630cea0d500a52f4877ceb8e1399609f30409530bc40c220fb4b3a4`

This keeps startup-hardened memory-v3 and adds only the known length-retry and
dead-reasoning fixes. Summary and adaptive control remain disabled.

Request:

`research/DEV_REQUEST_ARC3_LENGTH_STUB_SAFE.md`

### H71: length/stub plus scoring and pacing prompt

Candidate:
`kaggle_kernels/arc3_length_stub_scoring_prompt/`

Notebook:
`97c9e8d6cac67e4969eb32fce562bae3783684c6c3c88c0676e94904d8a85fe8`

H71 preserves H70 except for a 550-character `ARC3_SYSTEM_PROMPT_PREFIX`
describing the score's quadratic action cost, RESET cost, wall-clock pacing,
and hypothesis-class switching after repeated failures.

Evidence:

- public discussion `743060` reports hidden `1.12 -> 1.43` for this prompt
  concept on Qwen3.8-27B FP8;
- evidence class is source-claimed single-run evidence;
- its 64k context, lower-temperature, and fixed-archetype co-trials are
  negative and absent from H71;
- 31 fail-closed checks, deployment audit, and launcher dry-run pass.

Card:

`research/experiments/H71_LENGTH_STUB_SCORING_PROMPT.md`

### H73: step-verification prompt on H71

Candidate:
`kaggle_kernels/arc3_length_stub_scoring_step_verify/`

Notebook:
`658d0c1f34d292398a3f0dc39c952a661801dc92f6ba56a643d2934a6101d1e7`

H73 preserves H71 and enables the existing soft `ARC3_STEP_VERIFICATION_HINT`
switch. It targets the transferable part of public `arc-skill`: verify predicted
effects during multi-action plans and stop when a mismatch invalidates the
remaining plan. This is a prompt-only switch, not a port of arc-skill's external
runtime or mandatory prediction syntax.

Card:

`research/experiments/H73_STEP_VERIFICATION_HINT.md`

### H74: automatic textual frame diff on H71

Candidate:
`kaggle_kernels/arc3_length_stub_scoring_auto_diff/`

Notebook:
`ee008c590d6c1a1039e46f73b13c96a46beaab37c1cba3fccc635fef6f703a10`

H74 preserves H71 and enables the existing `ARC3_AUTO_FRAME_DIFF=1` switch.
The public Tufa proxy adds about 91 estimated prompt tokens per analyzer turn,
well below the existing 300-token automatic-diff budget. Frame-diff tool usage
is already 8.79% of unique tool calls, so automatic summaries may remove some
round trips but also risk duplicating the visual diff.

Card:

`research/experiments/H74_AUTO_FRAME_DIFF.md`

### H75: deferred H73 + H74 action-loop stack

Candidate:
`kaggle_kernels/arc3_length_stub_scoring_action_loop/`

Notebook:
`1ff25d2ea1a2fd3d2ea3a45415f648050802183cd47b13ae5a0b26a53de1b4f4`

H75 combines automatic object-level diffs with plan-effect verification. It is
locally valid but marked `ready_for_dev_request=false` until H73 and H74 pass
independently.

Card:

`research/experiments/H75_ACTION_LOOP_STACK.md`

### H66: pure summary/current rescue

Candidate:
`kaggle_kernels/arc3_pure_summary_current/`

Notebook:
`e8f0ec74774fda40750ee5d64d2804712fda9444f0bf97ac9c3270c86fa95763`

Why:

- adaptive-floor v1 scored `0.00` online;
- H66 starts from startup-hardened memory-v3 and removes the adaptive module,
  dynamic controller, capture cell, and circuit breaker entirely;
- only three summary/current patches and one pure env activation cell are
  added.

Request:

`research/DEV_REQUEST_ARC3_PURE_SUMMARY_CURRENT.md`

The direct baseline validation now uses the bounded H68 branch:

`research/DEV_REQUEST_ARC3_BOUNDED_SUMMARY_VS_STARTUP.md`

H65 (`arc3_summary_current_safe`) is retained as an intermediate ablation only.

### H67: conservative compaction fallback

Candidate:
`kaggle_kernels/arc3_pure_summary_current_compaction/`

Notebook:
`2b6fcad489e29eb70ae98297d6bd866aad60e50c02fb606802f1b156acf80912`

H67 is H66 with `ARC3_SUMMARY_REPLACES_HISTORY=0`. It provides the matched
conservative loss-policy arm on the same de-adapted base.

Request:

`research/DEV_REQUEST_ARC3_PURE_SUMMARY_COMPACTION.md`

### H68: bounded summary output

Candidate:
`kaggle_kernels/arc3_pure_summary_current_bounded/`

Notebook:
`2af8ddac66135d6924cc9ea4031cad2a90927703eb95e67e8ef8747a4e4badc6`

H68 keeps H66 exact except `ARC3_SUMMARY_MAX_GEN=4096`. The earlier H63
surrogate evaluation used a 384-token cap, and multiple generations reached
that cap. A higher-cap rerun of the four affected checkpoints measured a
handoff maximum of 407 tokens with no cap hits; compact still exceeded 1024 on
two cases. The 4096 ceiling therefore has strong local headroom and also blocks
compact rambling, but production Flash-Next remains unmeasured.

Request:

`research/DEV_REQUEST_ARC3_BOUNDED_SUMMARY.md`

### H69: balanced 12k summary interval

Candidate:
`kaggle_kernels/arc3_pure_summary_current_balanced/`

Notebook:
`1d2b59c24331e02932bc800e91ba6221d949da94098f24cf29c7afc51ac3dbf1`

H69 keeps H68's 4096 summary cap and changes only the summary interval from
8192 to 12288. The recorded startup trace proxy estimates 234 -> 168 summary
triggers across ten games, with busiest game 30 -> 21.

Request:

`research/DEV_REQUEST_ARC3_BALANCED_SUMMARY.md`

### H72: deferred balanced-summary plus scoring-prompt stack

Candidate:
`kaggle_kernels/arc3_balanced_summary_scoring_prompt/`

Notebook:
`52f54bbae2ca0607c459ddb6427e3bb6252167dcb70495531e5601ad4dd24002`

H72 preserves H69 and adds the 550-character scoring/pacing prompt. Static and
deployment validation pass, but the package is intentionally marked
`ready_for_dev_request=false`. It should be considered only after H71 and the
H68/H69 context branch pass independently.

Card:

`research/experiments/H72_BALANCED_SUMMARY_SCORING_PROMPT.md`

## Blocked adaptive descendants

The following candidates inherit `57746633 = 0.00` and must not be pushed
unchanged.

### P0: H60 public-parity summary replacement

Candidate:
`kaggle_kernels/arc3_adaptive_floor_semantic_replacement/`

Notebook:
`cd49f7231af26aece2735dcb0f089795fbc8bcc4ecd6d75b66d71542c008edcf`

Why:

- public `persistgym` code uses a 175k trigger in a 1,048,576-token context,
  replaces the summarized transcript, and made 120 compactions over 758 steps;
- the public S1 path reports mean RHAE 63.08 versus 9.24 for truncation;
- H60 differs from H59 only by `ARC3_SUMMARY_REPLACES_HISTORY=1`.

Risk:

- public evidence uses Gemini 3.8 Flash and one counted run per game;
- frequent replacement can destroy evidence or starve actions;
- the local 8,192 interval is calibrated from public compaction frequency,
  not fitted on our score.

### P1: H59 rolling semantic compaction

Candidate:
`kaggle_kernels/arc3_adaptive_floor_semantic_compaction/`

Notebook:
`b2ddfa80b6064ef11285c4e941863649d8317b1bc7dad04a3c1691271e8637e1`

Why:

- public discussion `752191` reports a 9.24 to 63.08 mean RHAE difference
  between direct truncation and summary compaction on four games;
- the frozen harness already implements scheduled summaries and
  summary-aware drain;
- H58 remains byte-exact as the control, so the matched pair isolates only the
  summary mechanism.

Risk:

- public evidence uses a different model and one run per configuration;
- each game may spend extra wall-clock and actions on summary requests;
- the summary may omit evidence needed for a later level.

### P2: H62 compact structured summary

Candidate:
`kaggle_kernels/arc3_adaptive_floor_compact_summary/`

Notebook:
`fe3edd8afaab98d79f9e578d801441c0929c395b2de2b5f5ca8f5e1f96a54f3d`

Why:

- compact structured prompt improved local fact recall `+10.56pp` and field
  coverage `+7.14pp` versus generic;
- mean summary length fell `11.55%`;
- all seven continuation field classes are required under a 900-character
  target.

Risk:

- this depends on H60's replacement policy surviving first.
- the surrogate is a 1.7B model, not the production Flash-Next.

### P2b: H63 seven-field handoff summary

Candidate:
`kaggle_kernels/arc3_adaptive_floor_handoff_summary/`

Notebook:
`3551411ad6d6a11199a588e25b9ece3ee26d1c2b62ec0cc1b7140ef8329280fa`

Why:

- on 40 checkpoints from the adaptive-floor dev run, H63 versus H62 improves
  game-clustered fact recall by `11.31pp` and field coverage by `32.14pp`,
  using `78.4%` of the summary length;
- on 25 independent public transcript holdouts, H63 improves fact recall by
  `12.27pp` and field coverage by `44.57pp` at approximately equal length;
- both game-cluster bootstrap intervals exclude zero, and more than `91%` of
  summaries use all seven labels.

Risk:

- the evidence remains a 1.7B prompt-quality surrogate;
- H63 is only interpretable as a prompt treatment after H62, and both still
  depend on H60's replacement path surviving full-game evaluation.
- **online blocker:** H63 inherits adaptive-floor v1, which scored `0.00`; it
  must not be pushed unchanged.

### P2c: H64 deterministic CURRENT repair

Candidate:
`kaggle_kernels/arc3_adaptive_floor_handoff_current/`

Notebook:
`d660e4d8f51252f57a550005ad42e3f945c7859398bc7ffc13737f49b9c23116`

Why:

- deterministic replay on recorded H63 summaries improves fact recall by
  `1.95pp` on the dev checkpoints and `5.33pp` on 25 public game holdouts;
- field coverage is non-decreasing and summary length grows by only 16-19
  characters;
- stale or incomplete runtime summaries are ignored and model-authored
  non-status evidence is retained.

Risk:

- this is a deterministic simulation, not a full-game score;
- any mismatch between `_last_step_summary` and the actual post-reset frame
  would inject stale metadata, so the implementation fails closed on stale or
  incomplete runtime summaries.
- **online blocker:** H64 inherits the `0.00` adaptive-floor base; de-adaptation
  is mandatory.

The previously recommended adaptive-floor/H64 pair is cancelled because the
control base itself is online-rejected.

### P3: H58 dead-reasoning context stub

Candidate:
`kaggle_kernels/arc3_adaptive_floor_dead_reasoning/`

Notebook:
`e07a151ab2138daf804983db82ae61e3d82e1f66bd0f01445a99b77a3162c80e`

Why:

- preserves H57's explicit truncated-reasoning retry classifier;
- enables the existing `ARC3_STUB_DEAD_REASONING=1` switch;
- two observed retries retained about 12.9k dead reasoning tokens in context;
- public discussion `743319` independently documents no-action collapse when a
  failed reply remains in recent history.

Risk:

- public evidence comes from a different model/adapter setup;
- the expected benefit is process reliability, not a guaranteed score jump.

### P4: H57 length-nudge retry classification

Candidate:
`kaggle_kernels/arc3_adaptive_floor_length_nudge/`

Notebook:
`c66660ef590e14c1c7169b649fda511b1fd2fd4f45e4b53e636de2b39965706a`

Why:

- five output-limit zero-tool responses in the incumbent, each consuming
  exactly 12,288 completion tokens;
- two occurred in `re86` at different points; both recovered, but retained
  about 12.9k extra prompt tokens on the immediate retry;
- the harness already contains the correct shortened-reasoning retry prompt,
  but pure reasoning truncation is not classified into that branch;
- one source-expression change, fail-closed on a unique anchor.

### P5: H54 competition scoring and pacing prompt

Candidate:
`kaggle_kernels/arc3_adaptive_floor_scoring_prompt/`

Notebook:
`7d18e97d490173ba2f22661980d251a26302aea8944a2b16374ff01aff032ac9`

Why:

- public discussion `743060` reports a bundled prompt change moving a hidden
  run from `1.12` to `1.43`;
- prompt explicitly states quadratic action cost, RESET cost, wall-clock
  pacing, and hypothesis-class switching;
- existing runtime hook verified with the frozen patched harness.

Risk:

- source model mismatch;
- single-run public evidence;
- could increase deliberation if interpreted as “think longer before acting.”

### P6: H52 stable image restore

Candidate:
`kaggle_kernels/arc3_adaptive_floor_stable_restore/`

Notebook:
`cd7bd2dbfe60b9940350617e949796892d9afa3aa4fd303e219b45a9bff295d6`

Why:

- 22 level-progress image restores in the incumbent;
- 18 reversed within five turns and 21 within ten;
- removes pressure-blind image upscaling while leaving image floor 4 intact.

Risk:

- expected behavioral effect is small;
- fixed replay found limited trigger exposure and cannot measure score.

### P7: H56 prefer tool calls

Candidate:
`kaggle_kernels/arc3_adaptive_floor_prefer_tools/`

Notebook:
`c0081cc06335b67c65da9a17f5fe555339896deef481269d31f858a12986c1c7`

Why:

- prevents some output-limit truncation before it happens;
- existing off-by-default harness switch;
- targets the measured zero-tool truncation mode.

Risk:

- can encourage tool-call spam;
- wall-clock is still consumed by tool calls, even if in-game actions are free.

### P8: H53 early-level image floor 6

Candidate:
`kaggle_kernels/arc3_adaptive_floor_early6/`

Notebook:
`fcb241507551506d5b3fafac92f9d795af504a52eb06fd7844a494b625fe62ca`

Why:

- targets `r11l` and `sc25`, which used image 4 in levels 1-3 and regressed;
- all observed full wins first reached image 4 at level 4 or later, or never.

Risk:

- small post-hoc cohort;
- `re86` improved with early image 4;
- fixed replay exposed possible effects on winning games.

## Rejected

### H61 structured summary

Retention improved on the local surrogate, but summary length rose from 688.3
to 1114.8 characters (`+61.97%`), failing the pre-registered ≤25% gate.

### H55 winner-suffix replay

Offline replay produced real score gains, but competition mode allows only one
scorecard run per game ID. The second run's RESET returns HTTP 400 and the card
retains one run. Candidate status is
`rejected_not_competition_eligible`.

## Recommended next wave

The highest-upside two-kernel experiment is H59 versus H60. It isolates
summary-replaces-history from the conservative summary-boundary drain while
retaining the same 8,192-token scheduler and no-action repair.

If replacement loses completed levels or causes action starvation, fall back to
H58's conservative dead-reasoning repair before extending the summary stack.
If H60 survives, H62 is the next single-variable compact-summary experiment.

Validation at this snapshot: full suite `607 passed`; score-climb doctor
`16 PASS / 1 allowed WARN / 0 FAIL`; H58-H62 package validators pass.

Do not combine candidates until one survives a matched run. No remote action is
authorized by this shortlist.
