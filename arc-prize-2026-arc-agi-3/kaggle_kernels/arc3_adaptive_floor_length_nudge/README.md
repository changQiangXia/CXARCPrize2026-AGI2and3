# ARC3 Memory V3 Adaptive Floor Length Nudge

- Kernel: `intoxicatinglips/arc3-memory-v3-adaptive-floor-length-nudge`
- Control: `intoxicatinglips/arc3-memory-v3-adaptive-floor` v1
- Control notebook SHA-256:
  `696f82dd71b34a79c4a77317e20ca06f39e13976e7b4e028008bcdc950910c26`
- Treatment: classify every `finish_reason=length` response for the existing shorter-reasoning retry prompt
- No new model, prompt block, guard, scheduler, or image policy
- No push, remote dev, or competition submission is authorized

Motivation: adaptive v1 produced 5 length-truncated zero-tool responses, each consuming 12,288 completion tokens; two occurred at separate points in `re86`. The existing shorter-reasoning retry prompt was reachable only for malformed tool calls, so pure reasoning truncation received the weaker generic retry.
