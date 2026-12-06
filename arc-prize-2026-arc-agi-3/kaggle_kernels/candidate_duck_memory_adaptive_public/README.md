# ARC3 Memory Adaptive Public Portfolio

- Kernel: `intoxicatinglips/arc3-memory-adaptive-public`
- Default profile: `adaptive`
- Base: exact scored memory-v3 lineage (`30.23`)
- Control: the same notebook can run `v3`, `adaptive_floor`, `adaptive`, `safe`, `merged`, or `full`
- Adaptive context: bounded 65,536 tokens to the analyzer-derived ceiling, dynamic image scale 4-10, image-share trigger 17%, at most two downgrades per level, prefix-cache health thresholds 0.50/0.70, per-agent proportional history drain 24,576-58,368, per-agent telemetry
- Safety: fail-open optional layers and exception-triggered rollback to the captured memory-v3 method set
- High-risk public mechanisms are ported but remain shadow/off by default

No remote run or competition submission is authorized by this artifact. The adaptive profile has no confirmed delta over `30.23`.
