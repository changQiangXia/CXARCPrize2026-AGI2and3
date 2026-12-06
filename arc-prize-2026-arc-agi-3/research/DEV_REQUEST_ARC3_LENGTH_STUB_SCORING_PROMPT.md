# ARC3 H70 vs H71 matched dev request

Recorded at `2026-10-29 09:15 Asia/Shanghai`.

## Proposed authorization

Run exactly two private kernels once as non-submission dev:

| Arm | Kernel | Notebook SHA-256 |
|---|---|---|
| control | `intoxicatinglips/arc3-memory-v3-length-stub-safe` | `6f18fa265630cea0d500a52f4877ceb8e1399609f30409530bc40c220fb4b3a4` |
| treatment | `intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt` | `97c9e8d6cac67e4969eb32fce562bae3783684c6c3c88c0676e94904d8a85fe8` |

Approval phrase:

`批准 ARC3 length-stub-safe vs scoring-prompt matched dev，不提交`

## Difference

Treatment adds only the 550-character competition scoring and pacing system
prompt. Both arms retain:

- startup-hardened memory-v3;
- solved-level memory;
- AGI Boys v83 gameplay/scheduler/vision settings;
- ten active streams;
- length-response retry classification;
- dead-reasoning context stub;
- gateway, model-start, game-list, RESET, and keepalive protections.

Summary and adaptive context are absent.

## Evaluation

- panel: `dev_default_10`;
- one pass per arm;
- RTX PRO 6000;
- private/offline metadata;
- no competition scoring submission.

Primary safety and efficacy checks:

- all ten games complete in both arms;
- no incumbent full win becomes a non-win;
- completed levels do not lose more than one in aggregate;
- action count, generated tokens, context trims, and wall clock are compared;
- length retries and dead-reasoning stubs remain active in both arms;
- no startup, gateway, worker, OOM, or scorecard failure;
- request logs show the scoring prompt is present exactly once in treatment.

The one-pass result is a screening observation, not a hidden-score estimate.

## Launcher

```bash
python -m src.push_arc3_matched_dev --mode length-stub-scoring-prompt
```

Without `--execute`, the launcher performs only validation and prints a dry
run. Current plan authorization is false for push, remote dev, and competition
submission.
