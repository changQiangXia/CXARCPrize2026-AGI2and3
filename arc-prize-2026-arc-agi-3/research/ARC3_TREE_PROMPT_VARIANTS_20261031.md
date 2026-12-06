# ARC3 tree-prior prompt variant audit

Recorded:

- UTC: `2026-10-30T16:50:00Z`
- UTC+8: `2026-10-31T00:50:00+08:00`

## Decision

Reject the strengthened user-prompt variants as promotion evidence. Keep the
system-message prior only as a conservative fallback lead.

No production candidate was changed and no Kaggle action was performed.

## Matched experiment

All six arms used the same:

- 134 public no-op states;
- Qwen3-1.7B checkpoint;
- greedy decoding, 24 new tokens;
- parsed legal-action space;
- game-disjoint v4 tree OOF probabilities;
- production top-two action set after the non-SPACE reorder.

The run generated `804` responses in `87.9s`.

| Arm | Sample accuracy | Game-macro | Adherence | Invalid |
|---|---:|---:|---:|---:|
| Base, no prior | 36.57% | 48.34% | 5.97% | 0 |
| Incumbent soft user prompt | 67.16% | 35.07% | 50.75% | 0 |
| Explicit choose-one prior | 73.13% | 39.48% | 50.00% | 0 |
| JSON enum restricted to top two | 93.28% | 66.67% | 100.00% | 0 |
| System-message prior | 49.25% | 50.94% | 6.72% | 0 |
| Reverse-order diagnostic | 67.91% | 28.86% | 30.60% | 0 |

## Interpretation

The incumbent user prompt increases sample-weighted accuracy by `30.60pp`, but
loses `13.27pp` game-macro with `1 win / 3 ties / 2 losses`. The weak-model
proxy therefore continues to view the current prompt as risky.

The JSON enum arm produced the strongest aggregate result:

- sample accuracy `+56.72pp`;
- game-macro `+18.32pp`;
- adherence `100%`;
- zero invalid responses.

It still fails promotion because only three games improve, one ties, and two
regress. `ar25` and `wa30` both fall to zero accuracy. A high sample delta is
not acceptable when it is concentrated in `sk48`.

The system-message prior is the only nonregressive arm:

- game-macro `+2.60pp`;
- `1 win / 5 ties / 0 losses`;
- zero invalid outputs.

It misses the pre-registered `+5pp` MDE, so it is not a score-gain claim.

## Pre-registered decisions

- `H91_explicit_choice`: reject, macro `-8.87pp`;
- `H92_json_enum`: diagnostic reject, macro `+18.32pp` but only 3 wins and 2
  losses;
- `H93_system_prior`: reject as gain, preserve as conservative fallback lead,
  macro `+2.60pp` with zero game losses.

## Margin-aware arbiter follow-up

`H94_margin_override` fixed the production margin at `0.04` but replaced the
soft prompt with a hard tree-top1 override:

- sample accuracy `91.79%`;
- game-macro `60.00%`, only `+11.66pp` over base;
- `3 wins / 1 tie / 2 losses`;
- `ar25` and `wa30` both regress.

A retrospective `0.25` threshold removes all game losses and reaches `75.71%`
game-macro, but wins only `ls20` and `sk48`; four games tie. It does not satisfy
the pre-registered four-win requirement and is not independent evidence.
Leave-one-game-out threshold selection still loses `wa30`. Reject the hard
arbiter.

## Consequence

Do not replace the current candidate with JSON-enum forcing based on this weak
proxy. The next safe candidate option, if a production-matched test becomes
available, is the system-message prior rather than stronger user-prompt
pressure.

## Verification

- new prompt-variant tests: `3 passed`;
- strict JSON report parse;
- zero invalid model outputs;
- no kernel push, dev, scoring, or dataset upload.

## Artifacts

- implementation: `src/eval_arc3_tree_prompt_variants_qwen.py`;
- tests: `tests/test_eval_arc3_tree_prompt_variants_qwen.py`;
- report: `research/ARC3_TREE_PROMPT_VARIANTS_QWEN_20261031.json`;
- ledger:
  `research/experiments/arc3_tree_prompt_proxy_ledger.json`.
