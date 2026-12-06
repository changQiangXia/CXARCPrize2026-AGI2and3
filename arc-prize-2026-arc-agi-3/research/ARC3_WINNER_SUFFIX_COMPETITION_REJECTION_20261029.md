# ARC3 winner-suffix replay: offline gain, competition-mode rejection

Recorded at `2026-10-29 03:30 Asia/Shanghai`.

## Hypothesis

For a game that did not fully win, discard actions before the final RESET of
each completed level and replay only the successful suffix. If the scorecard
keeps the maximum score across runs, this can improve action efficiency without
risking the original score.

## Offline evidence

`arc_agi.EnvironmentScoreList.score` is implemented as:

```python
return max(run.score for run in self.runs)
```

The suffix extractor was replayed on the real public `arcengine`:

| Run | Eligible games | Saved actions | Summed score gain |
| --- | ---: | ---: | ---: |
| adaptive-floor v1 | 3 | 340 | +17.98 |
| startup-hardened control | 4 | 481 | +8.89 |
| historical safe-noprog run | 4 | 239 | +0.57 |

Every eligible suffix replay matched the recorded board state at every replayed
action. Examples:

- `sc25`: original score `24.64`, suffix replay `42.62`;
- `tu93`: 156 actions reduced to 111, score unchanged at `33.33`;
- `vc33`: full win retained at `100`.

This was initially treated as a strong offline post-processing lead.

## Competition-mode contradiction

The TAAF competition simulator explicitly states that competition scorecards
allow only one scorecard run per game ID. It creates cloned game IDs when a
110-run benchmark repeats the 25 public games.

A local `OperationMode.COMPETITION` test against
`CompetitionArcadeServer` confirmed:

1. the first `make(game_id, scorecard_id=card)` is accepted;
2. the second `make` returns an environment object;
3. the second run's `RESET` fails with HTTP 400;
4. closing the scorecard leaves exactly one run for that game ID.

Therefore the same-game winner replay would fail-open in competition mode and
provide no score improvement. The offline max-run gain cannot transfer to the
actual scoring path.

## Decision

H55 winner-suffix replay is rejected for scoring integration.

- No kernel push.
- No remote dev.
- No competition submission.
- Candidate manifest status:
  `rejected_not_competition_eligible`.
- Offline replay remains research code only.

## Additional noise evidence

The AGI Boys kernel v83 scored `35.35`, while v84 scored `29.58`. Their 23
canonical cell sources are byte-identical. The best historical score is
therefore not evidence of a stable code delta. Public version 86 also changed
from a previously observed `0.00` to `29.01` in the version history.
