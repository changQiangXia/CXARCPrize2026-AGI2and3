# Skyfall ARC-AGI-3 Game Generator Audit

Time:

- UTC: `2026-10-23T19:08:22Z`
- UTC+8: `2026-10-24T03:08:22+08:00`

## Verdict

The Skyfall repository is useful as an **independent local OOD validation
panel** and a **tool/parser stress corpus**. It is not, as packaged, an
exploration-rich SFT dataset.

The current shelf contains 11 games, 85 levels, and 2,266 successful actions.
All canonical trajectories replay exactly in the competition's
`arcengine==0.9.3`, and all 11 games reach `WIN`. The official `arc_agi==0.9.8`
offline Arcade also discovers and runs the converted panel.

The decisive limitation is packaging, not runtime: each game ships exactly one
winning trajectory, every action row is valid, no failed line is included, and
the `explore_exploit`, `world_model_path`, `goal`, and `exploration_output`
columns are empty in all 2,266 rows. It therefore cannot teach probe selection,
counterexample handling, failure, or recovery by itself.

## Source identity

- Repository: <https://github.com/Skyfall-Research/arc-agi-3-games>
- Local checkout: `external/skyfall_arc_agi_3_games`
- Commit: `ac03407fdf00d5fc5df674bfd13547b24f4813d6`
- Commit date: `2026-10-08T19:39:32+05:30`
- License: Apache-2.0
- Third-party material: the two Tufa re-arc-3 prompts are MIT-licensed; the
  repository does not redistribute official ARC-AGI-3 game source.
- Checkout size: approximately 157 MB, mostly the duplicated trajectory TSV in
  each package.

The games are original generated games in ARC-AGI-3 style. They are not held-out
official games and cannot estimate the Kaggle private score.

## Runtime evidence

All checks used `arcengine==0.9.3` from the competition wheelhouse under an
isolated Python 3.12 environment.

| Check | Result |
|---|---:|
| Games | 11 |
| Levels | 85 |
| Canonical actions replayed | 2,266 |
| Rendered frames checked | 3,111 |
| Frame mismatch count | 0 |
| Games reaching `WIN` | 11/11 |
| Manifest-validated seed instances | 55 |
| Seed instances started twice identically | 55/55 |
| Distinct first-level post-action frames | 54/55 |
| Canonical runs completed through the official offline Arcade | 11/11 |
| Offline Arcade oracle score | 100.0 |
| TAAF `GameAPI` start/action/score/finish smoke | 11/11 |
| Python exceptions during replay | 0 |

The single seed collision is in `lantern-path-parity-trace`: seeds `173` and
`3671545037` produce the same first-level post-action frame. This proves
redundancy for the first observed layout, not necessarily for later levels.

The converted panel is only 464 KB because it contains source and metadata, not
the duplicated trajectory packages. The official offline Arcade discovered all
11 environments. Replaying each canonical trajectory through the Arcade and its
official scorecard produced 11/11 completed games and a panel score of `100.0`.
A separate three-action random smoke ran on every game. The exact MIT TAAF
bundle also started, executed one valid action, finished, and computed a
scorecard through `taaf.game_api.GameAPI` on all 11 games with zero errors.

## Trajectory evidence

| Game | Levels | Actions | No-op transitions | Revisited states |
|---|---:|---:|---:|---:|
| conduit-watch | 8 | 348 | 110 | 110 |
| convoy-in-the-fog | 8 | 418 | 0 | 98 |
| core-ward-phase-gates | 8 | 284 | 1 | 1 |
| echo-quilt | 7 | 76 | 0 | 0 |
| key-strip-rover | 8 | 322 | 0 | 0 |
| lantern-path-parity-trace | 8 | 273 | 0 | 0 |
| pump-flow-match-glow | 8 | 96 | 0 | 0 |
| pump-phase-time-echo | 8 | 152 | 0 | 0 |
| seamlock | 7 | 73 | 0 | 0 |
| tidegate-mosaic | 7 | 52 | 0 | 0 |
| twin-signal-rendezvous | 8 | 172 | 0 | 0 |

The no-op/revisit counts show that some published lines contain inefficient or
deliberate repeated actions. They do **not** turn the corpus into failed-run
data: all packaged rows are still on one successful path, and no rejected or
truncated rows are present.

## Mechanism coverage

The generator uses the official design vocabulary. Across the 11 specs it
declares 41 distinct terms, all of which exist in the official vocabulary.
However, only 30 of the 46 official terms that occur in at least one official
game are represented: **65.2% term coverage**.

Most consequential omissions are:

