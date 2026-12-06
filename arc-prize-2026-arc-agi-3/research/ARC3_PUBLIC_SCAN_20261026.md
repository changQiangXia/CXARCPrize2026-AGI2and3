# ARC3 Public-Area Scan

Recorded:

- UTC: `2026-10-26T04:07:41Z`
- UTC+8: `2026-10-26T12:07:41+08:00`
- Scope: public ARC-AGI-3 kernels, discussions, score histories, and linked
  public repositories

## Collection boundary

The NVIDIA Kaggle skill cache was refreshed once with bounded requests:

- discussions sorted by creation time: two pages, 100 records fetched;
- kernels sorted by creation time: two pages, 100 records fetched.

Cache totals:

- 135 discussions, date range 2026-03-25 to 2026-10-26;
- 167 competition-scoped kernels, date range 2026-10-18 to 2026-10-25.

Since the prior cache:

- four genuinely new discussions were found;
- 21 kernel records had newer run timestamps;
- several recent kernel-list rows were unrelated non-ARC notebooks and were
  excluded from technical conclusions.

No competition submission, score polling, private-data access, or remote run was
performed during this scan.

## Current public frontier

The latest public gap-analysis notebook records the following leaderboard
snapshot for 2026-10-25:

| Rank | Team | Public score |
|---:|---|---:|
| 1 | Yi-Chia Chen @ Fields Model | 71.48 |
| 2 | Tufa Labs | 68.91 |
| 3 | Team Turducken | 56.02 |
| 8 | NVARC3 | 45.90 |
| 16 | Daniel Franzen | 38.85 |
| 19, gold line at snapshot | Advaith Vecham | 38.22 |

This is a leaderboard `best-of` view. Every team is represented by its maximum
daily submission. It is not the distribution of one fixed candidate.

## Exact accessible-source scores

Score values below were read from each kernel's version history:

| Public source | Evidence | Score |
|---|---|---:|
| `romantamrazov/the-agi-boys-i-am-better` | best of 86 versions; latest version `0.00` | **35.35** |
| `dfranzen/arc-agi-3-milestone-2-solution` | v1 | **34.30** |
| `vickyfym/arc-agi-3-lalalia-final` | v1 | **33.94** |
| `yongjiehishi/arc3-duck-lab-t06` | v6 | **33.78** |
| `tantan0327/arc3-franzen-dprime` | v1; v2 scored `0.00` | **33.55** |
| `jingshuifu/arc3-m2-solution` | v1 | **33.22** |
| `weitaoguo/affectify-arc-dfranzen-form-d1` | v1 | **32.61** |
| `dennis6886/arc3-d-prime-public-base` | v2 | **32.59** |
| `yukailiu/arc-agi-3-champion-solution` | best of 40 versions | **30.96** |
| `samuraiiii/priced-curiosity-ec` | v1 | **0.21** |
| `adi4r86/arc-agi-3-exploration-baseline` | v2 | **0.15** |
| `hylin16/arc3-auditable-cpu-batching` | v1 | **0.08** |

Implications:

- accessible public notebooks cluster around `33-35`;
- the visible gold-line snapshot was `38.22`;
- the very top scores use unpublished harness/model work;
- a candidate near `35` is competitive with the public frontier but still not
  gold without additional private mechanism;
- the `0.00` entries in otherwise successful version histories are a material
  execution-risk warning.

## New high-signal public material

### 1. Gap analysis: the harness moves more than small model changes

Source:

`cosmorin/why-1-is-1-arc-agi-3-gap-analysis`

Reported facts:

- same model and stack averaged `45.32` on 25 public games x 4 passes;
- a dynamic time allocator collapsed the score to `10.24` because it divided
  the total remaining budget by live sessions and implicitly reduced session
  deadlines from about `29,500s` to `900s`;
- 96/100 affected runs died around 100 minutes;
- generation fell from `17.10M` to `5.12M` tokens without any model change;
- in 100/100 incomplete baseline runs, no actions were spent beyond the first
  uncleared level;
- losing runs spent about `1,584` tokens/action versus `760` on winning runs;
- agents often abandoned at about `0.67x` the human action budget, while late
  successful breakthroughs reached up to `1.14x`;
- clears had median `689` tokens/action versus `1,421` on stalls;
- unique-board rate remained high during stalls, so board change alone is not
  progress;
