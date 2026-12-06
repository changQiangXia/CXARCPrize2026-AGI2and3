# ARC3 scoring submission 57746633

- Submitted at: 2026-10-29 03:05 Asia/Shanghai (UTC+8)
- Competition: `arc-prize-2026-arc-agi-3`
- Kernel: `intoxicatinglips/arc3-memory-v3-adaptive-floor`
- Kernel version: `1`
- Submission ref: `57746633`
- Submission message:
  `adaptive-floor matched dev: +10.31 score, +5 levels, 6 vs 3 wins`
- Daily submissions remaining after acceptance: `0`
- Status: user-confirmed complete
- Public score: **`0.00`**

## Evidence at submission time

- Matched control: `arc3-memory-v3-startup-hardened` v1
- Matched treatment: `arc3-memory-v3-adaptive-floor` v1
- Mean dev score: `67.49 -> 77.80` (`+10.31`)
- Completed levels: `58 -> 63` (`+5`)
- Full wins: `3 -> 6`
- All previously won games remained wins in the treatment run.
- Adaptive controller installed successfully; circuit breaker fallback count `0`.
- No OOM, traceback, CUDA error, or benchmark failure marker was found.

## Scope

This submission is the only scoring submission for the current daily quota.
The user is monitoring the online result. No further Kaggle submission or
score polling is authorized by this record.

## Result

The scored result is `0.00`, versus the prior best `30.23`.

The submission had a strong ten-game dev result, so the failure is direct
evidence that this dev panel and candidate package do not transfer to scoring.
Hidden logs are unavailable, so a single adaptive component cannot be assigned
causally from the zero alone.

Adaptive-floor v1 is retired from candidate status. The best observed online
base returns to memory-v3 `30.23`.
