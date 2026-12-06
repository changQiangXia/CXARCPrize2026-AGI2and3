# ARC3 Adaptive Toolkit Cyclebreaker

- Kernel: `intoxicatinglips/arc3-adaptive-toolkit-cyclebreaker`
- Control: `intoxicatinglips/arc3-adaptive-toolkit-composite`
- Control SHA-256: `8f6dd5a5c8daf70b80cec5bb53851f9d306c341b3b018b2ebb16e0876b97c438`
- Added: exact whole-frame no-op cycle breaker from level 1
- A blocked action is overridable by immediate re-issue
- Level changes clear the store; gameplay changes delete the verdict
- Preserved: H81 planning toolkit, scoring prompt, startup hardening, length retry, dead-reasoning stub, original memory/harness/policy
- No push, remote dev, or competition submission is authorized

Level-1 cycle exposure in the 500-history replay: `1,885` repeated exact no-op state-action pairs; `1,735` are in zero-score runs and `94/248` zero-score runs contain at least one. This is exposure evidence, not a score result.
