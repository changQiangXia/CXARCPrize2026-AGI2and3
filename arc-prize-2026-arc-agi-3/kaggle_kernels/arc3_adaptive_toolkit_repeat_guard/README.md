# ARC3 Adaptive Toolkit Repeat Guard

- Kernel: `intoxicatinglips/arc3-adaptive-toolkit-repeat-guard`
- Control: `intoxicatinglips/arc3-adaptive-toolkit-cyclebreaker`
- Control SHA-256: `4ce0b632a8e8b19d18910e662cea6d5688e92f0256c0f8469c6bfa64a5064139`
- Added: `ARC3_REPEAT_STATE_GUARD=1`
- Scope: one Python snippet; exact board plus action
- Clears at every new snippet; no cross-turn blacklist
- Refuses an A-B-A loop before its repeated action executes
- Preserved: H82 planning toolkit, level-1 no-op cycle breaker, scoring prompt, startup hardening, original memory/harness/policy
- No push, remote dev, or competition submission is authorized

Recorded startup-hardened dev logs contain five first-repeat action groups and 146 actions after their first repeated state/action point; the adaptive-floor logs contain zero. The count is a within-analysis-step upper bound, not a score result.
