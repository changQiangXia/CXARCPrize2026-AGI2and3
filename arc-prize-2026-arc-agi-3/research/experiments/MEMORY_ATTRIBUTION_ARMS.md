# ARC3 Solved-Memory Attribution Arms

Created: `2026-10-25T10:43:00Z`

Status: same-source two-arm matrix ready; remote execution not started.

## Question

Does the solved-level memory layer improve, harm, or leave unchanged the exact
notebook that produced the scored `30.23` memory-v3 submission?

This is an attribution experiment, not a new mechanism.

## Arms

| Arm | Kernel | Solved memory |
|---|---|---|
| control | `intoxicatinglips/arc3-memory-attribution-off` | `0` |
| treatment | `intoxicatinglips/arc3-memory-attribution-on` | `1` |

Both notebooks are generated from the same scored memory-v3 source. They differ
only by title and `ARC3_SOLVED_LEVEL_MEMORY`.

## Exact source relation

Exact cell alignment between public `dfranzen` v1 and memory-v3 shows only:

- title;
- startup timeout changed from fixed 12 minutes to bounded environment value;
- GPU driver/sitecustomize launcher hardening;
- inserted solved-memory module;
- inserted solved-memory activation.

There is no intervening scheduler, model, serving-profile, prompt, vision, or
action-policy change. The same-source on/off pair therefore isolates the memory
mechanism rather than the public base's unrelated stochastic draw.

## Context

- public exact Franzen v1 observation: `34.30`;
- memory-only public observations: `31.46` and `26.70`;
- this scored memory-v3 observation: `30.23`;
- same-code online/offline variance is several points.

The public source therefore cannot establish whether memory helps. A paired
on/off run is the only way to separate the memory switch from launcher and
stochastic differences.

Stage-0 opportunity check from the public 25 x 20 Qwen3.6 benchmark:

- `lp85`: level-1 completion `20/20` passes;
- `sb26`: level-1 completion `20/20` passes;
- across the nine-game stable screen, the historical probability of at least
  one level-1 completion in a pass is `1.0`.

The memory telemetry requirement is therefore operationally reachable rather
than an artificially strict gate.

## Sequential plan

1. Stage 0 runs one pass per arm and checks memory activation, panel validity,
   level-1 coverage, and catastrophic level loss.
2. Only if Stage 0 passes, add three passes per arm and apply the score gate.
3. A single draw cannot select memory-on or memory-off.

## Promotion gate

- paired RHAE delta for memory-on at least `+1.0`;
- positive game-cluster bootstrap lower bound;
- no level-1 coverage regression;
- no game loses two levels;
- treatment memory status is installed and enabled;
- control memory status is disabled;
- memory treatment records at least one solved-level memory entry;
- no timeout, schema, or artifact regression.

## Kill rule

Stop if the control activates memory, treatment does not activate, memory
blocks a scored run, a game loses two levels, or the score advantage depends on
one game/pass. Failure of memory-on is not by itself evidence for memory-off;
the rollback decision requires the paired direction and safety report.

## Local validation

- each arm passes `14/14` checks and the matrix passes `16/16`;
- the memory module is byte-identical in both arms;
- only title and memory activation differ between arms and from the scored
  source;
- memory-off resolves to disabled and memory-on to enabled;
- memory-off does not patch the ToolAgent; memory-on installs and patches the
  required hooks;
- the public dfranzen v1 to memory-v3 cell operation sequence exactly matches
  the five audited source changes;
- base and isolated Kaggle Python suites both pass `378/378`.

No kernel has been pushed, run remotely, polled, or submitted.
