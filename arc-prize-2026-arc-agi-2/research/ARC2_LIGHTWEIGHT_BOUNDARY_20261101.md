# ARC2 lightweight improvement boundary

Recorded: `2026-11-01T06:20:00+08:00`

## Current conclusion

No additional lightweight mechanism currently clears a matched promotion gate
on top of Koushik v1 + Astra.

Evidence:

- Public failure anatomy: `111/127` misses have no exact candidate in the
  incumbent pool, so selector-only changes cannot address the dominant
  generation gap.
- Astra is the only sparse structural expert with two-seed replication
  (`+0.833`, zero losses).
- Metric consensus, cross-pool support, candidate voting, shape filtering,
  symmetry closure, translation-period closure, local-context repair, and
  simple symbolic compositions all failed zero-loss/independent-panel gates or
  were rejected for output churn.
- A stable CRC32 scoring seed is a determinism hypothesis, not a measured
  score gain. Its local proxy changed top-1 only on `36a08778_1`; it remains
  behind a matched four-task run.
- The global meta-SFT A pass produced no new exact output and lost one oracle
  coverage on the eight-task panel; B pass must finish before final rejection.

## What remains

1. Preserve the exact Koushik+Astra candidate as the low-risk finalist.
2. Run the stable-seed matched local panel after the current GPU job; retain
   only if no output loss and no score decrease.
3. If a further score step is required, prioritize a genuinely new
   candidate-generation event (targeted synthetic adaptation or another
   pretrained family), not another threshold/selector sweep on the same
   public pool.
4. Require a task-disjoint or transformed confirmation before spending a
   remote dev slot.

This is a response to the observed failure anatomy, not a claim that a
lightweight trick is impossible.
