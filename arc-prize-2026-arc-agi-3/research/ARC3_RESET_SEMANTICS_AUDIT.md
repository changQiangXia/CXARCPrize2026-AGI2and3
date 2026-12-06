# ARC-AGI-3 RESET Semantics Audit

Created: `2026-10-24T20:46:21.517876+00:00`

Visible-frame RESET semantics on public native engines; hidden game behavior still requires remote A/B.

- Games: `25`
- Exact initial frame after RESET: `25/25`
- Same level after RESET: `25/25`
- Errors: `0`
- Games without visible restore: `none`

## Decision

Explicit RESET is a credible visible level-restart primitive on most public engines. Keep the retry candidate separate for A/B because two engines do not restore the initial frame through this path.
