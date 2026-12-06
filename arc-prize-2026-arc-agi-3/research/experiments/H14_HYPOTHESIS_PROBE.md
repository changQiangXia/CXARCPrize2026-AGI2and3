# H14: Trigger-Only Hypothesis Probe

Registered at `2026-10-24T15:11:27Z`; revised before any model A/B at
`2026-10-24T19:20:22Z`.

## Hypothesis

After a context drain, a sustained no-progress interval, or a confirmed interior
state cycle, a compact request to compare two explicit goal hypotheses and
spend one action on a discriminating probe will improve completion. The target
is score through additional completed levels; the current serving speed is
acceptable, so a small amount of extra review is allowed when it changes the
next action.

The current base sets `ARC3_MEMORY_SECTIONS='off'`. A transcript audit of 374
dev turns found 13 context drains across all 10 games, while the model emitted
`Plan:` 64 times and `Goal model:`/`World model:` zero times. The candidate
therefore owns a minimal carry record containing only the goal hypothesis,
alternative, expected observation, and discriminating action. It does not
enable the base's full memory-section framework.

As a label-compliance precedent, the existing memory layer requested
`Rule for level N:` 48 times and captured 46 valid rules, a 95.8% capture rate.

Each checkpoint also receives deterministic grid evidence generated outside
the model: connected foreground colors/components, active bbox, latest changed
cell count/bbox, transition type, border-only HUD signal, and recent
period-1..4 state cycles. This reduces dependence on whether the model chooses
to invoke an inspection tool. It also reports up to three matched component
translation vectors so movement actions can be attributed to specific objects.

The action-effect operator compiles the most recent 32 transitions into:

- observed keyboard-control effects and dominant movement deltas;
- recent click coordinates and whether each click changed the board;
- controls not observed in the window;
- state-dependent actions whose effect is mixed across observations;
- up to three discrimination-ranked controls. A stable last control is offered
  first while the interior state has no cycle and the latest visible effect is
  not HUD-only or a no-op; risky states fall back to `mixed`, stable changes,
  inferred directions, then untried controls.
- inverse-direction hypotheses for unseen opposite controls when a stable
  observed direction implies the reverse movement.

After a checkpoint action executes, the next turn records its visible effect.
The next same-level checkpoint receives that result, closing the hypothesis
loop instead of merely restating the previous plan.

Audit: `research/ARC3_CONTEXT_DRAIN_AUDIT_20261024.md`.

## Candidate

- Directory: `kaggle_kernels/candidate_duck_memory_hypothesis_probe/`
- Notebook SHA-256:
  `8af63da75920b878da991fc69deb49e752f0812ff088343f81279212f7d918ab`
- Probe module SHA-256:
  `c618df312fe2a4de5da50cf562ab74a27a4941566c8fe6495bba54c25d5e51e2`
- State-evidence module SHA-256:
  `33a45ac0c29fbd9ba972aedb23f5029ab6a8e19f43bdae90bb01319e34423084`
- Control: `ARC3_HYPOTHESIS_PROBE=0`
- Treatment: `ARC3_HYPOTHESIS_PROBE=1`
- Trigger: context drain, persistent-cycle checkpoint after at least eight
  actions, or first no-progress checkpoint at 50 actions.
- Repeat: optional second checkpoint 180 actions later.
- Maximum: two probes per level.
- New-level checkpoint: disabled.
- Carryover: latest compact checkpoint record on the same level.
- State evidence: always-on at checkpoints, bounded to 1600 characters, with
  the action-effect table separately bounded to 420 characters.
- Repeat guard: an exact repeat is blocked once only when evidence is
  border-only or cyclic; a second identical call overrides the block.
- Cycle confirmation: the same interior period must recur on four distinct
  action numbers; repeated inspection turns at one action number are ignored.

The current model and serving stack, memory layer, scheduler, concurrency,
context limits, upscale, prompts, and game budget remain unchanged.

Runtime trigger metrics are written per game under
`/kaggle/working/hypothesis_probe_metrics/`; installation status is written to
`/kaggle/working/hypothesis_probe_install_status.json`.

## Trigger Evidence

Public Tufa Duck `example-run`, 25 games x 20 passes:

- 500 runs, 806 observed levels, 68,682 actions;
- 50-action threshold: 515 triggers;
- 436 triggers on ultimately incomplete levels (`84.7%`);
- 1.03 triggers per run on average.

Persistent-cycle audit with eight-action minimum and four confirmations:

- `13/25` ultimately incomplete levels trigger, for `24` checkpoints;
- only `5/17` completed levels trigger, for `8` checkpoints;
- earliest trigger is at action `8`; this is materially earlier than the
  50-action fallback.

This is mechanism-selection evidence, not a measured score delta. The cycle
rule can pre-empt some no-progress triggers, but any duplicate consumes the
single two-probe-per-level budget.

