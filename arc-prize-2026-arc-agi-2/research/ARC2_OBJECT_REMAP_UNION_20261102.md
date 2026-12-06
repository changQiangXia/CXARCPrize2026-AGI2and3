# ARC2 object-remap union and public negative evidence

Recorded:

- UTC: `2026-11-01T17:25:52Z`
- UTC+8: `2026-11-02T01:25:52+08:00`

Status: `new_local_finalist`

External authorization: `none`

## Outcome

The strongest local ARC2 candidate is now:

`kaggle_kernels/candidate_arc2_rule_skip_object_remap_union/`

It extends the verified-search union with three audited object
move/recolour programme signatures.

| Portfolio | Exact outputs | Tasks | Task-normalized floor | Wrong |
| --- | ---: | ---: | ---: | ---: |
| Previous verified-search union | `81` | `75/240` | `31.2500` | `0` |
| New object-remap union | **`82`** | **`76/240`** | **`31.6667`** | **`0`** |

The new exact output is `342dd610_0`. The programme is inferred from the
demonstrations at runtime; no task ID or stored grid is used.

During final source review, a pre-release ordering defect was found in the
verified-search precompute: `build_cache` referenced `rule_data` before its
definition, and the fail-open handler silently produced an empty cache. The
builder now inserts the search block after `rule_data` is defined, and both
builder and validator enforce `rule_data_defined_before_search`. The affected
unpublished files were moved to
`/root/arc2_artifacts/superseded_candidates/` for recoverability.

## Public source

The programme family comes from:

`bakuyilang/arc-agi-2-solver-stdlib-cpu-offline-20261025`

- upstream: `https://github.com/Zhiyilang/arcagi2`;
- licence: MIT;
- notebook SHA-256:
  `3e65e341b73b808bf58c4eaef3e251daefd43004f8625c6256b030b200460e6a`.

The public DSL search found ten unique test-shaped outputs, all exact:

`research/ARC2_STDLIB_DSL_TEST_SMOKE_20261102.json`

Full 1,000-task audit found 37 unique outputs but 2 errors. The only
combination-level false positive was the object-remap signature from
`df9fd884`; the public-rule layer otherwise agreed with existing rules or
abstained.

Training report:

- `research/ARC2_STDLIB_DSL_TRAINING_20261102.json`
- SHA-256:
  `e57c93c09b9395ed34e1838a2fd2295b2357a4b62917b610de81db4a36b1bd25`

A bounded depth-3 follow-up (`2s/task`, 8 workers) found the same ten unique
test-shaped outputs as depth 2, with the same `82/76` union. It added no
coverage:

`research/ARC2_STDLIB_DSL_DEPTH3_TEST_20261102.json`

SHA-256:
`1abc823ea6a73c94156e47891a1061e4e3af4d4e65adfe6595b38e457540a258`

A separate one-step sweep over all 44 stdlib primitives also added no
test-shaped output beyond the existing rule portfolio. The remaining rule
coverage appears to require compositions or task-family induction rather than
another isolated primitive.

Runtime prefilter test: `68/240` tasks are already fully covered by exact
rules before verified search. Searching only the remaining `172` tasks at the
same 3-second setting reproduced the same `82/76` union with wrong `0` and a
23.7-second wall time at 8 workers. This is a useful scheduler optimization,
not a score change:

`research/ARC2_VERIFIED_SEARCH_UNCOVERED_ONLY_20261102.json`

SHA-256:
`bef856745a573da06dad5fc74b0190fe6687538031e280b386cdd519d3343f46`

## Safety gate

The object-remap implementation infers a per-colour
`(row move, column move, output colour)` table from demonstrations.

Only three signatures were retained:

- `(bg=0; 1:(+1,0); 2:(+1,0))`;
- `(bg=8; 1:(0,+1); 2:(0,-2); 7:(-2,0); 9:(+2,0))`;
- `(bg=0; 8:(+1,0)->2)`.

The audited wrong signature:

- background `7`;
- colours `1,2,4,8` with larger moves;

was excluded after it failed `df9fd884`.

Every accepted mapping must still reproduce every demonstration exactly.
The use of signatures rather than task IDs keeps the mechanism programmatic
and finite.

## Full audit

Audit:

`research/ARC2_EXTENDED_RULES_AUDIT_20261102.json`

SHA-256:

`cd7cd36d8333a87b6e5a4bb73b46648927fbe3e922a7ee0134fde048132c19ca`

Test-shaped:

- `82` unique predictions;
- `82` exact;
- `76/240` tasks;
- task-normalized floor `31.6667`;
- wrong `0`.

Full training:

- `346` unique predictions;
- `346` exact;
- `328/1000` tasks;
- task-normalized floor `32.75`;
- wrong `0`.

There are no losses versus the previous union.

On the separate `120`-task public-evaluation set / `172` outputs, the
extended rule union produced zero unique predictions and therefore zero
wrong predictions. This confirms that the rule gain is specific to the
provided test-shaped distribution; the public-evaluation dev set cannot
validate it and the model path must be judged separately there.

