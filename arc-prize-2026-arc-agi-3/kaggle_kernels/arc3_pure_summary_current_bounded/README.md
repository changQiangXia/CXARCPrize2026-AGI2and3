# ARC3 Memory V3 Pure Summary Current Bounded

- Kernel: `intoxicatinglips/arc3-memory-v3-pure-summary-current-bounded`
- Control: `intoxicatinglips/arc3-memory-v3-pure-summary-current`
- Control SHA-256: `e8f0ec74774fda40750ee5d64d2804712fda9444f0bf97ac9c3270c86fa95763`
- Single treatment: `ARC3_SUMMARY_MAX_GEN=4096`
- H66 replacement policy remains active; only the output cap changes
- No push, remote dev, or competition submission is authorized

Observed H63 summary completions were at most 384 tokens under the local Qwen proxy; a 4096-token cap retains a large safety margin while reducing the worst-case summary wall-clock from 12,288 tokens.