- their strongest transferable rule was: when deliberation cost rises while
  progress stalls, switch to cheap probes rather than generate longer reasoning;
- in-run test-time training was judged impractical in the 9-hour envelope.

Transfer:

- preserve fixed generous session deadlines;
- do not let a scheduler reduce deadlines merely because another game starts;
- never use a fixed low token cutoff;
- use within-game degradation in progress-per-token as an adaptive signal;
- prefer one cheap exploratory action over another long reasoning turn.

### 2. CPU paper reproduction: patience and allocation are the measurable lever

Source:

`tantan0327/arc3-paper-cpu-reproduction`

Public artifact:

`tantan0327/arc3-paper-artefacts`

Reported findings:

- public leaderboard rank is a maximum over many daily draws, not a fixed-model
  mean; one family had draw-level standard deviation around `3` near the
  27-point band;
- an event-driven 110-game, 9-hour, 10-slot simulator matched an observed
  25-game/10-slot run to one action;
- a clairvoyant allocation oracle was only about `2` points above D-prime and
  about `4` above the Franzen base in calibrated regimes;
- two 60-minute hard-game runs cleared 69 levels;
- hard games were slow, not stuck: median tokens to first clear were about
  `20k`, later clear gaps were `30-80k`, and one success needed about `180k`;
- eleven one-pass arm runs covering objective handbooks, a census, motion
  theory, and a stack all stayed inside the base-run level band;
- a theory-guided planner completed `0/37` tested levels;
- UNDO restored the board in only 1/25 games;
- cheaper action/token cost projects meaningful score gains, but this is a
  serving-efficiency counterfactual, not an agent improvement.

Transfer:

- D-prime/base-style patience remains important;
- no hard stall cutoff;
- do not prioritize an executable world-model or rule planner from the current
  evidence;
- do not assume UNDO is reliable;
- the scheduler has limited headroom, so it cannot close the top-team gap by
  itself;
- agent tokens-per-level efficiency is the larger remaining multiplier.

### 3. `arc-skill`: prediction and notes discipline

Public source:

`https://github.com/pbshgthm/arc-skill`

Reported public result:

- Claude Opus 5 with this skill completed all 25 public games;
- `183/183` levels and RHAE `100`;
- 7,645 actions versus a median human total of 17,135;
- 7,627 predictions, 443 misses;
- single exploratory test presses missed `37.1%`; planned sequences missed
  `2.9%`;
- 91.6% of actions were executed inside plans;
- context was compacted 115 times;
- the persistent notes were a one-page `Verified / Assumed / Plan` record;
- verified facts required event IDs, and level completion demoted prior
  verified mechanics to assumptions until revalidated;
- batching is allowed only for proven mechanics and stops on the first miss;
- the executable model tier was attempted once, failed to fit the recorded
  transitions, and was not needed to win the game.

Transfer:

- hard prediction is a strong mechanism for a highly compliant frontier model;
- the safer form for our smaller target model is a mandatory prediction only
  on multi-action plans plus a soft ledger on single probes;
- the one-page note structure should become the canonical playbook schema;
- a fresh level must demote level-scoped rules to assumptions;
- batch execution must stop at the first prediction miss;
- this is strong mechanism evidence, not proof that Qwen will follow the same
  policy.

### 4. Winner-path replay is a high-upside post-processing lead

Sources:

- `bigbag1983/arc3-franzen-graft-v8`
- discussion/write-up context for `mahuagui v18`

Observed mechanism:

1. retain the successful actions of each completed level during the main run;
2. after the LLM run ends, open a second run on the same competition scorecard;
3. replay the deterministic successful action segments with zero LLM calls;
4. the environment keeps the maximum score across runs, so a failed replay
   should not lower the existing result.

The source implementation scored `25.99` in its containing candidate, so this
is not evidence that the surrounding stack is strong. It is a mechanism lead,
not a validated standalone gain.

Required audit:

- confirm that multiple runs per scorecard and max aggregation are allowed by
  the official rules;
- prove exact deterministic replay on the public engine;
- verify behavior after level transitions, animation frames, camera changes,
  RESET, and GAME_OVER;
- ensure replay failures are isolated and never replace the original run;
- measure action count and score change on all public games.

