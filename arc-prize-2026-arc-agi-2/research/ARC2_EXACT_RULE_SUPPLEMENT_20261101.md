# ARC2 supplemental exact rules

Recorded:

- UTC: `2026-11-01T15:40:42Z`
- UTC+8: `2026-11-01T23:40:42+08:00`

Status: `passed_full_training_and_test_shaped_audit`

## Discovery

A generic enumeration over the 419 single-grid functions in the MIT-0 rule
library found four color-mapped transforms that were not represented by the
base `exact_predictions` path for the matched tasks:

- `mark_double_background_vertical_separator_three`;
- `union_vertical_panels_across_separator_three`;
- `mark_double_background_horizontal_separator_eight`;
- `mark_double_background_horizontal_separator_three`.

A Verantyx Cross-Solver replay found two more generic programs:

- `mod_copy_flip`;
- `fill_enclosed`.

The supplement accepts a transform only when:

1. it reproduces every demonstration exactly, or an inferred color map makes
   every demonstration exact with compatible shapes;
2. the resulting test grid is valid;
3. all firing supplemental rules agree on one grid.

Implementation:

- `src/exact_rule_library_plus.py`
- SHA-256:
  `0b8843b37c7942239110baaf6f26fcc727b6ba66e930c539a9fdeb4cdc1a4ae8`

## Audit

Artifact:

- `research/ARC2_EXACT_RULE_SUPPLEMENT_20261101.json`
- SHA-256:
  `260029bb4632f7ef16376ff169d673596f018741dad363ed5d1614d04ec5cb60`

| Dataset | Firings | Unique | Exact | Wrong |
| --- | ---: | ---: | ---: | ---: |
| 1,000 training tasks / 1,076 outputs | `14` | `14` | `14` | `0` |
| 240 test-shaped tasks / 259 outputs | `5` | `5` | `5` | `0` |

The supplement adds:

- 7 outputs over the base rule library on the full training corpus;
- 4 outputs over the base rule library on the test-shaped corpus;
- therefore test-shaped exact-rule coverage rises from `68` to `72`.

The combined base+supplement portfolio alone yields `72` unique exact outputs
across `67/240` tasks, a task-normalized floor of `27.9167`, with `0` wrong
outputs.  This excludes all model attempts and candidate diversity.

The four new test-shaped outputs are:

- `0c9aba6e_0`;
- `195ba7dc_0`.
- `00576224_0`;
- `00d62c1b_0`.

The first two are supported by two independent color-mapped rule names each;
the Verantyx additions are unique CEGIS program fits.

## Search completeness

Additional sweeps were run before stopping the rule-only branch:

- all `419` single-grid functions in the library;
- `63` parameterized variants covering crop colors, gravity directions,
  scale, tiling, same-color axis/diagonal connections, and bounding-box modes;
- a `26 x 26` curated two-step composition search over geometry, crop,
  gravity, scaling, tiling, line connection, fill, and column extension.

The parameterized sweep produced `15` exact test-shaped rule firings across
`6` outputs, but added `0` outputs beyond the base rule portfolio.  The
two-step composition sweep produced `10` exact test-shaped outputs and again
added `0` beyond the base portfolio.  Only the four color-mapped rules and two
Verantyx programs above added unique coverage.

## Candidate

Update `2026-11-02T01:10+08:00`: the rule-skip lineage now has a stronger
local finalist that unions this rule portfolio with the audited MIT-0 CPU
verified-search programs:

- path: `kaggle_kernels/candidate_arc2_rule_skip_frozen_union/`;
- `81` exact test-shaped outputs across `75` tasks;
- task-normalized rule floor `31.25`, up from `27.9167`;
- wrong `0`;
- full details: `research/ARC2_VERIFIED_SEARCH_UNION_20261102.md`.

### Rule-skip frozen primary exact-plus

`kaggle_kernels/candidate_arc2_rule_skip_frozen_plus/`

- kernel:
  `intoxicatinglips/arc2-rule-skip-frozen-primary-exact-plus`;
- parent: triple-pass frozen-primary exact-plus;
- computes the rule-covered tasks before Pass A;
- skips all A/B/C TTT for tasks where every test output has one unique
  demonstration-exact rule;
- public test-shaped skip set: `67` tasks / `72` outputs;
- removes about `28%` of task TTT slots from the GPU budget;
- notebook SHA-256:
  `19c2d94fafa4410d8087f68d1a8711c9015b5adf05badc58760a87a5403da74c`;
