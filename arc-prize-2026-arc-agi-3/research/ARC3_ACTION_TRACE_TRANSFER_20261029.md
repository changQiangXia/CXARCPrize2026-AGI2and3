# ARC3 action-trace cross-level transfer audit

Recorded at `2026-10-29 11:00 Asia/Shanghai`.

## Question

Does the successful action sequence from the previous level provide a useful
ordered prior for the next level? H71 full memory renders the last 30 actions
of up to three completed levels. H77 removes them.

## Method

Successful level sequences were reconstructed from ten public dev event logs:

- append `executed_actions`;
- clear the current attempt on `RESET`;
- store the sequence at `level_completed=true`;
- **clear again after completion before parsing the next level**.

The final reset was an explicit audit correction: an earlier exploratory pass
failed to clear after level completion and produced falsely high transfer
numbers. The saved artifact uses the corrected parser.

For every adjacent completed-level transition, the previous level's last 30
actions are compared with the current level's first 30 actions.

Machine artifact:

`research/ARC3_ACTION_TRACE_TRANSFER_20261029.json`

Command:

```bash
python -m src.audit_arc3_action_trace_transfer
```

## Results

The corrected corpus contains:

- 10 games;
- 55 completed levels;
- 45 adjacent level transitions;
- 130 ordered same-game level pairs.

| Metric | Result |
|---|---:|
| First action match | **17.78%** |
| Random first-action distribution baseline | **14.35%** |
| First-three position match | 14.81% |
| First-30 position match | 14.56% |
| Current-prefix action-set overlap | 43.63% |
| Sequence similarity | 0.2395 |
| First-action cluster bootstrap 95% | `[6.12%, 31.82%]` |
| Position-match cluster bootstrap 95% | `[4.15%, 27.37%]` |

## Interpretation

The previous action trace has almost no ordered cross-level signal beyond the
action-frequency baseline. Action sets overlap because most games reuse a
small vocabulary, but their sequence order does not transfer.

This supports:

- H77 rule-only memory as a mechanistic candidate;
- H78 reasoning-only removal as a weaker conservative ablation;
- H76 memory-off as an endpoint test, not the first choice.

The evidence does not prove that action traces hurt. They may still help
same-level retries, where the board resets to the same layout. The complete
task is a multi-level game, however, and the stored traces are mainly consumed
after a level transition.

## Claim boundary

This is successful-route replay on public dev games. It measures similarity,
not model behavior or score. The parser is covered by a boundary-reset unit
test, but the result should still be recomputed if the event schema changes.