This is potentially the cleanest score-only post-processing after completion:
same successful route, fewer actions, no extra model judgment.

### 5. No-op repeat guard is the only publicly reported replicated switch in one
negative-result notebook

Source:

`yongjiehshi/arc3-duck-lab-t06`

The author reports:

- more actions and more concurrency did not move hidden scores materially;
- raising local admission control from 10 to 24 improved a local panel but
  regressed the private-set draws;
- a scheduler derived directly from the RHAE formula lost to the hand-tuned
  heuristic;
- `ARC3_NOOP_REPEAT_GUARD=1` added 16 levels on 25 public games and replicated.

Our evidence-loop candidate already enables `ARC3_NOOP_REPEAT_GUARD=1`.

### 6. Runtime risk remains material

New discussion `752727`:

- notebook offline run completed in 8h24m with public mean `44.81`;
- private scoring produced `0.00`;
- the author cannot see whether the private rerun loaded the model or played
  any game.

Related discussion `752147` reports model-mount errors. The host has not yet
published a mechanism-specific explanation for every zero.

Consequence: preserve startup checks, per-game state validation, model-mount
fallback, and post-run artifact checks. A policy improvement is irrelevant if
the private run fails before game execution.

### 7. Qwen licensing question is unresolved

New discussion `752709` asks the host whether Qwen3.8-Flash-Next is
prize-eligible under the competition's open-source clauses. The thread had no
answer at scan time.

No technical decision is required immediately, but prize eligibility is a
separate risk from score and should be tracked until the host responds.

## Contradictions and interpretation

| Observation | Conflicting observation | Resolution |
|---|---|---|
| Tufa says hand-crafted tools did not help | `arc-skill` reports 100 public RHAE with a prediction-enforced tool | mechanism is not generic tool count; enforcement, notes, and on-demand compute matter |
| Scheduler is the main host-side lever | CPU study bounds scheduler headroom to roughly +4 over base | scheduler is important but insufficient for top scores |
| More active streams helped one local panel | private draws and another controlled run regressed | keep 10 active streams |
| Hard games need early stopping | 60-minute traces clear hard games slowly | use soft priority, not hard stops |
| Theoretical planners sound promising | theory planner completed 0/37 | do not promote before exact replay |
| UN DO should help recovery | UNDO restored only 1/25 public games | keep it optional and evidence-gated |

## Recommended next steps

### Immediate

1. Finish the current safe evidence-loop candidate; it matches the strongest
   mechanism family in the scan without changing scheduler/model.
2. Canonicalize its playbook around `Verified / Assumed / Plan`.
3. Require evidence IDs for verified facts and demote level facts on transition.
4. Keep fixed generous deadlines and `10` active streams.
5. Keep `ARC3_NOOP_REPEAT_GUARD=1`.
6. Do not change admission control or replace the scheduler with a formula
   derived directly from RHAE.

### After the current scoring result

1. Audit winner-path replay on all public games before considering any remote
   experiment.
2. Add soft prediction telemetry to single actions and mandatory predictions to
   batched actions.
3. Use an adaptive deliberation-stall signal: rising tokens/action without new
   gameplay novelty triggers one cheap probe, not a global action threshold.
4. Test a memory-only and a memory+prediction pair separately; do not combine
   them into one attribution-confounded candidate.

## Source links

- [Gap analysis](https://www.kaggle.com/code/cosmorin/why-1-is-1-arc-agi-3-gap-analysis)
- [CPU paper reproduction](https://www.kaggle.com/code/tantan0327/arc3-paper-cpu-reproduction)
- [Paper artifacts](https://www.kaggle.com/datasets/tantan0327/arc3-paper-artefacts)
- [arc-skill](https://github.com/pbshgthm/arc-skill)
- [No-op guard negative-result notebook](https://www.kaggle.com/code/yongjiehshi/arc3-duck-lab-t06)
- [Winner-path replay candidate](https://www.kaggle.com/code/bigbag1983/arc3-franzen-graft-v8)
- [Succeeded 0.00 report](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/752727)
- [Qwen licensing question](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/752709)

## Claim boundary

Kernel scores are version-history observations. The gap analysis, paper, and
`arc-skill` results are public reports whose mechanisms have not been reproduced
under our exact model and harness. No scan result alone justifies another
remote candidate or scoring submission.
