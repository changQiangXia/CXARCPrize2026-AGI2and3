# ARC3 Franzen Memory + Hypothesis Probe

This private candidate preserves the current memory-only base, which scored
`30.23` on submission `57567132`, and adds one behavior:

- after a context drain;
- after 50 actions without a level transition;
- after a persistent interior-state cycle is confirmed on four distinct action
  turns;
- optionally again 180 actions later, up to two probes per level;

the next model turn must compare a primary goal hypothesis with one alternative
and execute exactly one discriminating environment action. The controller
stores the compact goal/alternative/expected-observation record and injects it
at the next checkpoint on the same level.

At each checkpoint it also runs deterministic grid operators over the visible
frame and recent history:

- foreground connected-component counts by color;
- largest component size per color;
- active foreground bounding box;
- latest changed-cell count and bounding box;
- up to three matched component translation vectors;
- local/global/no-op/border-only transition classification;
- period-1..4 interior-state cycle detection.

The resulting compact evidence is injected directly into the prompt, so the
model does not need to decide whether to call `frame_diff` or inspect
segmentation before forming hypotheses.

At the same checkpoint, a bounded action-effect compiler summarizes the last
32 visible transitions. If the last control still has a stable local/global
effect and there is no detected cycle, HUD-only change, or no-op, that control
is offered first as a continuation. Only a risky or unproductive state falls
back to the prior `mixed -> changes -> inferred -> untried` probe ordering.
The model remains free to choose a different action.

For click states, the operator excludes large-span HUD components touching the
board border while retaining compact objects that legitimately sit on an edge.
It enumerates all remaining connected components instead of only the largest
object per color, and tracks which component each recent click hit. After two
nearby clicks on components with the same color and shape, it offers the
nearest matching component center as a repeat-click hypothesis. The risky-state
guard removes that continuation on a cycle, HUD-only transition, or no-op.

## Control

Set:

```text
ARC3_HYPOTHESIS_PROBE=0
```

The notebook then leaves the memory layer unchanged.

## Treatment

The notebook defaults to:

```text
ARC3_HYPOTHESIS_PROBE=1
ARC3_HP_NO_PROGRESS_ACTIONS=50
ARC3_HP_REPEAT_ACTIONS=180
ARC3_HP_MAX_PER_LEVEL=2
ARC3_HP_CONTEXT_DRAIN=1
ARC3_HP_NEW_LEVEL=0
ARC3_HP_CARRY_CHECKPOINT=1
ARC3_HP_MAX_CARRY_CHARS=250
ARC3_HP_EVIDENCE=1
ARC3_HP_MAX_EVIDENCE_CHARS=1600
ARC3_HP_MAX_ACTION_EFFECT_CHARS=420
ARC3_HP_REPEAT_GUARD=1
```

The checkpoint is natural-language and does not require a prediction grammar.
It never resets the game. During that turn, `action()` rejects a batch larger
than one before spending an environment action.

The base notebook has `ARC3_MEMORY_SECTIONS='off'`; this candidate deliberately
does not turn the whole base world-model framework back on. It carries only the
four compact checkpoint fields owned by the probe controller.

When the injected evidence shows a border-only transition or an interior cycle,
an immediate exact repeat of the prior action is blocked once. The model may
reissue the same action to override the guard, so a hidden timer/cooldown is not
foreclosed permanently.

Runtime artifacts:

- `/kaggle/working/hypothesis_probe_install_status.json`
- `/kaggle/working/hypothesis_probe_metrics/<runtime-directory>.json`

Per-game metric files are separated so concurrent games do not overwrite one
another's trigger and blocked-batch counters.

## Evidence

The public Tufa `25 x 20` benchmark contains 500 runs and 806 observed levels.
At a 50-action first threshold:

- 515 triggers;
- `84.7%` occur on levels that ultimately remain incomplete;
- `1.03` triggers per run on average.

The completed 10-game memory dev recorded 13 context drains. The local trigger
audit is:

- `research/ARC3_HYPOTHESIS_PROBE_TRIGGER_AUDIT.md`
- `research/ARC3_HYPOTHESIS_PROBE_TRIGGER_AUDIT.json`

