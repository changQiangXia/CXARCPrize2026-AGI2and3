# ARC2 simple composition audit: no public coverage

Recorded: `2026-11-01T06:15:00+08:00`

The existing direct symbolic portfolio was extended in a CPU-only diagnostic
with pairwise compositions of D4 transforms, crops, gravity, and component
cropping. A candidate rule had to reproduce every demonstration exactly.

On the public evaluation set, no composition rule achieved exact test output
coverage (`0/120` tasks). The direct portfolio remains a negative result:
easy symbolic transformations are already covered by the neural baseline, and
composition without object-relation semantics does not add coverage.

Decision: do not integrate or spend GPU/dev on this branch.