- `hazard.static` (7/25 official games);
- `topo.wrap` (4/25);
- `gate.plate`, `manip.swap`, `manip.terraform`, and `program.compose` (3/25
  each);
- `carry.hold`, `info.viewport`, `move.push`, and `phys.balance` (2/25 each).

Generated primary objectives are over-concentrated relative to the official
table:

| Objective | Official games | Generated games |
|---|---:|---:|
| reach_goal | 11 | 1 |
| match_pattern | 6 | 3 |
| cover_targets | 4 | 2 |
| collect_all | 2 | 1 |
| balance | 1 | 0 |
| sequence | 1 | 2 |
| survive (generated label) | 0 in primary-objective table | 2 |

The panel exercises all seven action IDs, but only two games declare
`ACTION7`. Every generated spec declares visible refusal feedback; none omits
or hides refusal. This makes the panel friendlier than the harder official
subset and is another reason not to treat it as a hidden-score estimator.

Use it together with the 25 official public games and the parametric panel:

- Skyfall: independent mechanics and interface diversity;
- official public: the release-relevant distribution;
- parametric: a separate generated transfer check.

## Intended use

### Use now

1. Detect prompt/tool regressions on visibly different mechanics and layouts.
2. Stress keyboard, click, no-op, animation, and multi-level handling.
3. Check that a policy can produce nonzero levels without depending on the 25
   official public games.
4. Provide a fixed, no-Kaggle-quota environment for repeated A/B runs.
5. Verify that a harness starts games, executes actions, records animations,
   resets game-overs, and writes valid scorecards.

### Do not use yet

1. Do not treat a gain here as an expected Kaggle score gain.
2. Do not train on the 11 winning-only trajectories as if they represented
   exploration and recovery.
3. Do not expose source, specs, `solve_plan`, or baseline action arrays to the
   evaluated agent.
4. Do not tune on this panel and then call it an untouched transfer set.
5. Do not run the paid upstream generator or its play-test without separate
   approval; the documented measured cost is roughly USD 15-50 per T1 game and
   2-6 hours wall-clock.

If generating new trajectories later, the valuable data is not another shortest
winning route. It is the sequence of hypotheses, discriminating probes,
contradictions, rollback/recovery decisions, and observed transition tests.

## Reproducible commands

The adapter converts upstream slugs to Arcade-compatible IDs while preserving
the source game ID and hashes:

```bash
python -m src.arc3_lab.skyfall static-audit \
  --repo external/skyfall_arc_agi_3_games \
  --output research/SKYFALL_GENERATOR_STATIC_AUDIT.json

python -m src.arc3_lab.skyfall prepare \
  --repo external/skyfall_arc_agi_3_games \
  --environment-dir external/skyfall_environment_files \
  --output research/SKYFALL_GENERATOR_EDITION.json
```

The runtime replay and Arcade smoke need Python 3.12 with the competition
wheels:

```bash
/tmp/skyfall-py312/bin/python -m src.arc3_lab.skyfall runtime-audit \
  --repo external/skyfall_arc_agi_3_games \
  --output research/SKYFALL_GENERATOR_RUNTIME_AUDIT.json

/tmp/skyfall-py312/bin/python -m src.arc3_lab.skyfall arcade-audit \
  --repo external/skyfall_arc_agi_3_games \
  --environment-dir external/skyfall_environment_files \
  --output research/SKYFALL_GENERATOR_ARCADE_AUDIT.json

/tmp/skyfall-py312/bin/python -m src.arc3_lab.skyfall taaf-smoke \
  --environment-dir external/skyfall_environment_files \
  --taaf-src research/vendor/taaf-bundle/src/tufa-arc-agi-framework/src \
  --output research/SKYFALL_GENERATOR_TAAF_SMOKE.json

/tmp/skyfall-py312/bin/python -m src.arc3_lab.random_smoke \
  external/skyfall_environment_files \
  --panel skyfall_generated \
  --max-actions 3 \
  --seed 0 \
  --output research/SKYFALL_GENERATOR_RANDOM_SMOKE_SCORECARD.json
```

The panel is locked as `skyfall_generated` in
`configs/arc3_panels.json` with `training_allowed=false`.

## Decision

Keep `skyfall_generated` as a secondary local transfer panel. It is useful for
rejecting brittle prompt/tool changes and for finding parser/runtime failures,
but the primary release decision still requires official public-game evidence
and, eventually, a controlled Kaggle development run. The generator direction
can later supply exploration-rich data only if we deliberately capture failed
and recovery trajectories rather than consume the winning-only shelf.
