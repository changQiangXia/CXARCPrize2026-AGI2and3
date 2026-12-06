# Shared Project Principles for ARC-AGI-2 and ARC-AGI-3

Recorded:

- UTC: `2026-10-21T19:25:17Z`
- UTC+8: `2026-10-22T03:25:17+08:00`

Updated:

- UTC: `2026-10-31T09:34:20Z`
- UTC+8: `2026-10-31T17:34:20+08:00`
- Added the breakthrough-only remote-dev gate for both competitions.
- UTC: `2026-10-21T19:50:57Z`
- UTC+8: `2026-10-22T03:50:57+08:00`
- Added the transferable-experience retrieval rule in section 4.
- UTC: `2026-10-22T16:25:12Z`
- UTC+8: `2026-10-23T00:25:12+08:00`
- Added baseline identity, version-variance, and one-slot submission lessons.
- UTC: `2026-10-22T16:37:37Z`
- UTC+8: `2026-10-23T00:37:37+08:00`
- Added best-version archiving, exact-cell hashing, and infrastructure/score
  separation rules.
- UTC: `2026-10-25T05:51:17Z`
- UTC+8: `2026-10-25T13:51:17+08:00`
- Added the official-public one-step counterfactual rule: execute candidates
  instead of assuming negatives, never train on evaluation-only panels, and
  retain a small effect model only as an advisory safety prior unless complete
  game outcomes improve.
- The same rule applies to official-public click counterfactuals and the
  component-target scorer.

These principles apply equally to both competitions. Competition-specific
details change how they are implemented, not whether they apply.

## 1. Use resources rationally

- Treat local compute, Kaggle GPU time, runtime, storage, submissions, and human
  attention as scarce resources.
- Do the highest fraction of development, replay, validation, and tuning
  locally.
- Use Kaggle online runs only for a concrete question that the local
  environment cannot answer, normally as a final dev or integration check.
- Run at most one training job at a time.
- Reuse public artifacts and local caches once acquired.
- Prefer stopping an unproductive experiment early over spending the full
  budget to obtain an uninformative result.
- Every externally visible run must have a predeclared purpose, pass/fail
  criterion, and stop condition.
- A one-slot submission must not be used to sample variance or test an
  unverified notebook family.
- Do not request a remote dev slot for a small mechanism delta, a mechanism
  that is merely installed, a higher local mean without a matched control, or
  a score change observed only on an already-inspected public panel.
- Before requesting remote dev, require a predeclared breakthrough gate:
  actual behavioral activation, a matched control, an independent
  task/game-disjoint panel, no material regression in the weak tail, and a
  reproducible positive effect that survives the fixed panel and promotion
  threshold. If only a small local mechanism has changed, keep working
  locally instead of using Kaggle as a variance probe.
- Never submit without explicit user approval.

## 2. Improve from a public baseline

- Start from the strongest reproducible public notebook or solver that fits
  the available resources.
- Pin and record the baseline source, version, model, configuration, and
  measured score before modifying it.
- A baseline score is invalid without the exact source/version identity. The
  same notebook family can vary by many points across runs and versions.
- Archive the exact best-scored version, not merely the latest version. Keep
  the full score history and source hash so a selected version cannot silently
  change underneath an experiment.
- Record multiple public version scores as observations, not as a stable
  expected value; never use the best public score alone as a target.
- Reproduce the baseline before claiming an improvement.
- Change one mechanism at a time and compare it against the same baseline.
- Hash the executable cells and patches against both the exact control and the
  treatment. Similar notebook titles and shared lineage names are not enough.
- Do not confuse public votes, title-claimed scores, or one lucky submission
  with verified performance.
- Preserve provenance and attribution for public code, data, models, and ideas.
- A private delta must have a mechanism and independent evidence. Obscurity
  alone is not an advantage.

## 3. Build a tight local evaluation system

- Implement the official metric and data contract exactly.
- Use paired comparisons on the same task/game, seed, model revision,
  configuration, budget, and stopping rule.
- Keep fixed task-disjoint or game-disjoint holdouts and never redraw them
  after seeing results.
- Report distribution and failure structure, not only the global mean.
- Include coverage, variance, worst-case regressions, runtime, token/action
  cost, and incomplete runs in the report.
- Distinguish competing bottlenecks before optimizing:
  - candidate generation versus candidate selection;
  - successful completion versus efficiency;
  - model quality versus serving/runtime quality.
- Treat timeout-truncated or misconfigured runs as invalid or censored results,
  not as normal samples.
