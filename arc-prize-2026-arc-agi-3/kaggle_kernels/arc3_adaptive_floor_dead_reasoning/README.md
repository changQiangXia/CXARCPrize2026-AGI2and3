# ARC3 Memory V3 Adaptive Floor Dead Reasoning

- Kernel: `intoxicatinglips/arc3-memory-v3-adaptive-floor-dead-reasoning`
- Control: `intoxicatinglips/arc3-memory-v3-adaptive-floor-length-nudge`
- Control notebook SHA-256:
  `c66660ef590e14c1c7169b649fda511b1fd2fd4f45e4b53e636de2b39965706a`
- Single additive treatment: `ARC3_STUB_DEAD_REASONING=1`
- H57's `finish_reason=length` classifier and shorter retry prompt remain exact
- No model, scheduler, vision, guard, or gameplay policy change
- No push, remote dev, or competition submission is authorized

Motivation: adaptive-floor v1 had five length-truncated zero-tool responses costing 61,440 completion tokens. The next prompt retained about 12.9k additional tokens in two observed recoveries. Public discussion `743319` reports that retaining a no-action reply can make the model replay and imitate the same dead turn. The existing stub switch keeps diagnostics but removes that dead text from retry context. A matched request-log audit found 14 no-action responses across 1,720 responses, with median immediate prompt growth of 12,943 tokens.
