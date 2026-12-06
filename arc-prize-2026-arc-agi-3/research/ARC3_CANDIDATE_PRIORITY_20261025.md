# ARC3 Candidate Priority After Local Audits

Recorded:

- UTC: `2026-10-25T08:39:24Z`
- UTC+8: `2026-10-25T16:39:24+08:00`
- Updated UTC: `2026-10-25T10:07:30Z`
- Behavior-validated UTC: `2026-10-25T10:11:00Z`
- Cross-source phase-key audited UTC: `2026-10-25T10:16:00Z`
- Full regression UTC: `2026-10-25T10:46:00Z`
- P1 minimal-pair ready UTC: `2026-10-25T10:37:00Z`
- Public-source refresh UTC: `2026-10-25T10:38:00Z`
- Memory-attribution pair ready UTC: `2026-10-25T10:43:00Z`

This document ranks the current local ARC-AGI-3 score mechanisms before any
online dev run. Online remains validation-only and requires explicit approval.

## Evidence summary

| Direction | Local evidence | Coverage | Current judgment |
|---|---|---|---|
| Level-1 early fork at action 8 | level-1 route rank-1 `6.7% -> 40.0%`; game-cluster delta mean `+33.3pp`, 95% CI `[+13.3pp, +60.0pp]`, W/T/L `5/10/0` | 15 level-1 games | dev hypothesis; exact paired p `0.0625`, no positive pass-0 completion association |
| One-shot level-1 retry at action 140 | reachability-corrected coverage gain `+1.37` games; score proxy `+0.157`, lower `+0.073`, W/L/T `14/1/10` | 131/500 runs reach the checkpoint | positive but weaker than the legacy full-attempt proxy |
| All-history top3 control prior | route-first top3 recall `80.0%` in the canonical audit (`80.9%` on the legal-filtered 94-row follow-up) versus random control `23.9%`; 30-control gate retains broad per-game support | control-leading transitions across 16-17 games | good compact prior, still needs paired model run |
| R100 solved-memory suffix | mean memory block `4,617.2 -> 3,022.4` chars, `-34.5%` | every solved-memory use | efficiency candidate; no completion evidence |
| Phase-aware failure guard | `303` potential repeated no-op/HUD opportunities across `17/25` games, zero observed later-success conflicts | 17 games | plausible guard; recovery hints rejected |
| Goal predicate verifier | exact structural transfer concentrated in `ls20`/`sb26`; combined gate 95% CI `[66.7%, 100%]` over only two games | two games for high-support evidence | secondary diagnostic branch |

## Priority

### P0-control: solved-memory attribution

Before treating `30.23` as a mechanism-positive base, compare the exact scored
memory-v3 notebook with memory off on the same source and panel:

- `memory_off`: `intoxicatinglips/arc3-memory-attribution-off`;
- `memory_on`: `intoxicatinglips/arc3-memory-attribution-on`.

The two notebooks differ only by title and
`ARC3_SOLVED_LEVEL_MEMORY=0/1`. Public exact Franzen v1 was observed at
`34.30`, while public memory-only runs span `26.70-31.46`, so the memory effect
is still unproven. Run Stage 0 at one pass/arm first and use the four-pass gate
only if integration and safety pass. This is now the first attribution
question to settle before P0/P1 mechanism tests.

### P0: Early fork + retry stack

Use the matched `retry_only` arm from
`kaggle_kernels/arc3_minimal_fork_retry_arms/` as the first score experiment.
The combined fork/retry candidate remains the eventual P0 hypothesis, but fork
evidence is currently weaker and should not decide the first treatment. The
candidate family is anchored on the scored `30.23` memory candidate and enables
only two score-oriented controls:

- one level-1 fork after eight actions;
- one level-1 RESET retry after 140 actions.

Context-drain, no-progress, cycle, repeat, action-effect, evidence, and learned
click branches are explicitly off. Fork timing has a positive route-ranking
point estimate but only borderline exact paired significance. The retry has
the stronger completion proxy but carries the known late-success risk, so both
remain separately switchable and unproven on complete-game RHAE.

The action-8 fork is not promotion-grade on its own. The 15 level-1
checkpoints contain `5` selected-only and `0` current-only pairs, which gives
exact McNemar and game sign-test p-values of `0.0625`. The separate pass-0
completion association is `2/6` for route hits versus `4/9` for misses. This
supports keeping the fork in the screening matrix, not claiming a completion
gain.

