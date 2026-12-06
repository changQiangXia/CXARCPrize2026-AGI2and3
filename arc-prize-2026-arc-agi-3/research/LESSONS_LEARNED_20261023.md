# ARC-AGI-3 Lessons Learned

Archived:

- UTC: `2026-10-22T16:37:37Z`
- UTC+8: `2026-10-23T00:37:37+08:00`

## Incident

Submission `57514138` was accepted and completed with public score `25.78`.
The locally available high-score audit now shows:

- best public base run: `34.30`;
- same-code public copies: `34.30`, `32.60`, `31.73`;
- same base version history: `34.30`, `27.27`, `33.68`;
- D-prime-family observations: `31.54`, `32.61`, `33.55`, and recent
  exact-priority-cell runs at `32.59` (`dennis6886` v2) and `30.80`
  (`yukailiu` v25), plus our `25.78`;
- recent memory-only runs: `31.46`, then `26.70` on byte-identical executable
  code; an earlier `0.00` snapshot was stale.

## What went wrong

1. **We did not freeze the highest-scoring exact source.**
   The candidate was based on a D-prime variant, while the best public result
   was the base Franzen scheduler. We treated a related notebook as a baseline
   without proving exact code identity.
2. **We treated one public high score as an expected value.**
   The same public kernels show 7+ point swings across versions. A headline
   score can be the best of several noisy runs.
3. **We escalated to a scheduler-policy change before reproducing the control.**
   D-prime removes fresh-first allocation. That is a material scheduler change,
   not a small post-processing improvement.
4. **The dev evidence was right-censored and too narrow.**
   1200-second/15-game dev and 1800-second single-game `g50t` runs cannot
   predict the hidden full-run score. They validate plumbing, not ranking.
5. **We could not recover hidden per-game telemetry.**
   The code competition has no downloadable episodes, and the available kernel
   log is the dev branch. We cannot prove which games were starved or
   truncated after the fact.
6. **We let a packaging/config difference masquerade as an experiment.**
   The candidate's harness patch was shared with the base, while the major
   behavioral difference was the priority replacement. The experiment ledger
   must make that distinction explicit before packaging.
7. **We looked at one notebook version instead of the exact scored version.**
   Recent runs often changed after their best score. We must archive the
   best-scored version number and verify its source hash; the latest version
   is a different experiment.
8. **We blurred mechanisms with infrastructure.**
   Input hashing, startup watchdogs, mount fallbacks, server tuning, persistent
   Python, scheduler policy, and memory all affect execution differently.
   Engineering reliability cannot be reported as a RHAE gain without an
   isolated result.

## Permanent rules

1. Pin the exact source URL, version number, source hash, dependency refs, and
   score observation for every baseline.
2. Reproduce the highest-scoring public version before changing a single
   mechanism.
3. One submission slot is not a sampling tool. Do not resubmit the same code
   to estimate variance.
4. Treat fresh-first removal, priority replacement, and watchdog behavior as
   separate hypotheses. One variable per controlled run.
5. A high public score without code identity is a clue, not a target.
6. Record per-game start time, allocated slots, actions, tokens, completed
   levels, and score for any future full hidden-like run.
7. If a candidate is worse than baseline, revert to the exact baseline before
   adding another mechanism.
8. Preserve negative results and failed submissions in the research record.
9. Archive the exact best-scored version, not merely the newest version; record
   the full score history so the selected version is not mistaken for a stable
   expectation.
10. Label notebook titles and author claims separately from executable
    mechanisms. A grand title can wrap the same public base.
11. Keep infrastructure hardening in a separate ledger from score mechanisms.
    It can prevent zero-score failures and improve throughput, but it is not
    evidence of a better policy.
12. Before packaging, report executable-cell and patch hashes against both the
    exact base and the exact treatment. Similar family names are insufficient.

## Three-round post-mortem

### Round 1: identity

The submitted v9 is not a private algorithm. Its harness patch is identical to
the public lineage, and its D-prime priority cell is byte-identical to a recent
`dennis6886` version that scored `32.59` and a `yukailiu` version that scored
`30.80`.

### Round 2: attribution

A D-prime regression is not established. The same cell has both high and low
observations. A pure variance explanation is also not proven because hidden
per-game allocation, trim, and late-run logs were not retained.

### Round 3: action

The next decision must use two frozen controls:

1. exact `dfranzen` base scheduler;
2. exact D-prime priority cell.

Only after their local paired comparison should one test solved-level memory,
then the level-1 priority floor, then the tactical watchdog. The cleanest
memory implementation to study is `lalalia9` v1; its `31.46` and the
code-identical v2 result `26.70` prohibit treating memory as a confirmed gain.

## Next candidate gates

- exact base source archived and hash-matched;
- exact D-prime control archived and hash-matched;
- one controlled mechanism change;
- full 25-game dev with scheduler diagnostics;
- paired comparison against the exact control;
- no blind daily resubmission;
- only then spend the one-slot submission.

The `lalalia9` paper-track summary reports a concrete public/hidden transfer
failure: prompt compaction and 12 streams instead of 10 looked neutral in
public simulations but cost roughly 7-8 hidden points. Public-game neutrality
alone cannot promote an efficiency change; keep the 10-stream Franzen control
and require completion-first hidden evidence.

For the next score attempt, the most conservative path is to reproduce the
`dfranzen` base scheduler and the exact D-prime control. The most useful single
public idea to test afterward is the cache-safe solved-level memory from
`lalalia9`, followed by the level-1 priority floor. Neither has survived a
controlled full-run comparison.
