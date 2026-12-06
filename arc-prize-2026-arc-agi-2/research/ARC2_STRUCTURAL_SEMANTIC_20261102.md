# ARC2 structural-semantic finalist

Recorded:

- UTC: `2026-11-02T14:02:00Z`
- UTC+8: `2026-11-02T22:02:00+08:00`

Status: `safe_primary_local_candidate_pending_user_dev_decision`

External authorization: `none`

## Candidate

`kaggle_kernels/candidate_arc2_evgen_structural_semantic/`

Kernel:

`intoxicatinglips/arc2-evgen-structural-semantic`

Treatments:

1. exact scored Evgen V21 A/B base;
2. structural runner-up and strict cross-pass consensus3;
3. demonstration-complete horizontal framed-object semantics;
4. Astra, exact-rule union, connector, and 2x2 code-pack experts;
5. attempt 1 remains pass-A KGMon top-1;
6. every stage is attempt-2-only and fail-open.

The candidate intentionally excludes:

- synthetic three-vote or high-quorum pixel interpolation;
- secondary dual-metric pixel hedge.

Those mechanisms remain aggressive research arms only.

## Why the aggressive candidate was demoted

The three-task actual Evgen A/B run is
`research/ARC2_EVGEN_CROSS_EXPERTS_KEY3_REPLAY_20261102.json`.

Results:

| Mechanism | Woguoat frozen pool | Actual Evgen A/B | Decision |
| --- | --- | --- | --- |
| high-quorum pixel | gained `3dc255db_0` | truth absent from both passes; synthesis not exact | reject |
| secondary dual-metric hedge | gained `4c7dc4dd_0` | hedge did not trigger | shadow only |
| horizontal semantics | gained `b5ca7ac4_0` | restored `b5ca7ac4_0` after structural A+B lost it | keep |

The aggressive package changed `4c7dc4dd_1` to another wrong grid and added no
exact output on the real Evgen panel. That is sufficient evidence to remove
synthetic pixel churn from the safest finalist.

## Frozen-pool replay

Same 120-task / 172-output / 4,548-sample surface:

| Arm | Units | Percentage | Gains vs structural |
| --- | ---: | ---: | --- |
| structural + consensus3 | `34.8333` | `29.0278` | n/a |
| + horizontal semantics | `35.8333` | `29.8611` | `b5ca7ac4_0` |
| + Astra | `36.8333` | `30.6944` | `0934a4d8_0` |
| + connector/code-pack | **`38.3333`** | **`31.9444`** | five exact outputs total |

The five new outputs are:

- `0934a4d8_0`;
- `b5ca7ac4_0`;
- `cbebaa4b_0`;
- `cbebaa4b_1`;
- `f560132c_1`.

Known losses: `0`.

Relative to the previous structural-sparse composite (`37.3333`), the safe
candidate adds `b5ca7ac4_0`, worth `+1.0` task unit / `+0.8333` percentage
points.

Paired task bootstrap versus structural:

- delta `+2.9167` percentage points;
- 95% interval `[+0.4167, +6.2500]`;
- `P(delta > 0) = 0.98255`;
- four task units gained, zero lost.

## Actual Evgen A/B transfer

- one RTX 4080 SUPER;
- Pass A `679.83 s`;
- Pass B `604.97 s`;
- total `1,284.80 s` (`21.41 min`);
- A candidate files `29`;
- B candidate files `28`;
- three tasks / four outputs;
- all task outputs present;
- attempt-1 changes `0`;
- malformed grids `0`;
- final known losses versus structural `0`.

The safe candidate solves `b5ca7ac4_0`. Ordinary pooled structural selection
solves no output on this panel because B changes the b5ca ranking; semantics
restores it. This is direct mechanism-transfer evidence.

`3dc255db_0` remains unsolved because its truth is absent from both Evgen
passes and high-quorum synthesis misses pixels. Both `4c7dc4dd` outputs also
remain unsolved on this panel.

