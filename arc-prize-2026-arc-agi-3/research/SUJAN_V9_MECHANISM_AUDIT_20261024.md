# Sujan v9 Mechanism Audit

Time:

- UTC: `2026-10-23T19:27:00Z`
- UTC+8: `2026-10-24T03:27:00+08:00`

## Source identity

- Notebook: `sujanmajhisuzan/arc-agi-3-m2-top-submission`
- Audited version: `9`
- Public score: `31.93`
- Notebook SHA-256:
  `7a81ec8edac685d645db4878550983d58a09d0acb70da6634134676ee927f81f`
- All-code SHA-256:
  `a96e7c95eeb7e5c1f5385a41ceb0b8deb08ede3f310111fa94a18f32154bbae1`
- Base harness patch: the same
  `07fd859e7ce7ad8ac8a2f8f726d862660c1be1abc97560a63b5985703ddf7f4f`
  used by our candidate.

Compared with Franzen v1, 7 of 11 code cells are byte-identical. The changed
cells cover input-path fallbacks, level-1 guards, the customization hook, and
launcher behavior.

## Claimed mechanisms

The customization cell describes three upgrades:

1. episodic solved-level memory;
2. tactical watchdog at prompt counts 18, 30, and 45;
3. level-1 scheduler priority floor.

It also changes other behavior:

- `ARC3_GUARDS_FROM_LEVEL` from `2` to `1`;
- enables `ARC3_NOOP_REPEAT_GUARD`;
- enables `ARC3_DEATH_REPEAT_GUARD`;
- adds path fallbacks and a four-game fast-test launcher branch.

Therefore a `31.93` run is not a three-variable controlled experiment.

## Upgrade 1: episodic memory is not effective as written

The wrapper stores at most one string:

```python
wm = getattr(self, "_summarized_knowledge", {})
rules = wm.get("World model", "").strip() or wm.get("Recent findings", "").strip()
rules = rules or "Mechanics observed and validated."
```

The exact base patch uses snake-case internal keys (`world_model`,
`recent_findings`) and, when `ARC3_MEMORY_SECTIONS=off`, both:

- refuses to update `_summarized_knowledge` from assistant text; and
- suppresses `_summarized_knowledge_lines`.

Sujan's setup leaves `ARC3_MEMORY_SECTIONS=off`. The wrapper therefore reads
empty title-case keys and falls back to the constant
`Mechanics observed and validated.` There is no evidence that useful solved
level rules were actually recorded.

This is a concrete implementation defect, not merely an unproven idea.

## Upgrade 2: the watchdog is not action-grounded

The hook increments `_consecutive_actions_on_level` every time
`ToolAgent._build_user_prompt` is called. Prompt construction also occurs for
inspection-only turns. The message calls this an “actions attempted” count, but
it is a turn/prompt count, not the environment action count used by the game.

The consequence is uncertain:

- it can fire after fewer actual actions than advertised;
- repeated inspections can prematurely consume the intervention checkpoints;
- it does not reset from the harness's authoritative action count.

Do not port this watchdog wrapper as a validated action-stagnation mechanism.

## Upgrade 3: level-1 priority floor is isolated enough to study

The priority wrapper is explicit:

```python
if state.level == 1 and state.actions < 75:
    value = max(value, 250)
```

It patches the same function in the scheduler, tool agent, and solver modules.
This is a clean candidate mechanism with a directly measurable diagnostic:
fresh level-1 game start/action rate and whether progressing games are starved.

It still needs a matched control because v9 also changed guards.

## Runtime settings

- 10 active streams;
- 120 initial tasks in a true submission;
- 532-minute per-game cap;
- upscale 10;
- no-op repeat guard on;
- death repeat guard on;
- level-1 guards on;
- memory sections off;
- persistent functions on;
- Action7/UNDO on.

## Decision

From Sujan v9, retain only:

- the level-1 priority floor as a later single-variable test;
- the idea of a spaced stagnation intervention, but reimplement it against
  actual environment actions and observed no-change transitions.

Reject as evidence:

- the title-case episodic memory implementation;
- any claim that the prompt-count watchdog is action-grounded;
- attribution of the `31.93` score to any one of the simultaneously changed
  mechanisms.

