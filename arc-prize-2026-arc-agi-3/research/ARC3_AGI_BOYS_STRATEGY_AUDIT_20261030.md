# ARC3 AGI Boys per-level strategy audit

Recorded:

- UTC: `2026-10-30T14:46:13Z`
- UTC+8: `2026-10-30T22:46:13+08:00`

## Decision

Build one isolated local challenger from the exact AGI Boys v83
`agi_control` profile:

- candidate:
  `kaggle_kernels/arc3_agi_boys_strategy_audit/`;
- kernel: `intoxicatinglips/arc3-agi-boys-strategy-audit`;
- only new behavior: append the Milestone 2 winner's strategy-audit prompt
  after a level has used 25% of the game's initial runtime allowance;
- reset that clock when the runtime level changes;
- never select or execute actions, and fail open on host/runtime errors.

This candidate is separate from the existing tree advisor and from the
conservative memory finalist. It is not pushed and has no Kaggle dev evidence.
The user's explicit per-push approval gate remains in force.

## Why this mechanism

Public discussion `744792` compares the three Milestone 2 winning solutions.
The `lordhansolo` solution scored public `23.84` and explicitly used a
strategy-audit prompt once a level had consumed about 25% of its game time.
Its stated purpose is to interrupt repeated progress claims by requiring the
model to distinguish observed facts from assumptions and either continue a
supported plan or run one discriminating experiment.

This is a small, separable treatment. Unlike merely rewriting the base system
prompt, it activates only on a public wall-clock boundary and therefore
preserves the original prompt prefix for most requests.

## Correction to the earlier gap list

A code-level audit of AGI Boys v83 shows that context watermarks are already
implemented:

- analyzer context window: `(116 + 12) * 1024 = 131,072`;
- maximum output reserve: `12,288`;
- effective input budget: `118,272`;
- hysteresis drain: `58 * 1024 = 59,392`;
- assistant history cap: `150`;
- assistant-turn drain: `30`;
- token-trim and turn-trim coalescing: enabled.

The ten-game v11 replay also shows one substantial prompt drop in 8/10 games,
with maxima between about `105k` and `117k` prompt tokens. Therefore "missing
context watermarks" was not a valid remaining gap. The remaining unactivated
winner mechanism is the strategy audit tested here.

## Trigger contract

For each game session:

1. Read the public `max_runtime_s_per_game` from the bound host session.
2. Read the current level from the runtime state supplied to `analyze`.
3. Initialize the level clock at the session's game start.
4. On a detected level change, reset the clock to the current turn start.
5. When `now - level_start >= 0.25 * max_runtime_s_per_game`, append the audit
   prompt exactly once to that analyzer turn.
6. After a successful due turn, move the level clock to that call's start.
7. If the host, runtime state, or timing payload is unavailable, do not alter
   the prompt.

The audit text is copied from the public winner's prompt rather than invented
locally. It asks the model to keep a supported plan moving, avoid experiments
that are merely confirmatory, and otherwise test one assumption that could
explain the stall.

The AGI Boys tool schema has no `plan` argument, so two references to
lordhansolo's `plan` parameter were replaced with equivalent local wording:
state the hypothesis immediately before acting, and retain the finding in the
next compact working summary. No new tool argument was added.

## Risk and evidence boundary

The source winner scored `23.84`, below AGI Boys v83's historical `35.35`.
That does not establish that the audit helps on this stronger lineage. It is a
mechanism-level lead, not a direct score transfer.

The public 10-game v11 replay cannot measure the counterfactual response to
this prompt. Its event files do not carry model response timestamps, and the
GPU-heavy production model cannot run on the local 32GB vGPU. Local evidence
can therefore prove trigger timing, prompt preservation, level-reset behavior,
and fail-open behavior only.

Expected budget exposure is bounded: zero extra model calls, zero extra
actions, and one prompt insertion per 25% runtime interval. In a 45-minute
dev game the first boundary is at 11m15s; in a 532-minute scoring game it is
133m.

## Counterfactual trigger exposure

The existing v11 ten-game replay was replayed at its public 2,700-second
per-game limit and 0.25 fraction. Treating the previous action's completion as
the next request-start proxy gives:

- 10/10 games exposed;
- 13 prompt injections total;
- 1 injection in 7 games and 2 injections in 3 games;
- the first injection precedes action 2 in 9 games and action 3 in `tu93`,
  whose first action is a warmup RESET.

This is not a score experiment. It establishes that the treatment is active
very early and cannot be mistaken for an inert branch. It also shows why the
45-minute dev run is not a clean analogue of the long scoring run: the first
model turn takes about 26 minutes, so the 11m15s dev boundary has already
passed by the second turn.

Evidence:
`research/ARC3_STRATEGY_AUDIT_EXPOSURE_20261030.json`.

## Qwen prompt-shape proxy

One matched Qwen3-1.7B experiment used the same 134 public no-op states,
tokenizer, greedy decoding and board prompt:

- base sample accuracy: `36.57%`;
- audit sample accuracy: `59.70%`;
- base game-macro accuracy: `48.34%`;
- audit game-macro accuracy: `44.90%`;
- game W/T/L: `1/4/1`;
- cluster bootstrap: `[-0.25, +0.1468]`;
- invalid-output delta: `0`;
- changed actions: `43/134`.

The prompt therefore changes behaviour substantially and improves
sample-weighted accuracy, but it does not improve game-balanced accuracy and
loses half the `wa30` states. Under the preregistered rule this is
`inconclusive`, not support. The candidate remains a shadow experiment rather
than an ARC3 preferred arm.

Evidence:
`research/ARC3_STRATEGY_AUDIT_PROMPT_PROXY_QWEN_20261030.json`.

## Planned matched experiment

Do not push without a new explicit approval. If approved later, compare:

- control: `intoxicatinglips/arc3-agi-boys-public-control`;
- treatment:
  `intoxicatinglips/arc3-agi-boys-strategy-audit`;
- same model, same public source bundle, same scheduler, same ten-game
  Stage-0 panel, one pass each.

Primary readout is levels completed and wins, not response length. Secondary
readouts are audit injection count, generated tokens, wall-clock to first
action, and any game whose first action differs by more than 20% in time.
Treat an audit that never activates as inert rather than positive evidence.