## Independent panels

Horizontal semantics transfers with zero loss:

- public evaluation: gain `b5ca7ac4_0`;
- local TTT: gain `b5ca7ac4_0`;
- stress seeds 1/2/3: gain `tx17fafab979_0`;
- rank-fusion stress: gain `tx17fafab979_0`;
- targeted two-seed and transformed support: no change, no loss.

All eight replayed panels have zero known losses and zero attempt-1 changes.

Two additional existing local panels were replayed through the safe finalizer:

- the earlier Evgen selector/sparse A/B two-task panel remains `2/2`;
- the structural sparse smoke remains zero-loss and retains its code-pack gain;
- both panels have zero attempt-1 changes and valid output counts.

## Remaining risks

1. The horizontal expert triggers `0/240` on the provided test-shaped sample.
   Its transfer evidence is a real matched Evgen A/B run, but hidden frequency
   is uncertain.
2. Full 120-task four-L4 scheduler parity remains unverified.
3. Exact-rule union and sparse experts retain their previously documented
   risks.

Validation:

- full local regression: `267 passed`;
- candidate static validation: all checks pass;
- skill doctor: `16 PASS / 1 WARN / 0 FAIL`.

## Artifacts

- notebook `306,918` bytes;
- notebook SHA-256
  `0e6b5213098b219862dabada493d8648d1a296bb5b8c2486817d05af6ab861a8`;
- metadata SHA-256
  `735156156ae5a1bf60e9dcb428b185faadb4bd2dc4cf590edc1cefcaaab9a302`;
- manifest SHA-256
  `d58ade27af9e0e277cb541c5c243578f788af81d22ae26d108ee436fc4828a91`;
- CPU audit:
  `research/ARC2_STRUCTURAL_SEMANTIC_20261102.json`;
- actual A/B replay:
  `research/ARC2_EVGEN_CROSS_EXPERTS_KEY3_REPLAY_20261102.json`;
- existing-panel composition replay:
  `research/ARC2_EVGEN_STRUCTURAL_SEMANTIC_PANEL_REPLAYS_20261102.json`;
- static validation:
  `research/ARC2_EVGEN_STRUCTURAL_SEMANTIC_VALIDATION.json`.

## Authorization

No Kaggle kernel push, dataset upload, dev run, or scoring submission was
performed. Both dev and scoring require explicit user approval.

## Dev update

- v1 completed `COMPLETE` with valid `120` tasks / `172` outputs, attempt-1
  changes `0`, Astra gain `0934a4d8_0`, and no known loss.
- v1's horizontal semantic stage failed open because the embedded module name
  was `arc2_horizontal_motion_expert.py` while the finalizer imported
  `horizontal_motion_expert`; the stage therefore did not execute.
- The import was corrected, the safe candidate was rebuilt, and v2 was pushed.
  v2 watcher first poll is at `2026-11-02T17:04:43Z`.
- No scoring was submitted for either version.

### v2 result

v2 completed `COMPLETE`:

- Pass A `17.8 min`, Pass B `16.9 min`;
- `120` tasks / `172` outputs;
- horizontal semantic executed and promoted `b5ca7ac4_0`;
- Astra promoted `0934a4d8_0`;
- connector promoted `cbebaa4b_0/1`; code-pack promoted `f560132c_1`;
- selected seven-task panel baseline `4.0 -> 6.5` task units;
- changed-wrong outputs, attempt-1 changes, and known losses: `0`.

Receipt:
`research/ARC2_STRUCTURAL_SEMANTIC_DEV_V2_RESULT_20261103.json`.

Scoring was explicitly approved after v2 dev acceptance and submitted once:

- submission ref `57915630`;
- kernel version `2`;
- file `submission.json`;
- submission response: `0 submissions remaining today`;
- receipt:
  `research/ARC2_STRUCTURAL_SEMANTIC_SCORING_PUSH_20261103.json`.

The evaluation score remains pending and is not asserted in this document.
