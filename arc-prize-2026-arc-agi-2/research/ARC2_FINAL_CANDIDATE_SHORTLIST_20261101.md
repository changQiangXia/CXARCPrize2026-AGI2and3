# ARC2 finalist shortlist

Recorded: `2026-11-01T23:41:00+08:00`

Status: `local_only_waiting_for_user_approved_dev`

## Update: 2026-11-02 02:23 +08:00

Primary local finalist:

`kaggle_kernels/candidate_arc2_koushik_aggressive_object_union_skip/`

Kernel:

`intoxicatinglips/arc2-koushik-astra-object-union-skip`

It moves the rule/search precompute ahead of the model starter and removes
fully covered tasks from the GPU queue:

- 76/240 test-shaped tasks skipped;
- 82 exact rule-covered outputs;
- 173 tasks searched, 9 verified entries;
- `attempt_1` remains frozen;
- only `attempt_2` may change;
- notebook SHA-256:
  `98ae73539edd31367215d005e0b90501837bba8d62223a60b0149d9a8957345f`;
- notebook size: `922,935` bytes;
- static validation and actual precompute runtime smoke passed.
- full regression: `204 passed`.

Public-evaluation smoke: 120 tasks searched, 0 verified cache entries and
0 skipped tasks, so the dev path is model-equivalent to the Koushik parent.

The non-skip Koushik object union is retained as the control, while the
triple-pass object union remains the high-variance challenger. Details:
`research/ARC2_KOUSHIK_OBJECT_UNION_SKIP_20261102.md`.

Deterministic CPU fallback:

`kaggle_kernels/candidate_arc2_rule_only_object_union/`

- no model weights and no GPU;
- 82 exact rule-covered outputs / 76 tasks;
- real runtime smoke: 240 tasks, 259 outputs, 173 searched tasks,
  9 verified entries, zero schema errors;
- notebook SHA-256:
  `623df6a7f86906e71c8cb4ff2958123023f5263a19e7a2347e3d1249356d904c`;
- notebook size: `843,906` bytes.

This is the hedge against model/runtime failure:
`research/ARC2_RULE_ONLY_OBJECT_UNION_20261102.md`.

## Update: 2026-11-02 02:20 +08:00

Preferred lower-risk local finalist:

`kaggle_kernels/candidate_arc2_koushik_aggressive_object_union/`

Kernel:

`intoxicatinglips/arc2-koushik-astra-object-union`

It preserves the known Koushik/Astra/structural V23 model path and adds the
same exact-rule + object-remap + verified-search union used by the triple-pass
candidate:

- `82` unique exact test-shaped outputs / `76` tasks;
- floor `31.6667`;
- search prefilter: 67 tasks removed, 173 searched, 9 verified entries;
- `attempt_1` frozen; only `attempt_2` may change;
- notebook SHA-256:
  `94f2ead93646bea9bedf179fbe187a342ce39f9d9ae43c28baaa31622f903620`;
- notebook size: `920,742` bytes;
- static validation passed, precompute runtime smoke passed, and full
  regression is `204 passed`.

The triple-pass object union remains the higher-variance challenger.
Details: `research/ARC2_KOUSHIK_OBJECT_UNION_20261102.md`.

## Update: 2026-11-02 01:25 +08:00

New rule-only control:

`kaggle_kernels/candidate_arc2_rule_skip_object_remap_union/`

Kernel:

`intoxicatinglips/arc2-rule-skip-object-remap-union`

This supersedes the verified-search union for rule coverage:

- `82` unique exact test-shaped outputs;
- `76/240` fully covered tasks;
- task-normalized rule floor `31.6667`;
- full 1,000-task audit: `346` exact outputs, `328` tasks, wrong `0`;
- net `+1` exact output over the previous union;
- notebook SHA-256:
  `d1e63504b050ea9d65e94c7a133a8435ce1453fa059493c1a0f920bd7f63db59`;
- notebook size: `996,440` bytes;
- static validation passed and full regression is `201 passed`.

The pre-release `rule_data` ordering defect was fixed and the corrected
notebook passes a new data-dependency gate. Old unpublished files are under
`/root/arc2_artifacts/superseded_candidates/`.

The final precompute cell also passed a real local end-to-end smoke with
`9` verified-search entries, `76/240` skip tasks, `82` exact outputs and
wrong `0`.

Public evidence reviewed in the same pass also rejects demonstration-
consistency likelihood reranking (3 wins / 12 losses for the base model),
cross-family P4 selection (identity on real ARC) and the 44-primitive
symbolic synthesizer fallback (zero unique combined gains). Details:

`research/ARC2_OBJECT_REMAP_UNION_20261102.md`

## Update: 2026-11-02 01:10 +08:00

The rule-skip item below is superseded locally by:

