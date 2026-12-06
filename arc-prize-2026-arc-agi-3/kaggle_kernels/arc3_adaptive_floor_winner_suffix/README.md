# ARC3 Memory V3 Adaptive Floor Winner Suffix

- Kernel: `intoxicatinglips/arc3-memory-v3-adaptive-floor-winner-suffix`
- Control: `intoxicatinglips/arc3-memory-v3-adaptive-floor` v1
- Control notebook SHA-256:
  `696f82dd71b34a79c4a77317e20ca06f39e13976e7b4e028008bcdc950910c26`
- Treatment: fail-open exact replay of per-level successful suffixes
- Original run remains authoritative through scorecard max aggregation
- Replay only non-winning games with RESET and fewer replay actions
- Replay action cap: 5000
- REJECTED: competition mode permits only one run per game ID; the
  second run's RESET returns HTTP 400, so this is offline-only
  research and is not eligible for scoring integration
- No push, remote dev, or competition submission is authorized

Public-engine audit: adaptive v1 gained 17.98 summed points, control gained 8.89, and a third historical run gained 0.57; all replays matched recorded transitions exactly.
