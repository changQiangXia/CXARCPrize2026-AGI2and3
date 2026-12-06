# Skill transfer deep pass

Recorded:

- UTC: `2026-10-31T22:19:16Z`
- UTC+8: `2026-11-01T06:19:16+08:00`

## Scope

This pass went beyond the ARC-specific cards and checked structurally adjacent
competitions and the cross-case decision material:

- `kaggle-score-climb`:
  - `arc-prize-2024`;
  - `arc-prize-2025`;
  - `neurogolf-2026`;
  - `google-code-golf-2025`;
  - `nvidia-nemotron-model-reasoning-challenge`;
  - `ai-mathematical-olympiad-progress-prize-3`;
  - `maze-crawler`;
  - `autonomous-agent-prediction-beta`;
  - cross-case notes on integration, exact-match selection, Agent constraints,
    experiment discipline, and architecture rewrites.
- `agentic-kaggle-skill`:
  - validate-locally-before-offloading;
  - detached-run and log/artifact requirements;
  - producer/consumer separation;
  - code-competition failure debugging.
- `nvidia-kaggle-skill`:
  - public-intelligence capture;
  - bounded retry rules;
  - explicit approval before any externally visible action.

The result is not that every indexed method applies. The useful transfer is
mostly in representation, independent verification, exact-match candidate
handling, and engineering discipline.

## Strongest transferable findings

### 1. Representation normalization is a first-class ARC lever

Evidence:

- `arc-prize-2024`: the 21st-place solver's frequency-ranked color remap was
  reported as approximately `+2%` for a small pre-processing change.
- `arc-prize-2024`: Omni-ARC treated representation learning as the central
  objective and trained six related ARC task forms rather than only
  input-to-output examples.
- `arc-prize-2025`: shape prediction, augmented-view scoring, and position
  encoding were all material parts of otherwise different leading systems.

Implication for ARC-AGI-2:

- A genuinely untested inference arm is a task-wide, frequency-ranked color
  canonicalization view with an exact inverse map on output.
- This is not the already-tested random color permutation. Random permutation
  is an augmentation; frequency-rank canonicalization removes some of the
  model's need to infer which color roles are structurally important.
- It must be evaluated as an additional view, not as a global replacement.
  The incumbent views and `attempt_1` remain frozen.

Status: hypothesis only; no local or remote score evidence in this project.

### 2. The best missing verifier is an independent task relation

The current ARC2 candidate already has TTT and augmented-view NLL, but that is
still self-scoring under the forward relation. The public write-up identifies
reproducible misreading as the hard error class: 33% of shared wrong top-1
answers are the identical wrong grid in two seeds. More samples from the same
forward relation cannot reliably correct that.

Evidence from `arc-prize-2024`:

- Omni-ARC trained related directions including examples plus input to output,
  code plus input to output, and the inverse generation directions.
- This made related representations useful, although the public result does
  not establish that zero-shot reverse scoring will work for our checkpoint.

New falsifiable ARC2 experiment:

1. Reverse every demonstration pair from `input -> output` to
   `output -> input`.
2. Treat each existing candidate output as the reverse-task query.
3. Score the probability of the true test input under that reverse relation.
4. Compare this verifier with `score_kgmon` on a task-disjoint panel.
5. Promote only if it recovers at least one exact output with zero incumbent
   output loss, and does not depend on a threshold chosen after seeing the
   panel.

The first run may use the existing checkpoint without another full TTT sweep.
If zero-shot reverse scoring is inert, a small per-task reverse adapter can be
tested later, but it must not be assumed to help.

### 3. Vote count and NLL need different roles

`ai-mathematical-olympiad-progress-prize-3` found that vote share should lead,
with confidence or entropy only as a tie-breaker. This prompted a zero-GPU
audit on the ARC2 public candidate archives.

Result:

| Policy | Seed 0 | Seed 1 | Pooled |
| --- | ---: | ---: | ---: |
| current `score_kgmon` | `28.472` | `26.528` | `29.444` |
| count first, NLL tie-break | `28.056` | `25.556` | `26.806` |
| count first, beam-score tie-break | `27.361` | `23.472` | `24.722` |
| count only | `26.389` | `22.639` | `25.556` |

Count-first loses previously correct outputs in all three views. It is
rejected. Transferring an aggregation principle across competitions does not
mean transferring its ordering assumption.

### 4. Two passes are useful, but not every additional pass should be uniform

The public ARC2 measurement already agrees with the skill:

- pooling two seeds helps low-confidence outputs;
- full pooling adds competing wrong candidates on confident outputs;
- fixed task-disjoint nested selection showed that the full-data threshold
  result contains selection optimism.

The current NVARC pacer already:

- allocates a second pass from uncertainty;
- scales task budgets with measured training/decode time;
- skips tasks that cannot fit a training floor;
- avoids the removed boost levels.

Conclusion: adaptive compute allocation is already substantially implemented.
Do not replace it with another threshold sweep.

### 5. Self-ensemble checkpoints can beat repeated samples