Exact first-level replay sharpens that caution. On `1,176` success/failure
pairs across 20 discriminative games, `98.3%` diverge within eight actions and
`99.7%` of failed runs later try a winning action type. Successful traces give
the same action at an exact divergence state only `10.3%` of the game-level
macro time. Do not add more early forks, action-type repetition heuristics, or
public-state lookups. See
`research/ARC3_STATE_ALIGNMENT_AUDIT_20261025.md`.

The previous four exact actions improve pair-level winner unanimity only from
`7.4%` to `38.9%`; the failed action is still another winning action in
`43.0%` of pairs. State-plus-history dictionaries remain too fragmented for
promotion.

After requiring unanimous winner support and zero observed support for the
failed action, only `68` state-only and `104` state-plus-four-action
preference pairs remain, across only `10` games. Three games contribute most
examples, so preference fine-tuning is not authorized from this slice.

The Kaggle GT Replays fallback adds 25 continuous human sessions with 125
RESET events. Only 32 occur before level 1 is completed; 31 happen before 140
actions, with median 20 and p90 67.1. Human resets therefore do not support a
universal 140-action rule. Keep 140 solely as the model-specific threshold
that survived the public rerun proxy.

The fallback's 256-dimensional action-effect features were audited
game-disjoint: ROC AUC `0.504`, AP `0.0138` versus prevalence `0.009`, and one
top-1 hit among 132 level-progress actions. This table is rejected as a
progress/action ranker.

Human replay supports an immediate-repeat behavioral signal: across 992
no-op/HUD actions, exact repeats were only `19.4%` and became effective `7.3%`
of the time; switching the exact action was effective `69.0%`. It does not
validate the current context-3 runtime key. Across 14,671 human transitions,
context 3 produced only `4` repeated-failure groups and `6` potential redundant
actions, with no mouse actions; its action rate is `0.502%` of the model
pass-0 rate. Phase guard therefore remains a model-specific post-P0
hypothesis, not a cross-source-supported policy.

Action-phase `mod 4` is a stronger diagnostic alternative: `143` model groups
and `394` potential actions versus context-3's `62` and `303`; human replay
retains `24` groups and `25` potential actions with zero conflicts. It has one
model conflict in `sk48`, where `UP` is a no-op at action step 205 and succeeds
at step 209 in the same phase. That may be a genuine cooldown/rhythm, so mod 4
is not yet a replacement key. Its paired potential-action-rate advantage over
context 3 is `+2.59pp` on the model panel with game-cluster 95% CI
`[+1.08pp,+4.25pp]` and W/T/L `12/10/3`; human replay adds `+0.08pp` with
lower bound `+0.01pp` and W/T/L `6/18/1`.

The mod-4 alternative is now packaged as a separate diagnostic paired with
`retry_guard_on`. It remains unmeasured and requires explicit approval before
any remote run. See
`research/experiments/PHASE_MOD4_DIAGNOSTIC.md`.

Recovery hints remain off. Exact-engine tests at 62 block points found no
generic hint policy above random legal-action expectation: inverse direction
`77.3%`, other direction `75.4%`, INTERACT switch `55.6%`, random `77.2%`.

The retry proxy was corrected on 2026-10-25. The legacy `+0.392` estimate
assumed every failed run could reset at 140, including runs that ended before
the checkpoint. When RESET is only charged after the first run actually
reaches 140, the score proxy is `+0.157` with a `+0.073` game-cluster lower
bound and W/L/T `14/1/10`. Threshold 170 is the lower-risk fallback
(`+0.080`, W/L/T `14/0/11`, two late-success exposures), but it gives up
roughly half of the reachable point estimate. Keep 140 for the first
controlled candidate until matched evidence says otherwise.

No conditional gate has been added. Exact replay of all 500 first-level
histories produced 131 triggerable runs and confirmed that no stagnation or
cycle gate beats unconditional retry with a positive lower bound. Stagnation
gates retained all four late-success exposures; cycle gates filtered some but
gave near-zero robust gain. See
`research/ARC3_EXACT_CONDITIONAL_RETRY_AUDIT_20261025.md`.

This minimal candidate also fixes a discovered activation mismatch in the older
stack: `ProbeConfig.from_env()` defaulted to fork=4/retry=100 when the manifest
claimed 8/140. The minimal notebook now hard-codes and statically validates
8/140.

The exact experiment design is recorded in
`research/DEV_REQUEST_MINIMAL_FORK_RETRY.md`:

1. exact memory control;
2. probe plus RESET-exposure control;
3. retry-only treatment;
4. only if retry-only is positive, run the fixed-exposure fork/retry 2x2;
5. only if a serious finalist emerges, run an eight-pass Stage 3 confirmation
   before treating it as submission-ready.

