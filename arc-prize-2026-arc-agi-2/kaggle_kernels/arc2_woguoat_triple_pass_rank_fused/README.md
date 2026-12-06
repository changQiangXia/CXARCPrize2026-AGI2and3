# ARC2 Woguoat Triple Pass Rank Fused

Private single-variable treatment over the exact verified `31.94` triple-pass source.

- Control: `arc2_woguoat_triple_pass_exact`
- Changed cells: `[4, 9]`
- Cell 4: add Pass A/`.p2` splitting and frozen q=0.4 rank fusion
- Cell 9: replace global KGMon selection with rank fusion
- Model, scheduler, TTT, DFS, pass allocation, and submission writer remain exact

No push, dev, or scoring authorization is created by this build.
