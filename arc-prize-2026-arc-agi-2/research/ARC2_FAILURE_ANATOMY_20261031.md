# ARC2 baseline failure anatomy

Recorded: `2026-10-31T15:05:54Z`

Scope: the exact local A+B candidate pool behind the verified Woguoat control.
This is a diagnostic of 172 public-evaluation outputs, not a hidden-score claim.

## Headline

The baseline solves 45 of 172 outputs and misses 127. The misses split into:

| Failure class | Outputs |
|---|---:|
| Truth exists in the candidate pool but selection misses it | 16 |
| Truth absent, best candidate differs by at most 0.5% pixels | 4 |
| Truth absent, best candidate differs by 0.5-2% pixels | 24 |
| Truth absent, best candidate differs by 2-5% pixels | 24 |
| Truth absent because candidate shape is wrong | 19 |
| Truth absent with a larger or unknown-distance error | 40 |
| **Total missed** | **127** |

The dominant bottleneck is therefore candidate generation, not another
selection threshold: 111/127 misses have no exact candidate anywhere in the
base pool.

## Selection misses

The 16 outputs already present in the pool are:

```text
142ca369_0  20270e3b_0  3dc255db_0   4c7dc4dd_0
4c7dc4dd_1  58490d8a_0  78332cb0_0   800d221b_0
8f215267_0  a395ee82_0  b5ca7ac4_0   b6f77b65_0
b9e38dc0_0  c7f57c3e_0  d59b0160_0   dfadab01_0
```

They require high-precision reranking or semantic repair. Previous generic
rerankers and cheap pixel majorities did not survive independent panels.

## Generation misses

Four outputs have a one-pixel-or-smaller near miss:

```text
2b83f449_0
7ed72f31_1
8e5c0c38_0
faa9f03d_0
```

These are the cleanest targets for an independent extra-view generation pass.
If extra views recover the exact grid without adding other risks, that is a
candidate-generation gain rather than a selector gain.

## Forced extra-view experiment

Pre-registered treatment:

- force a second independent augmentation batch after the base A pass;
- use the same model, train seed, LoRA seed, DFS, and B pass;
- compare base-only `.x`-excluded candidates with the full base + `.x` pool;
- keep attempt 1 fixed to the base selection.

Target panel:

```text
7ed72f31  2b83f449  8e5c0c38
3e6067c3  31f7f899  8b7bacbf
```

This panel contains the four tiny near misses plus two additional
no-exact-candidate failures. Promotion requires at least one net new output,
zero output losses, and observed `.x` candidate files.

No Kaggle API, kernel push, dev run, dataset upload, or submission is involved.

