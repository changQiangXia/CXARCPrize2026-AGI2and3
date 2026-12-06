# ARC2 Woguoat Triple Pass Pixel Astra

Private composite over the exact verified `31.94` control.

Preserved exactly:
- model, TTT, DFS, scheduler, pass allocation and starter;
- diagnostics and submission writer behavior.

Treatments:
- global KGMon selection plus hierarchical 10/12 then A/B top-two 3/4 pixel guard, with A/B top-1-agreement rank-2 fallback;
- fail-open Astra structural expert first, followed by pixel merge only on non-promoted outputs.

Existing paired CPU evidence:
- pixel overlay: `+1.667`, gains `3dc255db_0`, `b5ca7ac4_0`, zero losses;
- Astra expert: `+0.833`, gain `0934a4d8_0`, zero losses;
- disjoint composite: `+2.500`, three gains, zero losses.

No push, dev, or scoring authorization is created by this build.
