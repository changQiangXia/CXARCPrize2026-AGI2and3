# ARC-AGI-3 Public High-Score Research

Snapshot:

- UTC: `2026-10-22T16:37:37Z`
- UTC+8: `2026-10-23T00:37:37+08:00`

The scan used the NVIDIA Kaggle skill to fetch the competition-scoped kernel
score list and archive the best publicly scored version of the leading
notebooks. Only public, read-only evidence was collected. No submission was
created.

The follow-up recent-kernel scan and its experiment implications are recorded
in `research/PUBLIC_RECENT_RESEARCH_20261023.md`.

## Score snapshot

| Public kernel | Best public score | Best-scored source date | Notes |
|---|---:|---|---|
| `dfranzen/arc-agi-3-milestone-2-solution` v1 | **34.30** | 2026-09-30 | Base Franzen scheduler |
| `jingshuifu/arc3-m2-solution` v1 | **33.22** | 2026-10-11 | Base code; only demo config differs |
| `tantan0327/arc3-franzen-dprime` v1 | **33.55** | 2026-10-10 | Cleaner D-prime implementation |
| `weitaoguo/affectify-arc-dfranzen-form-d1` v1 | **32.61** | 2026-10-04 | Same D-prime priority cell as our candidate |
| `heliosli/try-merging-it-you-might-get-lucky-and-win-gold` v1 | **32.60** | 2026-10-01 | Executable code cells identical to `dfranzen` |
| `dennis6886/arc3-d-prime-public-base` v2 | **32.59** | 2026-10-19 | Recent exact D-prime control; same priority cell as our candidate |
| `sujanmajhisuzan/arc-agi-3-m2-top-submission` v9 | **31.93** | 2026-10-04 | Episodic memory + tactical watchdog + priority floor |
| `leoprovorov/fable-astra-play-arc-3-handbook-harness` v1 | **31.73** | 2026-10-02 | Executable code cells identical to `dfranzen` |
| `shiiin9/affectify-arc-31-54-in-a-single-sub` | **31.54** | 2026-10 | D-prime scheduler |
| `lalalia9/arc3-franzen-v19` v1 | **31.46** | 2026-10-19 | Recent solved-level-memory-only fork |
| `yukailiu/arc-agi-3-champion-solution` v25 | **30.80** | 2026-10-13 | Same D-prime priority cell; server/input differences |
| `prvsiyan/arc-agi-3-stock-taaf-action7-shadow` v17 | **30.65** | 2026-10-08 | Input checks, timing, watchdog, Action7 shadow |
| `bang1850/arc-prize-2026-sovereign-agent` v4 | **29.08** | 2026-10-01 | Mostly base packaging; title does not identify a new algorithm |
| Our submission `57514138` | **25.78** | 2026-10-22 | Same D-prime family; low observation |

Archived sources:

- `research/public_arc3/dfranzen/v001__scriptVersionId-354090904/source.ipynb`
- `research/public_arc3/dfranzen/v003__scriptVersionId-354920985/source.ipynb`
- `research/public_arc3/jingshuifu/v001__scriptVersionId-357384371/source.ipynb`
- `research/public_arc3/heliosli/v001__scriptVersionId-354517385/source.ipynb`
- `research/public_arc3/sujanmajhisuzan/v009__scriptVersionId-355171755/source.ipynb`
- `research/public_arc3/leoprovorov/v001__scriptVersionId-354624686/source.ipynb`
- `research/public_arc3/tantan0327/v001__scriptVersionId-356927930/source.ipynb`
- `research/public_arc3/weitaoguo_form_d1/v001__scriptVersionId-355255727/source.ipynb`
- `research/public_arc3/weitaoguo_memory/v001__scriptVersionId-360714716/source.ipynb`
- `research/public_arc3/dennis6886/v002__scriptVersionId-360053805/source.ipynb`
- `research/public_arc3/lalalia9/v001__scriptVersionId-360154020/source.ipynb`
- `research/public_arc3/yukailiu/v025__scriptVersionId-357880261/source.ipynb`
- `research/public_arc3/prvsiyan/v017__scriptVersionId-356491543/source.ipynb`
- `research/public_arc3/bang1850/v004__scriptVersionId-354439061/source.ipynb`

## Code-identity findings

1. The harness patch file body is byte-identical across the archived top
   notebooks and our candidate (SHA-256 prefix `07fd859e7ce7ad8a`).
2. The executable code in `dfranzen`, `heliosli`, and `leoprovorov` is
   equivalent; only metadata/title/demo settings vary. Their best public
   scores span `31.73-34.30`.
3. `jingshuifu` differs from `dfranzen` only in the non-submission demo config.
4. Our candidate's large D-prime priority cell has the same executable hash as
   `shiiin9`, `weitaoguo/form-d1`, `dennis6886` v2, and `yukailiu` v25
   (`7e04e8042a9a`). The latter two recently scored `32.59` and `30.80`.
