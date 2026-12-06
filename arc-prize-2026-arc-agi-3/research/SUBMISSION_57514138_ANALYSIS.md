# ARC-AGI-3 Submission 57514138 Analysis

## Submission receipt

- Competition: `arc-prize-2026-arc-agi-3`
- Submission ref: `57514138`
- File: `submission.parquet`
- Submitted: `2026-10-22 06:54:02 UTC`
- Description: `v9 g50t boundary revalidation`
- Status: `SubmissionStatus.COMPLETE`
- Public score: `25.78`
- Kernel version: `9`, notebook SHA-256
  `15baefcc1fb68a6460789b8fe7e5e7817a890c279b582ab7504348c499c8b684`

The submission is a real completed code-competition entry, not the short dev
score and not the single-game `g50t` result. The CLI reported no simulation
episodes for this submission, and the recoverable v9 kernel log describes the
non-competition `g50t` dev run (`TRUE_SUBMISSION=False`). Consequently, the
hidden per-game action/score logs cannot be recovered from the checked CLI
surface.

## 2026-10-24 identity resolution

The later exact-source audit closed the main baseline-identity gap:

- Franzen v1 is archived as
  `research/public_arc3/dfranzen/v001__scriptVersionId-354090904/source.ipynb`
  with metadata score `34.30`;
- its harness patch SHA-256 is
  `07fd859e7ce7ad8ac8a2f8f726d862660c1be1abc97560a63b5985703ddf7f4f`;
- the D-prime candidate, `prvsiyan` v17 (`30.65`), and every other archived
  Franzen-family copy use that same patch hash;
- the MIT TAAF source bundle matches all 73 pinned files;
- `prvsiyan` v16 and v17 were nominally the same recipe and scored `27.83` and
  `30.65`.

Therefore the base and patch identity are no longer unknown. `25.78` remains
below the selected exact-source sample (`29.08-34.30`), but the remaining
question is the contribution of run variance, hidden-set transfer, and the
D-prime scheduler, not whether the candidate was built from an unrelated
notebook. See `PRVSIYAN_ACTION7_SHADOW_AUDIT_20261024.md`.

The later memory-only refinement `57567132` scored `30.23` on 2026-10-24.
That is `+4.45` over this D-prime run and is consistent with the hypothesis
that the D-prime scheduler removed a useful fresh-game allocation property.
The memory candidate still changed more than one factor, so this is supporting
evidence rather than a controlled causal estimate. See
`SUBMISSION_57567132_ANALYSIS.md`.

## What is supported by evidence

1. **This is below the claimed original full-run level.** A user-reported
   original score of roughly `34+` differs by about `8.2` points. That is
   material and should not be dismissed as a tiny leaderboard fluctuation.
   The exact public base is now archived: `dfranzen` v1 scored **34.30** and
   uses the same harness patch hash as the candidate. `shiiin9` D-prime scored
   `31.54`; an identical D-prime implementation (`weitaoguo/form-d1`) reached
   `32.61`, and `tantan0327` reached `33.55`. Baseline identity is therefore
   confirmed, but the D-prime scheduler remains a behavioral difference from
   the base draw.
2. **The model and weights were not replaced.** The candidate keeps the fixed
   Qwen/FlashNext inference stack and the public harness model path.
3. **The main candidate-side behavioral change is the D-prime scheduler.** It
   replaces the priority formula and the v9 log confirms
   `#OURS_FRESH replaced=1`; unstarted games no longer unconditionally jump the
   queue. This is an allocation-policy change, not a model-capability gain.
4. **The local scheduler proxy did not establish a positive D-prime delta.**
   The local `v7` scheduler simulation was essentially neutral versus FIFO on
   the fixed panel. The v8 15-game dev produced mean RHAE `8.342` but used a
   1200-second slice and is not a full-score estimate. The v9 rerun only
   established that `g50t` can produce actions beyond the shorter boundary.
5. **The public D-prime headline is a single observation.** The public
   notebook reports `31.54` once; the surrounding Franzen lineage has observed
   `27.62-31.47`. The `25.78` result is below that observed band, so it is
   either a bad full-run draw, a hidden-set transfer failure, or a scheduler
   allocation regression (or some combination).

   Public version history also shows the noise floor is much larger than a
   single score comparison: the same `dfranzen` kernel produced `34.30`,
   `27.27`, and `33.68`; `heliosli` produced scores from `32.60` down to
   `0.00` across versions; `sujanmajhisuzan` later scored `27.24`, `26.92`,
   and `20.65` after its `31.93` best. A single `25.78` cannot identify a
   unique code cause.

6. **The candidate's full-run logs are unavailable.** The v9 log obtained
   through the kernel CLI is a `TRUE_SUBMISSION=False` `g50t` run. The
   submission list has no downloadable simulation episodes. We can inspect the
   submitted code and configuration, but not claim which hidden games were
   starved or truncated.

## Ranked hypotheses

### Round 1: Code identity check

The local source comparison changes the diagnosis:

- The `harness-changes.patch` file body hashes identically in the candidate,
  `shiiin9`, and `dfranzen` source notebooks:
  `07fd859e7ce7ad8a...`.
- The D-prime priority cell also hashes identically in the candidate and
  `shiiin9`: `7e04e8042a9a...`.
- The only active-looking differences in the candidate launcher are:
  `ARC3_SERVER_STARTUP_TIMEOUT_S` (3300 seconds instead of 720 seconds),
  an added stagnation patch whose three intervention flags are explicitly
  `0`, and `ARC3_DIAG_CONCURRENCY=0` for a real submission.

