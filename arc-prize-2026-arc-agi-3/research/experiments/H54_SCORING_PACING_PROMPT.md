# H54: Competition Scoring and Pacing Prompt

Registered at `2026-10-29 Asia/Shanghai` after the adaptive-floor v1 matched
dev and the 2026-10-28 public discussion cache refresh.

## Source evidence

Kaggle ARC3 discussion `743060` reports a bundled prompt change:

- expose the quadratic per-level action-efficiency scoring rule;
- use `time_remaining_seconds` to pace probing versus execution;
- stop repeating near-identical failed hypotheses and change hypothesis class.

The author reports hidden score `1.12 -> 1.43` over one run. Evidence class:
source-claimed single-run result. The experimental model was Qwen3.8-27B FP8,
not the production Flash-Next W4A16 model, so this is a transfer hypothesis.

Independent discussions `739801` and `750885` show extremely large run-to-run
noise on this competition:

- same 25-game configuration: public means `2.85` and `4.75`;
- Franzen M2 repeats: `47.30` and `48.92`, per-game difference SD `24.0`.

H54 therefore cannot be accepted from a small single-run delta.

## Candidate

- Directory: `kaggle_kernels/arc3_adaptive_floor_scoring_prompt/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-scoring-prompt`
- Notebook SHA-256:
  `7d18e97d490173ba2f22661980d251a26302aea8944a2b16374ff01aff032ac9`
- Notebook bytes: `665744`
- Control: adaptive-floor v1
- Control notebook SHA-256:
  `696f82dd71b34a79c4a77317e20ca06f39e13976e7b4e028008bcdc950910c26`
- Change mechanism: existing `ARC3_SYSTEM_PROMPT_PREFIX` runtime hook
- No source, model, scheduler, memory, image-scale, or output-cap change

The prompt is 550 characters and explicitly states:

- squared action efficiency and later-level weighting;
- RESET consumes an action;
- probe until the mechanic is known, then commit and batch verified actions;
- use `time_remaining_seconds` when present;
- switch hypothesis class after repeated failures.

## Pre-registered evaluation

- Exact ten-game matched control first.
- Primary metric: paired mean official score.
- MDE for direction: `+1.0`; practical trust line for this harness needs
  repeated runs.
- Hard gates:
  - completed levels do not decrease;
  - no existing full win becomes a non-win;
  - no increase in fatal/no-tool-call/timeout failures;
  - prompt status appears once;
  - no significant token-per-action inflation.

## Kill rule

Reject if the prompt loses an existing win, reduces total levels, increases
no-tool-call/truncation failures, or produces only a sub-noise score change.

## Status

Static validator and prompt-source tests pass. The frozen patched TAAF module
was imported in an isolated Python environment with the same
`ARC3_SYSTEM_PROMPT_PREFIX`; `_build_system_prompt(tool_output_tokens=3072)`
returned a 13,460-character prompt beginning with the competition scoring and
pacing block. No kernel push, remote dev, or competition score exists.