5. `tantan0327` uses a cleaner implementation of the same D-prime formula and
   scored `33.55`.

This means the `25.78` result is not evidence that D-prime is intrinsically
broken. The same priority cell recently produced `32.59` and `30.80`. It is
evidence that a single shared-code run has a wide outcome distribution, and
that the current candidate omitted a verified exact control and hidden-run
allocation telemetry.

## Version variance

The archived version histories show that one-run public scores are highly
unstable even for the same kernel family:

- `dfranzen`: `34.30`, `27.27`, `33.68` across versions 1-3.
- `heliosli`: `32.60`, `23.39`, `26.29`, `27.72`, `29.88`, `26.81`,
  `26.61`, `0.00` across versions 1-8.
- `sujanmajhisuzan`: best `31.93`, then later scored versions `27.24`,
  `26.92`, and `20.65`.
- `lalalia9`: `31.46`, then `26.70` on byte-identical executable code.
- `yukailiu`: best `30.80` at v25, then v26 `21.88`, v28 `20.86`,
  v31 `25.78`, and v35 `30.22`.
- `bang1850`: best `29.08`, with other scored versions from `3.13` to
  `24.61`.

The highest score shown on a notebook page is therefore not a reproducible
expectation. It is a favorable observation from a noisy run distribution.

## Recent variants worth studying

The recent-kernel scan (`kaggle kernels list --sort-by dateRun`) found many
forks rather than independent score improvements. The two recent variants
with relevant score history were:

- `dennis6886/arc3-d-prime-public-base` v2: `32.59`, with the exact same
  D-prime priority cell as our candidate.
- `lalalia9/arc3-franzen-v19` v1: `31.46` with solved-level memory only.
  v2 contains identical code cells and currently scores `26.70`.
- `yukailiu/arc-agi-3-champion-solution` v25: `30.80` with the exact same
  D-prime priority cell as our candidate; later versions moved between
  `20.86` and `30.22`.
- `weitaoguo/affectify-arc-dfranzen-form-d1` v1: `32.61`, then a v2 run with
  no public score.
- `tantan0327/arc3-franzen-dprime` v1: `33.55`, then a v2 run with no public
  score.

The very recent D-prime-plus-solved-level-memory notebook still has no public
score. Its idea remains a hypothesis, not evidence of a gain.

### Solved-level memory

`lalalia9/arc3-franzen-v19`, `weitaoguo/arc3-d-prime-plus-solved-level-memory`,
and `sujanmajhisuzan/arc-agi-3-m2-top-submission` add a cross-level memory
block. After clearing a level, they preserve:

- the level number and actions used;
- the tail of the successful action sequence;
- the model's own winning rule/reasoning;
- a compact prompt block intended to survive context trimming.

The mechanism is plausible: Franzen's rolling conversation drains at the
context boundary and can forget mechanics learned on earlier levels. The
cleanest recent memory-only implementation (`lalalia9` v1) scored `31.46`,
below the base's `34.30`; its code-identical v2 scored `26.70`. Sujan's `31.93` combines
memory with two other mechanisms, and Weitaoguo's D-prime+memory version is
unscored. Memory is therefore a strong hypothesis, not a confirmed gain.

### Spaced tactical watchdog

Sujan injects tactical audits at actions 18, 30, and 45 on a level, explicitly
telling the agent to stop repeated clicks, inspect unobserved mechanics, and
consider RESET. This targets local minima but can also waste turns or induce
premature resets.

### Level-1 priority floor

Sujan raises priority to `max(priority, 250)` for uncompleted level-1 games
until 75 actions, preserving exploration for fresh games. This is a focused
anti-starvation intervention and is more conservative than changing the whole
priority formula.

## Transferable next candidate

The next controlled experiment should use the exact `dfranzen` v1/v3 source as
the control, not an approximate D-prime copy. Candidate changes should be
admitted one at a time:

1. exact base scheduler control;
2. exact D-prime scheduler control, using the same base and config;
3. level-1 priority floor only;
4. solved-level memory only;
5. tactical watchdog only.

Do not combine the memory, watchdog, and priority changes before each has a
paired result. The daily submission limit makes one-shot combinations
especially expensive.

The D-prime control is not optional bookkeeping: `dennis6886` v2 shows that
the same priority cell can score `32.59`. The next comparison must therefore
distinguish "base versus D-prime" from "shared-code run variance" before
attributing the `25.78` observation to either.

## Evidence caveat

Public notebook scores are observations, not controlled measurements. The
archives prove code identity and score history; they do not prove that a
particular mutation caused a particular score. Hidden per-game logs are still
required for that attribution.
