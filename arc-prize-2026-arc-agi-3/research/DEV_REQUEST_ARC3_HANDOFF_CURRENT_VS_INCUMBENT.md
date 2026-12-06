# ARC3 adaptive-floor vs handoff-current matched dev request

> Cancelled after `2026-10-29 05:30 Asia/Shanghai`: the proposed control,
> adaptive-floor v1, scored `0.00` online. Both this request and the H64
> treatment are retired unless the adaptive controller is disabled. Use
> `DEV_REQUEST_ARC3_SUMMARY_CURRENT_SAFE.md` instead.

Recommended direct challenger validation.

Approval phrase:

`批准 ARC3 adaptive-floor vs handoff-current matched dev，不提交`

## Arms

- control:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor`
  version 1;
- treatment:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-handoff-current`
  version 1.

This is one non-competition pass over the exact ten-game panel, with ten active
streams and a 45-minute per-game limit. No scoring submission is allowed.

## Why this pair

The adaptive-floor control already has the strongest full-game matched dev
result:

- mean score `77.80`;
- 63 completed levels;
- 6 full wins.

H64 adds the complete memory/summary stack:

- H59 summary boundaries;
- H60 summary replacement;
- H63 seven-field handoff prompt;
- deterministic CURRENT repair from harness runtime state.

This pair answers the decision-relevant question directly: does the combined
candidate improve over the current champion? It does not isolate each layer.
If the combined challenger wins and layer attribution is still needed, use the
separate H62/H63 and H63/H64 matched requests.

## Local evidence boundary

The summary prompt improves prompt-level fact and field retention on 40 dev
checkpoints and 25 public transcript holdouts. Deterministic CURRENT repair
further improves fact retention without changing the model request. None of
these local results proves a full-game score gain.

## Required receipts

- both arms complete all ten games;
- per-game score, levels, actions, wall-clock, tokens;
- summary attempt, acceptance, length, field, and repetition telemetry;
- stale CURRENT repairs: zero;
- action starvation: zero or explicitly enumerated;
- all incumbent full wins preserved;
- no traceback, OOM, kernel death, or benchmark failure.

## Decision

Do not submit scoring automatically. A scoring submission requires separate
explicit approval after both receipts are audited.