`arc-prize-2025` reports that MindsAI's two-checkpoint self-ensemble beat two
times sampling by about `+6.2%`. This is not the same as our current A/B seed
sampling.

Potential ARC2 arm:

- train two per-task LoRA adapters with different initialization;
- keep only adapters that independently reproduce the demonstrations;
- rank candidates against both adapters;
- use a fixed support/NLL rule that abstains to the current selector.

This requires saving adapters and roughly doubling per-task compute. It is a
later experiment, not a quick addition to the current finalist.

### 6. Architecture rewrites dominate local polishing

`neurogolf-2026` reports:

- local optimization of an existing graph averaged `+0.05` per task;
- architecture rewrite averaged `+0.5` per task.

Translated to ARC2, improvements are more likely to come from a new candidate
generator or verifier than from another threshold over the same public
candidate pool.

Translated to ARC3, scheduler/prompt polishing has lower expected value than:

- increasing the number of completed current levels;
- improving goal/phase inference;
- preventing budget starvation and no-action collapse.

### 7. Exact-match workflows need a transactional promotion gate

`neurogolf-2026` 9th place combined:

- one durable task workspace;
- `backup -> experiment -> validate -> promote/restore`;
- strict checker over all examples;
- documented failed paths.

Our ARC work already follows much of this, but the following is now explicit:

- every new ARC2 operator or verifier gets a task-level before/after ledger;
- every ARC3 tool or prompt arm gets a game-level trace and a restore path;
- no arm is promoted because a diagnostic metric alone improved;
- a mechanism must be observed in traces, not merely installed.

### 8. Constraint handling remains the cheapest reliability win

`ai-mathematical-olympiad-progress-prize-3` found answer-range/format rules to
be among the highest-leverage single changes. The ARC3 analogue is not a
mandatory prediction grammar; it is:

- valid tool/action schema;
- one immediate retry after a no-action or truncated response;
- bounded context and deadline handling;
- fail-closed artifact checks;
- checked-plan abort at the first contradicted step.

The current AGI Boys v83 startup-safe kernel already contains the relevant
flags (`ARC3_STUB_DEAD_REASONING`, `ARC3_PREFER_TOOL_CALLS`,
`ARC3_STEP_VERIFICATION_HINT`, `ARC3_AUTO_FRAME_DIFF`). Installing more copies
of the same mechanism would add cost without new evidence.

### 9. Rule/search should remain dominant for interactive perception

`maze-crawler` and the simulation handbook favor a transparent scoring
function plus bounded search when the state is partially observable and rules
are still being inferred. This supports the current ARC3 direction:

- deterministic object/region candidates;
- bounded search over understood operations;
- model selects among compact candidates;
- prediction mismatch stops the remaining plan;
- an overridable guard protects the main path.

The weak point is not a lack of another pointwise ranker. It is goal/phase
uncertainty and candidate recall.

## ARC-AGI-2 ranked experiment queue

Only one GPU job may run at a time.

1. Finish and audit the currently running stable-seed matched panel.
2. Run a CPU-only reverse-scoring feasibility audit on a small fixed candidate
   set. Kill immediately if the checkpoint cannot represent the reverse task.
3. If feasible, run a serial 4-task GPU A/B:
   - control: current Koushik plus Astra;
   - treatment: forward selection unchanged, reverse verifier can only replace
     `attempt_2` after passing a predefined margin.
4. Test frequency-ranked color canonicalization as a separate view only after
   the reverse verifier result is known.
5. Do not combine reverse verification, color canonicalization, and a new
   checkpoint ensemble in one arm.

Promotion criteria:

- at least one net new exact output;
- zero loss of an incumbent exact output;
- `attempt_1` unchanged;
- positive paired task score;
- mechanism activation logged;
- no dependence on a panel-specific tie threshold.

## ARC-AGI-3 ranked experiment queue

1. Preserve the current v83 startup-safe dev candidate as the release control.
2. Analyze actual dev traces before proposing another mechanism.
3. Prioritize executed-action evidence from `checked_plan`, no-action recovery,
   and goal corrections over prompt wording.
4. For any future local ranking experiment, use semantic regions and bounded
   search rather than another pointwise absolute-coordinate ranker.
5. Require a game-disjoint panel and complete-game proxy before any online
   candidate.

## Rejected or downgraded ideas

- Count-first ARC2 selection: rejected from the public archives.
- Another broad top-k/threshold/score-weight search: rejected by prior
  experiments and skill boundaries.
- Mandatory prediction syntax on every ARC3 model action: too likely to turn a
  useful turn into a schema failure with the smaller target model.
- Global color normalization in ARC3: dangerous because colors may carry game
  semantics; use only coupled, parity-checked transformations.
- More simultaneous mechanisms: violates single-variable attribution and
  increases hidden-set variance.
- Training a new foundation model: outside project policy.

## Claim boundary

This note contains transfer hypotheses and one new CPU selector audit. It does
not authorize a kernel push, remote dev, dataset upload, or scoring
submission. No remote score is claimed.