Artifact:
`research/ARC2_EXTENDED_RULES_EVAL_AUDIT_20261102.json`

SHA-256:
`d4c1ab599fd2c85ab9a52bfe0509f78797346e38bfd3a6e5ac83b64e4b896787`

## Rejected public directions

### Demonstration-consistency / demo-swap likelihood

Sources:

- `candiceevawilliams/arc2-demonstration-consistency`;
- `candiceevawilliams/arc2-a-correct-answer-is-not-a-better-demo`;
- `candiceevawilliams/arc2-dc-indep-checker`;
- `candiceevawilliams/arc2-dc-label-control`.

Examples were run on all `172` public-evaluation outputs:

- `S1_base`: 3 wins / 12 losses, Holm `p=1.0`;
- `S1_ttt`: 2 wins / 5 losses, Holm `p=1.0`;
- independent-checker OL selection: 1 win / 5 losses;
- both self and independent likelihood score the model's real errors as more
  likely than the truth on average.

Decision: reject as a standalone reranker. The user-reported dump pseudo-
likelihood adds another model scale, so it is a reasonable future diversity
signal, but the public evidence does not support it as a safe selector.

### Cross-family second candidate

Source:

`dalezhong/decision-relevant-solver-reconfiguration`

The real-ARC v6s experiment found that the structurally distinct second
candidate never existed in the real top-8 pools. The P4 merge produced a
byte-identical submission; no real gain.

Decision: reject as a score lever for the current candidate lineage.

### 44-primitive symbolic synthesizer v2

Source:

`vigneshalugunulla/arc-prize-2026-symbolic-synthesizer-v2`

Test-shaped audit:

- exact grid appeared among the two attempts for `24` outputs;
- only `8` had an exact-program description;
- after requiring a unique combined rule output, `0` outputs survived.

Report:

- `research/ARC2_SYMBOLIC_V2_TEST_20261102.json`
- SHA-256:
  `8d2d1e374d0a0bcf3f4ecaa836bd357b9240178401524a158d90f74692735d32`

Decision: reject. Its approximate transduction fallback has insufficient
precision.

### Object-level D4 plus translation/recolour

I extended the rigid object-remap family to eight D4 orientations, arbitrary
translation and recolouring, capped at seven components per demonstration
pair and evaluated in parallel.

Result:

- one unique object-D4 hit on test-shaped inputs;
- it overlapped the existing `25ff71a9` rules;
- zero net-new exact outputs after combining the existing object-remap bank;
- no wrong unique output.

Report:

`research/ARC2_OBJECT_D4_TEST_20261102.json`

SHA-256:
`220a375cb346a3128145d6f2f01a78acf3cdd923ea8687aa68a53b424bc03a7b`

Decision: kill. The family adds no coverage and was not integrated.

## Candidate artifacts

Notebook:

`kaggle_kernels/candidate_arc2_rule_skip_object_remap_union/candidate_arc2_rule_skip_object_remap_union.ipynb`

- SHA-256:
  `d1e63504b050ea9d65e94c7a133a8435ce1453fa059493c1a0f920bd7f63db59`;
- size: `996,440` bytes;
- remaining margin below 1 MB: `3,560` bytes.

Metadata SHA-256:

`109001c436d2b945d266fc2ed233a214db4661a13a4312e11abe7bd2044dc79d`

Manifest SHA-256:

`4fe42615df9345d3a72e837d371cd577dcb58e37203843ff0756494d48cf33d3`

The two extended modules are zlib-compressed in the notebook to fit the
1 MB source limit. Their full local source files and hashes are recorded in
the candidate manifest.

Static validation passes. Full regression with the `kaggle` conda
environment:

`204 passed`

The final notebook's precompute cell was also executed end-to-end locally.
It materialized all modules, ran the real verified search, bound the cache
path explicitly, wrote the submission/checkpoint files, and produced
`76` fully covered tasks / `82` exact outputs with wrong `0`.

The exact-rule prefilter skipped search for `67` tasks. Search ran on the
remaining `173` tasks and yielded `9` allowlisted search outputs; the final
union adds the 72 base-rule and one object-remap outputs.

Runtime smoke:

- `research/ARC2_RULE_SKIP_RUNTIME_SMOKE_20261102.json`
- SHA-256:
  `346fc86351b39414925e0c35f269a523f93680e226475fc3c2a59f445267fe63`

The programme bank is deliberately finite. A new hidden task whose inferred
signature is not in the audited set abstains, so the mechanism does not make
an uncontrolled extrapolation. The remaining limitation is that the bank was
selected from public data and cannot prove hidden-task transfer.

## Next actions

1. Preserve this as the new rule-only control.
2. Do not spend a dev slot unless the model-side path also clears a
   nonregression gate.
3. Focus next on model candidate diversity or a verifier demonstrably
   independent of the generator, not on likelihood-only demo-swap.
4. No push, dev, scoring, or upload without explicit approval.
