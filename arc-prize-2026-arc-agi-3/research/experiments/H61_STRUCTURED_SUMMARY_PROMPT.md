# H61: Structured Summary Continuation Contract

Registered at `2026-10-29 Asia/Shanghai`.

## Hypothesis

H60 makes summary the only loss policy for long histories. The generic summary
prompt asks for established facts, ruled-out ideas, current work, uncertainty,
and unresolved alternatives. However, it does not explicitly require the
current level/action, evidence for verified mechanics, operational counters,
budget state, and concrete next probes in every summary.

The public path decomposition supports this direction:

| Configuration | Mean RHAE |
|---|---:|
| summary replacement with notes instruction | 63.08 |
| same summary without notes instruction | 36.32 |

Removing the note-taking instruction cost 26.76 mean RHAE. This is not a clean
measure of structured headings, but it shows that continuation state is not
free after summary replacement.

The score-climb agent cases also converge on a compact operational state rather
than a generic narrative: verified facts, assumptions/unknowns, plan, and
budget should survive, while information that can be recomputed should be
dropped.

## Candidate

- Directory:
  `kaggle_kernels/arc3_adaptive_floor_structured_summary/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-structured-summary`
- Notebook SHA-256:
  `c5648d47304bb2764c2c21da4214e14b46328189174fa9bf968e678ae64adbcf`
- Control: H60 semantic-replacement
- Treatment: one summary-prompt prefix plus a unique source patch that applies
  the prefix to summary requests only

Required summary fields:

- current level and exact action number;
- verified mechanics with the action evidence that established them;
- refuted or unsafe alternatives;
- unresolved and competing hypotheses;
- active plan and next 1-3 concrete probes;
- counters, cooldowns, visible budget, irreversible state, and last outcome;
- explicit observation-versus-assumption separation.

No model, scheduler, vision, gameplay policy, summary interval, replacement
policy, dead-reasoning handling, or memory change is included.

## Pre-registered evaluation

- Exact ten-game H60 control.
- Local surrogate screen:
  - model: public `Qwen/Qwen3-1.7B`;
  - four controlled ARC3 continuation histories;
  - compare generic versus structured summary prompts;
  - require no regression in field coverage or fact recall, and a positive
    change in at least one endpoint;
  - require mean summary characters not to rise by more than 25%.
- Primary process metrics:
  - accepted/salvaged/rejected/empty summaries;
  - summary text length distribution;
  - requested field coverage;
  - actions and wall-clock per completed level;
  - history replacement and tool-call correctness.
- Primary outcome metric: paired mean official per-game score.
- Hard gates:
  - no existing win becomes a non-win;
  - completed levels do not decrease;
  - median summary length rises by no more than 15%;
  - no action or wall-clock starvation;
  - summary failures and fatal logs do not increase.

The paired auditor's `--require-structured-summary` flag extracts actual
summary text from transcripts and requires at least one hit for every requested
field class.

## Kill rule

Reject if summaries become materially longer without better level outcomes,
fields are mostly omitted, completed levels or wins regress, or the prefix
starves actions.

## Status

Rejected locally at `2026-10-29 04:25 Asia/Shanghai`.

The local Qwen3-1.7B surrogate improved fact recall and field coverage but
raised mean summary length from 688.3 to 1114.8 characters (`+61.97%`), above
the pre-registered 25% limit. Keep the artifact as evidence; do not push it.
