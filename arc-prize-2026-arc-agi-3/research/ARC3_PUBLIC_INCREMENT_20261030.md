# ARC3 public increment scan

Recorded:

- UTC: `2026-10-29T17:02:13Z`
- UTC+8: `2026-10-30T01:02:13+08:00`

## Collection boundary

One bounded NVIDIA-skill refresh:

- kernels sorted by `dateRun`, one page of 50;
- discussions sorted by `created`, one page of 50, comments not fetched;
- no polling, kernel push, remote run, or submission.

Results:

- kernels: 1 new, 49 updated;
- discussions: 3 new, 47 updated.

## Kernels

The only substantial newly cached recent kernel was:

- `kaiwalyaatulraut/arc-agi-3-solution`;
- latest version 12 is `ERROR`;
- its best historical complete version is v10 at `2.97`;
- source is a Franzen-family notebook without a new high-scoring algorithm.

The high-vote recent updates remained:

- `leoprovorov/fable-astra-play-arc-3-handbook-harness`: public copy lineage;
- `naileafalcon/arcmx`: no reliable numeric score;
- `laimerbotrolenk/lb-score-31-21`: source unchanged from the archived v2.

No new kernel justified replacing the exact v2 toolkit source or H84.

## Discussions

The three new discussion rows were:

- `753843`: infrastructure stability and recent low/zero scores;
- `753753`: RTX PRO 6000 post-competition usage;
- `753723`: proposal for handling 24h+ scoring delays.

None contained a new agent, validation, search, or postprocessing method.

## Additional public calibration

The publicly cached `cosmorin` 100-run benchmark and oracle decomposition are
more useful than the incremental kernel rows:

- public benchmark mean `47.39`;
- completion loss about `50.30` points;
- maximum efficiency loss `2.30` points;
- 25.6% of actions spent on levels that were never completed.

Decision consequence:

- prioritize generic planning, verification, and completion mechanisms;
- keep no-op/repeat/click guards as bounded safety nets;
- do not promote death-repeat guard, which local replay finds too sparse.

## Claim boundary

One bounded public refresh only. Public scores are single-run observations and
the cosmorin benchmark is on the 25 public games, not the hidden leaderboard.