- Record every active configuration flag and every artifact needed for replay.
- Treat public-to-hidden/leaderboard transfer as an empirical relationship that
  must be documented, not assumed.
- Keep infrastructure hardening separate from score mechanisms. Input and
  model hashes, mount fallbacks, startup watchdogs, artifact guards, and
  request timing reduce failure risk but do not establish a metric gain.
- Audit candidate recall before spending on a ranker. In ARC3, exact
  component-center candidates covered only `17.58%` of verified route clicks,
  even though several games tolerated one-pixel click offsets. A high local
  ranking metric over the wrong candidate set cannot become score.
- Require grouped CV, the fixed split, and the complete-game policy to agree.
  Several 2026-10-25 learned rankers improved one proxy while reversing on the
  fixed split or losing net levels in exact-engine policies.
- Keep goal-aware labels separate from immediate-effect labels. A route-next
  equivalence label is a better diagnostic target than HUD/no-op detection, but
  it still does not prove progress under hidden goals.
- Never confuse a perfect public-route oracle with hidden performance. The 25
  official public environments are development resources; a 100% exact-state
  lookup there is useful for parser/replay validation and has no direct
  leaderboard credit.
- A single higher public-run headline is not scheduler evidence. The cached
  Form-D1 formula reproduced exactly, but matched simulation lost `2.91`
  projected levels at six hours and gained only `0.083` at nine hours.

## Competition mapping

| Shared principle | ARC-AGI-2 implementation | ARC-AGI-3 implementation |
|---|---|---|
| Rational resources | Serial local TTT/fine-tuning; offline candidate generation and selector audits | Local event replay and scheduler simulation; minimal remote stack checks |
| Public baseline | Pin the NVARC lineage, reproduce seed scores, isolate augmentation/TTT/selector changes | Pin the exact best Franzen/Duck source/version, isolate harness and scheduler changes |
| Tight local evaluation | Task-level pass@2, oracle coverage, top-2 selection, paired seeds and fixed task holdout | Game-level RHAE, completed levels, coverage, paired passes and fixed game holdout |

## Competition-specific translation

### ARC-AGI-2

- Separate `oracle@pool` from selected pass@2.
- Record candidate origins, view/seed, rank, confidence, TTT cost, and final
  selection.
- Use task-disjoint holdouts for any selector or learned reranker.
- Dynamic compute allocation maps to prioritizing tasks by expected marginal
  candidate coverage.

### ARC-AGI-3

- Separate level completion from action efficiency.
- Preserve full action/event traces and scheduler decisions.
- Use a hidden-parity mode that withholds local engine privileges.
- Dynamic compute allocation maps to scheduler priority, stopping, and
  game-level budget redistribution.

## 4. Mine transferable experience when inspiration stalls

When a candidate plateaus, two consecutive local experiments produce no
credible gain, the public baseline looks saturated, or the next mechanism is
unclear, consult the `kaggle-score-climb` experience library before inventing a
new subsystem. Use `agentic-kaggle-skill` only to translate an accepted idea
into a compliant experiment and Kaggle execution path.

The retrieval process is:

1. Diagnose the bottleneck from local traces and metrics first.
2. Select 3-5 structurally analogous competitions by task,
   metric, data regime, failure mode, and resource constraints.
3. Read only the routed case cards, technique entries, and cross-case sections;
   do not bulk-read the full case library.
4. For every borrowed idea, record the source slug or claim ID, mechanism,
   reported numeric evidence and evidence grade, the first falsification
   experiment, cost, risk, and kill criterion.
5. State both the conditions under which the analogy should hold and the known
   boundaries or counterexamples.
6. Run a paired local comparison against the current baseline. A cross-domain
   analogy is a hypothesis, not evidence of gain.

Useful transfers are usually in validation design, metric arbitrage, candidate
selection, reranking, calibration, ensembling, budget allocation, fallback
behavior, and failure recovery. The following are not transferable without
new evidence: leaderboard-specific tuning, assumptions about hidden-test
distribution, platform-specific timing, and interface or rule details from
another competition.

The output of this review belongs in the relevant competition's
`research/` directory and should update its improvement plan or experiment
ledger. A transferable lesson is retained only when its local test has a
predeclared baseline, success threshold, and stop condition.

## Explicit deployment question

ARC-AGI-2's strongest public route performs per-task TTT on the tasks present in
the final run. This is distinct from using Kaggle as a development environment.
If that route is used for the final competition submission, the TTT step must be
explicitly classified as part of competition inference and separately approved;
it should not become a loophole for general online model-development work.
