# ARC3 Memory V3 Adaptive Floor Semantic Replacement

- Kernel: `intoxicatinglips/arc3-memory-v3-adaptive-floor-semantic-replacement`
- Control:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-semantic-compaction`
- Control notebook SHA-256:
  `b2ddfa80b6064ef11285c4e941863649d8317b1bc7dad04a3c1691271e8637e1`
- Single additive treatment: `ARC3_SUMMARY_REPLACES_HISTORY=1`
- 8,192-token summary schedule and all H59 settings remain exact
- Public study control: 175k trigger / 1,048,576-token context, summary replacement
- No model, scheduler, vision, guard, or gameplay-policy change
- No push, remote dev, or competition submission is authorized

The reference implementation replaces the summarized transcript with a
summary bridge. H59 is the conservative append-plus-drain version. H60
changes only the loss policy so the comparison can distinguish whether
summary replacement itself is responsible for the public effect.