Completed memory dev:

- 10 games;
- 13 context drains;
- 1,246 environment actions;
- only 16 direct no-ops.

The current memory dev has few direct no-ops, so this experiment does not use a
single no-op as enough evidence. It requires a persistent interior-state cycle
on four distinct action numbers; direct repeats remain only a fallback signal
inside the checkpoint guard.

The operator replay over all 13 recorded context drains produced 936.5
characters on average (max 1094), with 8 local changes, 3 global changes, 2
border-only transitions, 3 detectable interior cycles, and 19 matched
component translations. See
`research/ARC3_STATE_EVIDENCE_AUDIT_20261024.md`.

The action-effect operator inspected 403 real transitions:

- 7/13 checkpoints produced keyboard-control effects;
- 9/13 produced click outcomes;
- 4/13 found at least one state-dependent mixed control;
- 7/13 produced ranked control candidates; mouse-only windows do not receive
  irrelevant keyboard rankings;
- on those seven control windows, the top-ranked probe matched the next action
  in three cases and differed in four; the conditional ranker improved this
  replay without using the next action as an input;
- 2/7 control windows produced three inferred inverse controls, all explicitly
  labeled as hypotheses;
- those three hypotheses were later executed 19 times in the recorded
  trajectories; 2/3 had at least one exact inverse-delta confirmation and one
  did not, so this operator remains advisory;
- action-effect text averaged 186.7 characters (max 253);
- the duplicate probe ranking was removed and merged into the primary list;
- combined evidence averaged 1061.8 characters (max 1251), below the 1600 cap.

These checks establish operator coverage, decision divergence, and boundedness,
not a score gain.

## Successful-route ranking audit

The CC-BY-4.0 `maoxin123/arc3-25-optimal-solutions` dataset provides verified
world-record actions for 25 public games (credit: Xin Mao and the ARC-AGI Open
Source Community, 2026). The audit restored engine states and
executed each ranking's probes at fixed within-level checkpoints:

- `24` games, `623` checkpoints;
- `m0r0` excluded after a counterfactual action exceeded the bounded audit
  timeout;
- zero recorded probe errors in included games;
- successful-only routes: the risky-state fallback is covered by deterministic
  unit tests, but no successful-route checkpoint entered that branch.

At 623 checkpoints:

- prior unconditional rank-1 canonical-state hit: `153/623 = 24.6%`;
- stable continuation: `248/623 = 39.8%`;
- any exposed probe hit: `260/623 = 41.7%` to `306/623 = 49.1%`;
- paired rank-1 delta: `+12.3` percentage points;
- game-cluster bootstrap 95% lower bound: `+8.8` percentage points;
- `13` games improved, `11` tied, `0` regressed.

This evidence selects the state-conditioned continuation ranker. It does not
show a hidden score increase. Audit:
`research/ARC3_OPTIMAL_ROUTE_RANKING_AUDIT.md`.

## Click-selection operator audit

The prior click heuristic exposed up to three centers of the largest component
for each color and then selected one. The new operator instead:

- excludes large-span HUD components touching the board border while allowing
  compact edge objects;
- enumerates all remaining connected components;
- tracks the component hit by each recent click;
- after two nearby clicks on the same color/shape, offers the nearest matching
  component center as a `repeat click target` hypothesis.

The native-engine audit covers the six click-heavy public games and all 701
windows immediately before a verified next click:

- legacy largest-object heuristic: `0/701` canonical future-state hits;
- HUD-filtered all-component fallback: `210/701`;
- spatial-repeat operator: `218/701`;
- exact next-action matches: `86`;
- zero probe errors;
- paired delta over legacy: `+21.0` percentage points;
- game-cluster bootstrap 95% lower bound: `+6.1` percentage points;
- `6` games improved, `0` tied, `0` regressed.

The corpus contains successful routes only, so this is operator-selection
evidence rather than a hidden-score estimate. Audit:
`research/ARC3_CLICK_OPERATOR_AUDIT.md`.

## Mixed control/click modality audit

The click audit was extended to 12 games with consecutive mouse actions,
including mixed control/click games. The candidate rule is deliberately
narrow: a repeated click target may take priority over control fallback only
when the state is safe and `INTERACT` is unavailable.

At 1,298 verified consecutive-click windows:

- `bp35` is excluded because its local counterfactual pass exceeded 600 seconds;
  a counterfactual-free replay finds `0` repeat candidates and `0` unique
  successors among its `152` clicks, so the final guarded rule is inactive;
- current control-first click fallback: `237/1298`;
- repeat or unique-successor click-first with the `INTERACT` guard:
  `315/1298`;
- exact next-action matches: `154`;
- zero execution errors;
- paired against current fallback: `+5.6` percentage points;
- `2` games improved, `10` tied, `0` regressed.