RESET exposure must remain fixed inside the fork/retry 2x2 because forced retry
requires `EXPOSE_RESET=1`; the scored memory control uses `EXPOSE_RESET=0`.

Five local matched kernels are now generated under
`kaggle_kernels/arc3_minimal_fork_retry_arms/`. The matrix validator confirms
that only the title and activation cells differ from the P0 notebook, the
activation uses direct assignments, and every arm resolves to its expected
`ProbeConfig`. No arm has been pushed or run remotely.

The four-pass `stable_screen` sample-size audit estimates a `2.4%` same-code
score-gate false-positive rate, `48.1%` power at a true `+1.0` score effect, and
`83.6%` power at `+2.0`. The `+1.0` threshold is therefore a conservative
promotion margin, not an 80%-power MDE. A near miss must not trigger
post-hoc threshold relaxation or automatic Stage 2 entry. See
`research/ARC3_MATCHED_ARM_POWER_AUDIT_20261025.md`.

Completed-level gains are supporting and safety evidence, not an alternate
promotion route. The level gate alone has a `4.6%` same-code false-positive
rate; score-or-level entry reaches `5.8%`, so the score gate remains mandatory.

### P1: Top3 cross-level control prior

Test only after the fork/retry decision, or in a separate slot. Keep it as an
ordered candidate set, never a forced action. The short-prefix replacement was
rejected because it did not improve top3 recall.

A clean minimal pair is now packaged under
`kaggle_kernels/arc3_p0_top3_arms/`. Both arms use the same patched solved
memory and P0 retry-only settings; only `ARC3_SLM_ACTION_PRIOR=0/1` differs.
The pair passes local behavior, hash, H14-parity, and prompt-budget checks.
Treatment logs an active prior only after 30 control observations. It remains
unmeasured and requires explicit remote approval.

Pass-0 adoption is sparse: 30-gate prior appears at `7/42` level starts across
`5/25` games. Where control-leading first actions exist, top3 contains the
observed action `5/6` while top1 is `0/6`. This supports a deep-level candidate
set hypothesis, not a broad or forced policy.

### P2: R100 memory compression

Keep as a clean single-variable memory experiment. It is lower-risk for
throughput/context cost but has no completion evidence. Do not treat prompt
reduction as score gain.

### P3: Phase-aware failure guard

Potentially useful for the model-specific repetition pathology, but
recovery-hint ranking already failed and human context-3 coverage is sparse.
Human replay supports the immediate-repeat signal while also supporting an
explicit override.
Four minimal matched arms are locally ready under
`kaggle_kernels/arc3_phase_guard_arms/`, crossing retry on/off with guard
on/off. Hints, immediate-repeat latch, first-action guard, and fork remain off.
The preregistered plan is
`research/experiments/plans/phase_guard_factorial_4p.json`; remote execution
still requires approval.

Wrapper-level behavior is now checked in every arm: guard-off arms pass through
to the original action guard unchanged, while guard-on arms block the first
matching failure and allow an immediate explicit reissue. Each arm passes
`25/25` readiness checks, the matrix passes `20/20`, and both base and isolated
Kaggle Python test environments pass `378/378`. This proves the local assembly
and override contract, not a complete-game score gain.

The same audit found and fixed a mouse-signature split between execution
summaries and guard entry. All display and dictionary mouse forms now map to
one canonical key. This changes the packaged arm hashes and must not be treated
as merely a documentation update.

### P4: Goal predicate verifier

Retain as a matched diagnostic for goal-synthesis behavior. High-support
transfer is currently confined to two games, so it should not displace the P0
score experiment.

## Combination rule

Do not stack fork/retry, top3, R100, phase-failure, and goal-verifier in one
first score-bearing arm. The current base already contains multiple unmeasured
frontier/epistemic layers; combining more mechanisms would make any result
uninterpretable.

## Public refresh gate

The 2026-10-25 public refresh found no new deterministic candidate. New evidence
again favors the current conservative runtime: 14 streams and stall cutoff were
negative; compaction, notes, reasoning replay, and animation access are already
present in the local lineage; lexicon views showed no visible score effect.
A recent top-score request was rate-limited, so new title-only score claims are
not accepted. Targeted checks found no public LB for the `35.35`-titled fork
and actual `27.80/0.00/0.00` scores behind the `31.54` title. See
`research/ARC3_PUBLIC_REFRESH_20261025T1038Z.md`.

## Claim boundary

No current candidate has a confirmed improvement over the scored `30.23`
result. All evidence above is local/public proxy evidence. No kernel push,
remote dev, submission, polling, or training is performed by this document.
