# ARC3 Public Notebook Score Ranking

Recorded:

- UTC: `2026-10-31T06:16:00Z`
- UTC+8: `2026-10-31T14:16:00+08:00`

## Method

One bounded Kaggle CLI query:

```text
kaggle kernels list \
  --competition arc-prize-2026-arc-agi-3 \
  --sort-by scoreDescending \
  --page-size 200
```

Exact scores were then queried once for the first four entries. No polling,
kernel download, push, dev, or scoring submission was performed.

## Verified ranking

| Rank in score-sorted list | Kernel | Public score |
|---:|---|---:|
| 1 | `romantamrazov/the-agi-boys-i-am-better` | **35.35** |
| 2 | `dfranzen/arc-agi-3-milestone-2-solution` | 34.30 |
| 3 | `vickyfym/arc-agi-3-lalalia-final` | 33.94 |
| 4 | `yongjiehishi/arc3-duck-lab-t06` | 33.78 |
| 5 | `evgendvorkin/arc-3-checkedplan-sc25-47-6-tu93-22-2` | 33.59 |

## Conclusions

1. The AGI Boys v83 lineage remains the highest publicly observed notebook
   score available in this search.
2. No newer checked-plan, memory, D-prime, or merged notebook checked here
   exceeds it.
3. The current private tree/safe-arbiter work is correctly anchored to the
   strongest public source lineage.
4. Public ranking alone does not establish private-leaderboard rank or hidden
   robustness. The same AGI Boys source has demonstrated severe startup and
   run variance in other versions.

## Decision boundary

This is public-notebook evidence, not a hidden-score estimate. It does not
authorize a kernel push, dev run, or scoring submission.