Therefore, **v9 is essentially the public `shiiin9` D-prime notebook built on
the exact Franzen v1 harness patch**, not a new base implementation. The
repository now contains the exact 34.30 source and its matching patch. The
remaining failure attribution is run variance/hidden transfer versus the
D-prime scheduler.

The D-prime scheduler does still carry the previously identified risk:
fresh-first queueing is removed, so hidden games may be starved. But because
that behavior is also present in the public D-prime source, the `25.78` result
is evidence about the D-prime family, not evidence of a candidate-specific
scheduler mutation.

### Round 2: Score and scheduler interpretation

The public D-prime headline is `31.54`; the candidate scored `25.78`, a
`-5.76` difference from that headline. The surrounding Franzen observations
are `27.62-31.47`, so `25.78` is also below that observed band. The notebook
page score is a best-of-version/public-score display and does not establish a
stable expected value.

This leaves two materially different possibilities:

1. **Wrong baseline identity:** the user's `34+` and the local
   `31.54`/`31.47` source are different notebooks or versions. This must be
   resolved before calling the result a regression.
2. **Same-family variance/hidden-set transfer:** if the user's `34+` is the
   same exact code and run conditions, the `25.78` result is a real low draw
   or a hidden-scheduler failure. The local short `g50t` dev cannot distinguish
   these.

### Round 3: Runtime and observability limits

The submission is `COMPLETE`, so there is no evidence of a failed upload,
placeholder submission, or scoring rejection. The CLI returns no simulation
episodes for this code competition, and the available v9 kernel log is the
`TRUE_SUBMISSION=False` single-game `g50t` run. It cannot reveal hidden-game
start times, slot starvation, per-game levels, or late-run truncation.

A lower score by itself is weak evidence for a code bug. The correct next
diagnostic is not another blind submission; it is a controlled comparison
between the exact `34+` source and this `shiiin9` D-prime source under the same
model, runtime, game panel, and seeds, with per-game allocation telemetry.

### H1 (superseded): baseline identity

This hypothesis is resolved. The 34.30 source is `dfranzen` v1 and its patch is
byte-identical to the candidate base. The candidate differs through the
D-prime priority cell and later wrapper changes, not through an unknown base.

### H2: Fresh-first removal caused hidden-game starvation (high)

With many hidden games and a small number of active model slots, D-prime prices
unstarted games by a learned priority instead of placing all fresh games ahead
of running games. A fresh game with an apparently low priority can be delayed
for almost the entire run, receiving few actions or no opportunity to reveal
its mechanics. The visible v9 log confirms that the fresh-first queue was
replaced. This mechanism is consistent with a large drop concentrated in
unseen/low-information games and was not testable in the one-game `g50t` dev.

Required evidence: hidden per-game start time, allocated actions/tokens, and
score. If unavailable, reproduce D-prime versus restored fresh-first on a
fixed 25/110-game panel with the same model and runtime.

### H3: One-run variance and hidden-set mismatch (high)

The model is stochastic, the hidden game distribution is fixed but broad, and
the public notebook’s high score is a best-of-version display rather than an
expected value. A `25.78` draw can occur even when the same code has previously
scored in the low 30s, but it is still below the observed `27.62+` range and
therefore needs investigation rather than automatic acceptance.

### H4: Runtime truncation or late-game loss (medium)

The visible v9 log has a request timeout at the boundary and a `gave_up` state
for the only `g50t` game. The competition rerun may have had analogous
late-game truncation, context trimming, or unfilled slots. We cannot prove it
from the current CLI output because the hidden run's full logs are not
available.

### H5: No-op/stale/UNDO guards or prompt changes (low-medium)

The active configuration includes `ARC3_BATCH_NOOP_BLOCK=1`,
`ARC3_STALE_STATE_BLOCK=1`, `EXPOSE_UNDO=on`, and level-2 guards. These can
change action selection, but the public shiiin9 source exposes the same
UNDO/guard wiring, so they are less likely than the scheduler change to explain
a 8-point regression. They remain a secondary ablation target.

### H6: Wrong version or infrastructure failure (low)

The receipt is `COMPLETE`, the submitted version is known, and the notebook
hash matches v9. There is no evidence of a failed submission or a placeholder
output. This does not prove the hidden rerun had no infrastructure issue,
because its full logs are unavailable.

## Decision

Do not submit another ARC3 entry just to sample variance. The exact Franzen
base and patch are already frozen. The next controlled diagnostic is
**D-prime versus restored fresh-first/FIFO scheduling** with the same model,
runtime, game panel, seeds, scoring pipeline, and wrapper. In parallel, test
the lower-risk upscale-4 branch and use the Skyfall panel for interface/OOD
rejection. If a full hidden run is the only way to obtain a comparison, do not
spend the daily slot until the experiment has a predeclared pass/fail criterion
and explicit user approval.

## References

- [DEV_RUN_v9.md](DEV_RUN_v9.md)
- [DEV_RUN_v8.md](DEV_RUN_v8.md)
- [IMPROVEMENT_PLAN.md](IMPROVEMENT_PLAN.md)
- [SCHEDULER_SIM_V7.md](SCHEDULER_SIM_V7.md)
- Submission receipt obtained from:
  `kaggle competitions submissions arc-prize-2026-arc-agi-3 --csv`
