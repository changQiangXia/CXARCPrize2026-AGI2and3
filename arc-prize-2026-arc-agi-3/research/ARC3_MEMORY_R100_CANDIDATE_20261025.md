# ARC3 Memory R100 Candidate

Recorded:

- UTC: `2026-10-25T07:06:01Z`
- UTC+8: `2026-10-25T15:06:01+08:00`

## Decision

Create a local, unmeasured single-variable memory candidate:

`kaggle_kernels/candidate_duck_memory_r100_fork_retry_frontier_epistemic_lean/`

It is derived from the deterministic epistemic lean candidate and changes only
the static solved-level reasoning tail:

```text
ARC3_SLM_REASONING_CHARS=100
```

Rules and winning action tails remain unchanged. Learned effect/click priors
remain disabled.

## Evidence

The memory-v3 prompt audit shows that reasoning dominates solved-level memory:

| Component | Share of component characters |
|---|---:|
| reasoning excerpt | `54.84%` |
| winning action tail | `22.75%` |
| compact rule | `22.41%` |

Static prompt simulation over 20 rendered blocks produced:

| Variant | Mean block chars | Mean reduction | Max chars |
|---|---:|---:|---:|
| original | `4,617.2` | `0.0%` | `5,522` |
| M1 action only | `924.8` | `80.0%` | `1,736` |
| M2 rule only | `1,696.1` | `63.3%` | `2,936` |
| M3 action + rule | `2,596.8` | `43.8%` | `4,356` |
| M4 on-demand static view | `2,596.8` | `43.8%` | `4,356` |
| R100 reasoning suffix | `3,022.4` | `34.5%` | `4,717` |
| R200 reasoning suffix | `3,262.8` | `29.3%` | `4,817` |

R100 is selected for the first local arm because it crosses the pre-registered
30% reduction threshold while retaining the end of the model's plan. R200 is
not selected because it misses the threshold. M3 is the stronger compression
arm, but removing reasoning entirely has no completion evidence.

The suffix is not arbitrary: sampled tails contain exact move counts,
coordinate sets, stopping conditions, and local verification plans. This does
not prove that those tails improve hidden score; it is the reason R100 is a
more conservative first test than M3.

## Verification

- candidate static validator: pass;
- no failed checks;
- all deterministic epistemic tools remain enabled;
- both learned priors remain disabled;
- notebook SHA-256:
  `b1215145fcb070336f57fc6483500e6008c355452aa9f302bf61f06b8aa4c40c`;
- base Python test suite: `266/266`;
- isolated Kaggle Python `3.12.15` test suite: `266/266`.

## Claim boundary and next comparison

This work establishes prompt reduction and integration safety only. It does not
establish a hidden-score increase over the scored `30.23` memory-v3 run.

If remote dev is later approved, the clean comparison is:

```text
lean control: ARC3_SLM_REASONING_CHARS=900
R100:         ARC3_SLM_REASONING_CHARS=100
```

Both arms must otherwise use the same notebook, model, games, passes, scheduler,
time budget, and serving stack. Promotion still requires the existing
completion-first gates: paired RHAE, completed levels, level-1 coverage, no
two-level per-game regression, and no timeout or artifact regression.

No kernel push, remote dev, submission, polling, or training is authorized or
performed by this record.
