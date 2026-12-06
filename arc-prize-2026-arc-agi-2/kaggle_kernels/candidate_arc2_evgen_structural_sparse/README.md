# ARC2 Evgen Structural Sparse

- Exact scored Evgen V21 dual-pass base
- KGMon top-1 attempt 1, always frozen
- Attempt 2 is repaired to a distinct pass-A runner-up if needed
- Probmul hedge on selector disagreement
- On agreement, use the more structurally distinct runner-up
- Stack a strict 3-of-4 top-two metric-consensus third candidate
  supported by both passes and rank one in at least one ranking
- The selector retains adapter-C compatibility, but this candidate does
  not attach an adapter dataset or generate a p3 pass
- Exact-rule prefilter, connector, and 2x2 code-pack experts remain
- No remote dev or scoring authorization