An unrestricted last-click priority was also tested and rejected as the main
rule: it improved the public mixed games but reduced native-Skyfall
canonical-state hits from `42/95` to `37/95`. Adding the observable
`INTERACT` guard restored Skyfall to `42/95` while keeping the mixed-game
gain. Audit:
`research/ARC3_CLICK_OPERATOR_MIXED_AUDIT.md`.

The unique-successor branch is also independently positive on Skyfall:
canonical-state hit rises from `42/95` to `48/95`, and rank-1 rises from
`39/65` to `45/65`, with zero probe errors.
On the public mixed panel it adds `9` canonical hits over the repeat branch,
all on `dc22`, with no game regressions.

A learned 19-feature listwise click ranker was tested with
leave-one-game-out validation. Its top-1 accuracy was `15.4%`, versus `32.0%`
for the production fallback, so it was rejected and is not embedded in the
candidate. Audit: `research/ARC3_CLICK_RANKER_AUDIT.md`.

Two additional uniqueness branches were tested against the native engine:

- shape-only uniqueness regressed six games relative to the current fallback;
- area-only uniqueness also regressed six games;
- the intersection of both uniqueness conditions added one hit from one
  trigger and introduced no game loss, but the benefit is too small to justify
  another embedded branch.

None of these branches was adopted.

`su15` background-coordinate clicks remain unresolved at `2/60`. Its public
source maps clicks through puzzle-specific grid state and does not expose a
general geometric target rule. No game-ID-specific coordinates were added.

## Real-engine counterfactual audit

The generated Skyfall panel provides 11 executable games and exact canonical
trajectories. At 65 checkpoint prefixes the audit restores the native engine
state and executes the final exposed probe set:

- zero probe-execution errors;
- 95 exposed probes produced 85 effective board changes (`89.47%`);
- observed control probes changed the board in 90.4% at rank 1;
- control rank-1/rank-2 effectiveness was 90.4% / 86.7%;
- click-only rank-1 effectiveness was 92.3%;
- capping exposure to two controls or one click raised aggregate effectiveness
  from the unconstrained 76.77% baseline to 89.47%;
- rank-1 probes matched the verified next/future state on `45/65 = 69.2%`;
- all exposed probes matched a verified canonical state on `48/95 = 50.5%`,
  up from `36/95 = 37.9%` before the conditional ranker.

A three-click arithmetic extrapolation was also tested. It added one probe,
produced a noop, and reduced aggregate effectiveness, so the operator was
removed. Evidence:
`research/SKYFALL_OPERATOR_COUNTERFACTUAL.md`.

A direct same-state known-noop filter was also tested and reverted. It reduced
the exposed set from 95 to 93 probes and effective probes from 87 to 85
(`91.40%`) without removing any observed noop. The base harness no-op guard
already covers the exact-repeat case, so the additional filter was redundant.

The public Tufa p0 signal audit is consistent with the intended use: incomplete
levels have a `15.6%` no-op transition rate versus `6.2%` for completed levels,
and `9/25` incomplete levels ended in an interior cycle versus `0/17` completed
levels. This is older Qwen3.6 interaction data and only supports mechanism
selection.

The completed memory-v3 dev is less supportive but is retained as a warning:
the four-confirmation rule triggers on `2/47` completed levels and `0/9`
incomplete levels in that short 10-game slice. The current dev therefore does
not establish that this early-cycle branch improves the present model; only the
larger older public corpus supplies the outcome separation.

At the selected 50-action threshold, a batch-aware replay of the recorded memory
dev finds one no-progress checkpoint. It occurs on a level that completed later
in that short dev slice, and the next recorded batch contains five actions.
Therefore this run genuinely exercises the one-action contract but is only an
integration check; the public 500-run audit is the evidence for how often the
checkpoint occurs on incomplete levels in longer trajectories.

## Pre-Registered Evaluation

- Panel: `stable_screen`;
- passes: `4` per variant;
- paired seeds: `0,1,2,3`;
- exact same model, serving profile, game list, token budget, and wall-clock
  budget for both arms.

Promotion gate:

- at least `+1.0` paired mean RHAE;
- at least `+2` net completed levels;
- game-cluster bootstrap 95% lower bound above zero;
- no level-1 coverage regression;
- no zero-first-action or timeout regression;
- no more than six triggers per game;
- no more than 5% blocked-batch calls per trigger;
- tokens per action increase no more than 15% without a completion gain;
- hard-tail has no two-level regression and at least one positive replicate.

Kill rule:

- completion or level-1 coverage falls;
- the gain is driven by one game or one pass;
- the hard-tail regresses;
- the action contract causes excessive rejected calls;
- trigger and token overhead exceed the registered budget without a completion
  gain.

## Status

Local controller implementation, trigger audit, three independent
native-engine/verified-route operator audits, candidate build, `163/163`
tests, and static validation are
complete. No model A/B, remote dev, or competition submission has been run.