A batch-aware replay of that dev finds one 50-action no-progress boundary. The
recorded next batch contains five actions, so the one-action contract is
actually exercised rather than merely installed.

The state-evidence operator was replayed over all 13 recorded context drains:

- mean rendered evidence: `936.5` characters;
- maximum rendered evidence: `1094` characters;
- effects: `8` local changes, `3` global changes, `2` border-only changes;
- interior cycles: `2` period-1 and `1` period-4.
- matched component translations: `19`.

Audit: `research/ARC3_STATE_EVIDENCE_AUDIT_20261024.md`.

The independent successful-route audit uses the CC-BY-4.0
`maoxin123/arc3-25-optimal-solutions` dataset. It restored and executed
counterfactual probes on 24 games and 623 checkpoints; `m0r0` was excluded
because one counterfactual action exceeded the bounded engine-audit timeout.
There were zero recorded probe errors in the included games.
Dataset credit: Xin Mao and the ARC-AGI Open Source Community (2026).

Against rank-1 canonical future-state selection:

- prior unconditional probe ordering: `153/623 = 24.6%`;
- stable continuation, with the conditional fallback used on risky states:
  `248/623 = 39.8%`;
- any exposed probe reaching a canonical future state: `41.7% -> 49.1%`;
- paired game bootstrap lower bound: `+8.8` percentage points;
- `13` games improved, `11` tied, `0` regressed.

The successful-only routes deliberately contain no cycle checkpoints, so the
risky-state fallback is tested by unit tests but not by this corpus. The result
supports the ranking mechanism, not a hidden-score gain.

Audit:

- `research/ARC3_OPTIMAL_ROUTE_RANKING_AUDIT.md`
- `research/ARC3_OPTIMAL_ROUTE_RANKING_AUDIT.json`

The click operator received a separate native-engine counterfactual audit on
the six click-heavy public games, covering 701 windows immediately before a
verified mouse action:

- prior largest-object-center heuristic: `0/701` canonical future-state hits;
- HUD-filtered all-component operator without repeat continuation: `210/701`;
- spatial-repeat operator: `218/701`;
- paired game bootstrap lower bound over legacy: `+6.1` percentage points;
- `6` games improved, `0` tied, `0` regressed, zero probe errors.

Audit:

- `research/ARC3_CLICK_OPERATOR_AUDIT.md`
- `research/ARC3_CLICK_OPERATOR_AUDIT.json`

For mixed control/click games, a safe repeat-click target may take priority
only when `INTERACT` is not available. On 12 public games with consecutive
click actions, adding the repeat target and a unique same-color/shape successor
raised canonical-state hits from `237/1298` to `315/1298`; two games improved,
ten tied, and none regressed against the current control-first operator. The
`INTERACT` guard removed a native-Skyfall regression observed when unrestricted
last-click priority was used. With the final unique-successor branch, Skyfall
rises to `48/95` canonical-state matches and `45/65` rank-1 matches.

`bp35` is excluded from this extended audit because its local counterfactual
run exceeded 600 seconds. A counterfactual-free replay found zero repeat
candidates and zero unique successors among its 152 clicks, so the final
guarded rule is inactive there.

Audit:

- `research/ARC3_CLICK_OPERATOR_MIXED_AUDIT.md`
- `research/ARC3_CLICK_OPERATOR_MIXED_AUDIT.json`

A learned 19-feature listwise click ranker was also tested with
leave-one-game-out validation. Its top-1 component accuracy was only `15.4%`,
below the `32.0%` production fallback, so it was rejected and is not embedded.
Audit: `research/ARC3_CLICK_RANKER_AUDIT.md`.

On the public Tufa p0 trajectories, the same lightweight signals separated
outcomes: incomplete levels had no-op rate `15.6%` versus `6.2%` for completed
levels, and 9/25 incomplete levels ended in a period-1..4 interior cycle versus
0/17 completed levels. These use the older Qwen3.6 trace, so they motivate the
operator but are not a score estimate.

## Status

The candidate passes local unit tests and static readiness. No remote dev or
competition submission has been started. The hypothesis requires a matched
control/treatment run before it can be called a score improvement.