- metadata SHA-256:
  `2e98f5cc8c8779d382aaa7a08b5ffb07a3329be5c3395cf564f3ef31469a2b55`;
- manifest SHA-256:
  `ebf43db508550b6f87ce31c049f70196c3eb86b1337afe57570d6125d9a1a1d7`;
- notebook size: `939,345` bytes;
- static validation: all checks passed.

### Koushik aggressive exact-plus

`kaggle_kernels/candidate_arc2_koushik_aggressive_plus/`

- kernel:
  `intoxicatinglips/arc2-koushik-astra-aggressive-exact-plus`;
- parent: Koushik + Astra + structural V23 + aggressive exact rules;
- notebook SHA-256:
  `660b75ba3d0a59deca3bc4dbe436e68901569f76ae369b8323ae8e897e0b5c45`;
- metadata SHA-256:
  `a93a466b87c1569b946bfd3e2672e7ba0d38ce467de18786f9344318d5bd51ac`;
- manifest SHA-256:
  `080b43120aa475a955ad4992a8461b6fd1a389fe1f5cab54db515ebd721ac370`;
- notebook size: `858,676` bytes;
- static validation: all checks passed.

### Triple-pass exact-plus

`kaggle_kernels/candidate_arc2_triple_pass_frozen_plus/`

- kernel:
  `intoxicatinglips/arc2-triple-pass-frozen-primary-exact-plus`;
- parent: triple-pass frozen-primary exact-rule candidate;
- notebook SHA-256:
  `6a54343e2c45e05c38e09d10838b0074d84138bdffcd121de2dbb0efe1c38b05`;
- metadata SHA-256:
  `a1692b1e611386c4dbe42e43aa049de4e39e795b8459d2f4c5b64fbcd6ae2eac`;
- manifest SHA-256:
  `6d54c8f566101cd4f1d8a7b3c8770290edc0d6a79e15e687bcd2bf6782808f19`;
- notebook size: `934,478` bytes;
- static validation: all checks passed.

Final inference still derives predictions from demonstrations and test inputs.
No task ID or stored answer is used.  The candidate remains unauthorized for
push, dev, or scoring until the user explicitly approves it.

## Test-shaped half-cost panel, A pass

Artifact:

`/root/arc2_artifacts/reports/ARC2_EXACT_RULE_TEST_PANEL16_A.json`

- tasks/outputs: `16 / 21`;
- all rule-active;
- completed: `16/16`;
- timeout: `0`;
- candidate files: `168`;
- elapsed: `1,044s` from the runner, `1,020.7s` summed task telemetry.

| Arm | Task-normalized score | Solved |
| --- | ---: | ---: |
| Half-cost A control | `93.75` | `20/21` |
| Safe duplicate-only rules | `93.75` | `20/21` |
| Aggressive unique-rule attempt 2 | **`100.00`** | **`21/21`** |

The aggressive overlay changed only:

- `239be575:0`: already solved, no score effect;
- `29623171:0`: replaced a wrong `attempt_2` with the exact rule output.

Result: `+6.25` panel points, one gain, zero losses, `attempt_1` unchanged.

The control had 14 duplicate outputs, all of them already correct.  Therefore
the duplicate-only gate correctly made no changes on this panel.

The same panel's B arm is running serially; it will determine whether pooled
A+B plus the frozen primary still preserves this result under seed diversity.

## Test-shaped half-cost panel, A+B final

Artifact:

`/root/arc2_artifacts/reports/ARC2_TEST_PANEL16_AB_FINAL.json`

- A: `16/16`, no timeout, `1,020.7s` task telemetry;
- B: `16/16`, no timeout, `1,065.2s` task telemetry;
- B candidate files: `168`.

| Arm | Score | Delta | Gain | Loss |
| --- | ---: | ---: | --- | --- |
| Half-cost A control | `93.75` | - | - | - |
| Pooled A+B | `93.75` | `0.0` | none | none |
| Frozen A top-1 + pooled second | `93.75` | `0.0` | none | none |
| Frozen/final + exact-rule-plus | **`100.0`** | **`+6.25`** | `29623171_0` | none |

The B seed did not recover the one missing output, but it also caused no
regression.  The unique exact-rule layer did recover it.  This independently
supports the rule-skip architecture: all 16 panel tasks are in the
fully-covered set, and their rule outputs reach `21/21`.
