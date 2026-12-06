# ARC3 arc-skill transfer audit

Recorded at `2026-10-29 10:07 Asia/Shanghai`.

## Source

Public repository:

`https://github.com/pbshgthm/arc-skill`

Pinned commit:

`aebfe39f4bcae4a5c9216fa422c3d26ee8ee31cf`

Local read-only copy:

`research/public_arc3/arc_skill/`

No root `LICENSE` file was detected in the pinned snapshot. The repository is
therefore used as a source of playing-doctrine ideas; its code is not copied
into a candidate.

## Reported result

The repository reports, under a frontier model:

- 25/25 public games;
- 183/183 levels;
- 7,627 graded predictions;
- 443 prediction misses;
- 37.1% misses for single exploratory presses;
- 2.9% misses for planned sequences;
- 91.6% of presses executed inside plans;
- 115 context compactions.

These are author-reported results, not independently reproduced by this
project.

## Transferable mechanisms

### 1. Plan-level prediction

Every action in a plan has an expected effect. The runtime halts at the first
miss, so a wrong mechanic cannot consume the remaining action queue.

This maps naturally to the frozen harness's existing
`ARC3_STEP_VERIFICATION_HINT`, which asks the model to compare predicted and
actual effects in code and stop a batch when the mismatch invalidates the plan.

### 2. One-page state

The notes use three sections:

- Verified, with event IDs;
- Assumed/open questions;
- Plan.

On level transition, previous Verified claims become Assumed until re-tested.
This matches the project's layered evidence and solved-level memory design.

No additional notes layer is added: H63's seven-field handoff schema already
contains `CURRENT`, `VERIFIED`, `REFUTED`, `OPEN`, `PLAN`, `BUDGET`, and
`LIMITS`, and the expanded 100-checkpoint evaluation supports it over the
compact prompt. Porting a second note schema would duplicate state and risk
contradictions.

### 3. First-miss batch termination

Exploration remains one deliberate action at a time. Only predicted mechanics
are batched. A mismatch terminates the batch immediately.

The local harness already stops on terminal states, no-op/stale-state guards,
and target prediction mismatches where enabled, but H70/H71 do not require a
syntax-heavy prediction on every action.

## Deliberately not migrated

### Mandatory prediction grammar on every action

The public result uses a highly compliant frontier model. Requiring exact
prediction syntax from every response can turn a useful reasoning turn into a
schema failure on the smaller target model. The previous local prediction-gate
branch remains unmeasured at full-game level and is not bundled into H71.

### External `arc` runtime

H71 is already a complete Kaggle notebook with its own scheduler, model server,
tools, telemetry, and startup protections. Replacing that runtime with an
external CLI would be a high-risk integration, not a candidate optimization.

### Executable rules and A* tier

The optional rules model is plausible for a frontier coding agent, but several
local learned/rule planners have already failed complete-engine transfer. It
remains a later diagnostic, not a default policy.

## Candidate produced

H73:

- directory:
  `kaggle_kernels/arc3_length_stub_scoring_step_verify/`;
- notebook SHA-256:
  `658d0c1f34d292398a3f0dc39c952a661801dc92f6ba56a643d2934a6101d1e7`;
- control: H71;
- single change: `ARC3_STEP_VERIFICATION_HINT=1`;
- 30 fail-closed checks pass;
- deployment audit and launcher dry-run pass;
- patched `ToolAgent` rendering confirms the step-verification addendum appears.

Local batch exposure:

- startup-hardened: `67.14%` of action-bearing turns and `94.83%` of paid
  actions use multi-action plans;
- adaptive-floor: `69.20%` of action-bearing turns and `94.92%` of paid
  actions use multi-action plans;
- median batch size: `6`.

See `research/ARC3_BATCH_PLAN_EXPOSURE_20261029.md`.

H74 transfers the worded transition piece using the project's existing
automatic frame-diff renderer:

- notebook SHA-256
  `ee008c590d6c1a1039e46f73b13c96a46beaab37c1cba3fccc635fef6f703a10`;
- 1,073 public analyzer turns add mean `91.1` estimated tokens and max `299`
  under the existing 300-token budget;
- `72/819 = 8.79%` of existing unique tool calls explicitly use
  `frame_diff()`.

H73 and H74 are independent arms against H71, not a combined stack.

No push, remote dev, or competition submission exists.

## Next falsifiable state

If H73 is ever authorized for matched dev, traces must demonstrate:

- at least one multi-action plan with an explicit predicted/actual check;
- at least one batch terminated on mismatch, or a clear explanation that no
  mismatch occurred;
- no increase in tokens per completed level without a completed-level or score
  gain;
- no loss of an incumbent full win.

If the prompt is inert, reject it rather than stacking the full arc-skill
runtime.
