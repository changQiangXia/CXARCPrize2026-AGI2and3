# ARC3 no-action response and retry-context audit

Recorded at `2026-10-29 03:55 Asia/Shanghai`.

## Scope

Read-only audit of the matched startup-hardened control and adaptive-floor v1
request logs. No Kaggle API call, kernel push, dev run, or submission was made.

Command:

```bash
python -m src.audit_arc3_no_action_responses \
  --run-dir artifacts/dev/arc3_memory_v3_startup_hardened_v1 \
  --run-dir artifacts/dev/arc3_memory_v3_adaptive_floor_v1 \
  --output research/ARC3_NO_ACTION_RESPONSE_AUDIT_20261029.json
```

## Aggregate

| Metric | Value |
|---|---:|
| request-log files | 20 |
| model responses | 1,720 |
| no-action responses | 14 |
| `length` no-action | 12 |
| normal-`stop` no-action | 2 |
| completion tokens in no-action responses | 153,676 |
| completion tokens in `length` responses | 147,456 |
| recovered to a tool call on the next response | 14 |
| consecutive no-action response pairs | 0 |

All 14 no-action replies recovered on the next request, so the failure did not
become a permanent loop in these runs. Recovery was still expensive: the median
immediate prompt-token growth after a no-action response was `12,943`, with a
maximum of `13,363`.

The negative aggregate growth is caused by unrelated context trimming in some
later requests. It does not remove the retained-dead-reasoning effect visible
in the median and in the two `re86` examples.

## Summary-trigger exposure proxy

Summing positive consecutive prompt-token growth across both ten-game runs gives
`4,693,928` tokens. Dividing by the H59 interval of `8,192` gives a coarse
proxy of `561` summary intervals:

| Run | Proxy intervals |
|---|---:|
| startup-hardened control | 294 |
| adaptive floor | 267 |

This corresponds to about `28.1` summary attempts per game-run. Retries, context
shifts, and image changes make this an exposure estimate rather than an exact
count of future summary calls.

## Public one-pass check

The 25-game Tufa public pass-0 transcripts contain:

| Finish reason | Zero-tool responses |
|---|---:|
| `length` | 1 |
| `stop` | 7 |

This confirms that a repair keyed only to `length` leaves the normal-stop
no-action mode unaddressed. H58 intentionally targets the reasoning-only
output-limit case where the frozen harness already has both a precise retry
prompt and a safe context-stub switch. The remaining normal-stop mode should be
studied separately rather than folded into the same treatment.

## Public evidence

Kaggle discussion `743319` documents a stronger version of the same failure:
a truncated no-action reply remained in recent history, the harness repeated a
generic prompt, and the model entered a long sequence of imitation no-action
turns.

## Decision

H58 remains a narrow recovery treatment:

- H57 identifies output-limit truncation for the shorter-reasoning prompt;
- `ARC3_STUB_DEAD_REASONING=1` removes the dead reasoning from retry context;
- diagnostics retain the complete original reasoning.

This does not claim a score gain. Its matched process endpoint is the removal
of the roughly 12.9k-token dead-context replay and the absence of new
tool-format or completion regressions.

Artifacts:

- `research/ARC3_NO_ACTION_RESPONSE_AUDIT_20261029.json`
- `src/audit_arc3_no_action_responses.py`
- `tests/test_audit_arc3_no_action_responses.py`
