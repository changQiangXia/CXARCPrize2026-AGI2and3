# ARC3 Memory V3 Adaptive Floor Prefer Tools

- Kernel: `intoxicatinglips/arc3-memory-v3-adaptive-floor-prefer-tools`
- Control: `intoxicatinglips/arc3-memory-v3-adaptive-floor` v1
- Control notebook SHA-256:
  `696f82dd71b34a79c4a77317e20ca06f39e13976e7b4e028008bcdc950910c26`
- Single treatment: `ARC3_PREFER_TOOL_CALLS=1`
- Adds one existing harness prompt line; no source or policy change
- No push, remote dev, or competition submission is authorized

Motivation: adaptive v1 had 5 length-truncated turns with zero tool calls; the control had 7. Some truncated attempts produced 34k+ reasoning characters without executing a probe.