`kaggle_kernels/candidate_arc2_rule_skip_frozen_union/`

Kernel:

`intoxicatinglips/arc2-rule-skip-verified-search-union`

This version adds the allowlisted MIT-0 public CPU verified-search generator:

- `81` unique exact test-shaped outputs, up from `72`;
- `75/240` fully covered tasks, up from `67`;
- task-normalized rule floor `31.25`, up from `27.9167`;
- `+8` covered tasks and `+9` exact outputs;
- `0` wrong raw-union predictions after the 46-program safety allowlist;
- notebook SHA-256:
  `5fca4a824c7fa2ae611598878a490ead1ec6d621543023421d0484216d75f7e7`;
- notebook size: `992,384` bytes;
- static validation passed and full regression is `199 passed`;
- no push, dev, scoring, or upload performed.

The most defensible next local action is to preserve this as the new top
control and compare its runtime cost and search receipt against the previous
rule-skip candidate. External execution still requires explicit approval.

## Recommended dev pair

### 1. Rule-skip frozen primary exact-plus

Path:

`kaggle_kernels/candidate_arc2_rule_skip_frozen_plus/`

- kernel:
  `intoxicatinglips/arc2-rule-skip-frozen-primary-exact-plus`;
- notebook SHA-256:
  `19c2d94fafa4410d8087f68d1a8711c9015b5adf05badc58760a87a5403da74c`;
- base: triple-pass frozen-primary exact-plus;
- computes unique exact-rule coverage before Pass A;
- skips 67 test-shaped tasks / 72 outputs for which every output is covered;
- releases about 28% of task TTT slots for the remaining tasks;
- model-processed tasks still use a frozen primary attempt 1;
- rule-only test-shaped floor remains `27.9167`;
- notebook size: `939,345` bytes.

Why first:

- preserves the exact-rule gain while increasing effective GPU budget;
- test-shaped A pass solved `20/21`; aggressive rules completed `21/21`;
- on the independent 16-task panel, A/B pooling added no gain but no loss;
  the exact-rule layer supplied the sole new output;
- all 16/21 test-shaped A-panel outputs are in the rule-skip set, so their
  exactness does not depend on TTT;
- model diversity is redirected to tasks rules cannot cover.

## Reference control (not in the dev pair): triple-pass frozen primary exact-plus

Path:

`kaggle_kernels/candidate_arc2_triple_pass_frozen_plus/`

- kernel:
  `intoxicatinglips/arc2-triple-pass-frozen-primary-exact-plus`;
- notebook SHA-256:
  `6a54343e2c45e05c38e09d10838b0074d84138bdffcd121de2dbb0efe1c38b05`;
- base: public half-cost A/B/C NVARC source whose title claims `35.9 LB`;
- `attempt_1`: frozen pass-A top 1;
- `attempt_2`: best distinct A/B/C pooled candidate;
- then unique MIT-0 exact rule may replace `attempt_2`;
- exact-rule coverage:
  - training `317` activated outputs including the supplement, all exact;
  - test-shaped `72` unique exact outputs;
  - rule-only test-shaped task-normalized floor `27.9167`;
- notebook size: `934,478` bytes.

Reference/control:

- highest public source score;
- direct half-cost A/B pilot improved `1.8333 -> 3.3333` with zero losses;
- test-shaped A pass solved `20/21` rule-active outputs;
- aggressive rules converted the remaining output to `21/21`;
- `attempt_1` is frozen and all overlays fail open.

### 2. Koushik aggressive exact-plus

Path:

`kaggle_kernels/candidate_arc2_koushik_aggressive_plus/`

- kernel:
  `intoxicatinglips/arc2-koushik-astra-aggressive-exact-plus`;
- notebook SHA-256:
  `660b75ba3d0a59deca3bc4dbe436e68901569f76ae369b8323ae8e897e0b5c45`;
- base: exact `33.89` public lineage;
- D4 Astra and structural V23 are retained;
- unique exact rule replaces `attempt_2`;
- same 72-output test-shaped rule coverage;
- notebook size: `858,676` bytes.

Why second:

- lower runtime and fewer moving parts than the triple-pass candidate;
- exact `33.89` control is already known on the leaderboard;
- structural experts have a full-public `45 -> 47` output gain with zero
  losses;
- exact rules provide the same test-shaped 72-output coverage.

## Shared safety

- `attempt_1` byte-frozen;
- only `attempt_2` may change;
- exact rules require one unique output across all firing rules;
- rule overlays fail open;
- no task ID or stored answer lookup at inference;
- internet disabled and packages private;
- all static validators pass;
- full regression: `195 passed`.

## Not authorized

No kernel push, remote dev, scoring submission, or dataset upload has been
performed.  The next external step requires explicit user approval.
