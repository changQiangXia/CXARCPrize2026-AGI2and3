# ARC-AGI-3 Routing, Lookup, and Retrieval Plan

Recorded:

- UTC: `2026-10-25T03:50:52Z`
- UTC+8: `2026-10-25T11:50:52+08:00`

Scope: deterministic and learned routing, table/dictionary lookup, state-action
caching, candidate generation, approximate retrieval, and fallback design for
the local ARC-AGI-3 candidate. This is a design and evidence record. It does not
authorize training, a remote dev run, a kernel push, or a competition
submission.

## Core decision

ARC-AGI-3 should use a hierarchical retrieval system:

```text
exact observable evidence
  -> generalized relation evidence
  -> scene/operator route
  -> approximate retrieval
  -> lightweight reranker
  -> default heuristic/model fallback
```

The primary rule is:

> First make the candidate set good and small; only then spend ML/model capacity
> ranking it.

This is more appropriate than asking one global neural router to classify every
hidden scene from a small public-game dataset.

## Skill evidence

The following cases were inspected through the Kaggle score-climb case cards,
deep case books, technique map, and cross-case material.

| Skill case | Transferable mechanism | Evidence |
|---|---|---|
| `playground-series-s3e15` | 5th entered the top five with exact rule mappings plus nearest-neighbor fallback rather than a generic imputer | High, reproducible rule table |
| `playground-series-s3e14` | Exact feature-to-target mappings were used for direct correction, but high-risk mappings were tied to explicit risk tiers | High, large community validation |
| `otto-recommender-system` | Candidate generation dominated score; reranking only added a small increment; 3 to 20 co-occurrence tables moved recall materially | High, multiple teams |
| `learning-equality-curriculum-recommendations` | Recall first, then rerank; hard negatives, candidate quality, and dynamic margins mattered more than one universal model | High |
| `image-matching-challenge-2024` | Scene-specific routing: transparent-object scenes used a separate geometric pipeline and improved private score from `0.149` to `0.197` in one ablation | High |
| `benetech-making-graphs-accessible` | Chart-type classifier plus type-specific detection/sequence pipelines outperformed one generic route | High |
| `cafa-5-protein-function-prediction` | Multiple retrieval/rule/model components generated candidates and learning-to-rank fused them | High |
| `cafa-6-protein-function-prediction` | Componentized retrieval plus ranking remained competitive across competition generations | High |
| Lux AI MCTS/engine work | Transition-node hash tables supported repeated state search | Medium-high |
| `kore-2022` | Rule-based agent explicitly used routing/cache components; path and board-ledger caching were practical infrastructure | Medium-high |
| `santa-2024` | A score dictionary cached expensive objective evaluations in local search | Medium-high |
| Image matching caches | Expensive keypoint features were cached by orientation/input view and reused | High for source case |
| `playground-series-s3e18` | Different target families favored different model families, supporting conditional route selection | High |

These are structural analogies, not ARC-AGI-3 score evidence.

## Local state-action consistency audit

The exact lookup table cannot be treated as permanent truth.

A read-only audit over the 25 public p0 event streams measured repeated exact
visible-state/action pairs within each game:

- `498` last-occurrence repeat comparisons;
- effect-class consistency was about `54.2%`;
- `357` repeats followed a prior no-op;
- only about `41.5%` of those prior-no-op repeats remained no-op.

Reason: the visible state omits hidden temporal phase, timers, or history that
can change transition semantics.

Immediate sequences are more reliable than long-lived equality:

- after a no-op, repeating the same action led to a gameplay change only
  `95/354` times;
- after a no-op, changing the action led to gameplay change `116/160` times;
- after a border-only change, repeating the same action led to gameplay change
  `2/312` times;
- after a border-only change, changing the action led to gameplay change
  `176/372` times.

Therefore:

- an immediate same-action embargo after an unproductive effect is a viable
  hypothesis;
- a long-lived exact-state blacklist is not viable;
- exact lookup must return support, freshness, ambiguity, and confidence;
- temporal/HUD phase must participate in keys or invalidation.

## Five table families

Use several small tables instead of one giant composite key.

### 1. Exact facts and state-action effects

```text
key = (
    level,
    gameplay_state_hash,
    temporal_phase,
    action_signature,
)
```

Value:

```text
effect distribution
changed bbox summary
object motions
gameplay progress
observation count
conflict count
last seen action
```

Use:

- as a high-priority prior;
- to identify repeated known no-op/HUD action keys;
- to prefer previously effective actions;
- to flag inconsistent keys rather than force a class.

This is a dynamic per-game table and should survive context trimming when safe.

### 2. Generalized relation table

Key examples:

```text
(candidate object color/shape/area bucket,
 relative dx/dy bucket,
 action type,
 recent effect pattern)
```

Possible value:

```text
probability of noop / HUD / local change / global change / level-up
support count
confidence interval
```

Use this after exact lookup misses. It supports cross-state and potentially
cross-game transfer.

### 3. Scene/operator route table

Suggested observable key:

```text
(
  phase,                       # bootstrap/explore/exploit/recover/finalize
  modality,                    # control/click/mixed
  interact_available,
  change_scope,                # local/global/HUD/mixed
  object_density_bucket,
  novelty_bucket,
  noop_streak_bucket,
  budget_bucket,
)
```

Value:

```text
primary route
optional top-2 route weights
minimum support before activation
fallback route
```

Routes may select:

- object-relative control attention;
- component-click pointer scoring;
- temporal effect attention;
- global transformation route;
- recovery/probe route;
- conservative default.

Do not include game ID, source filename, hidden state, or absolute public
coordinates.

### 4. Object and memory inverted indexes

Examples:

```text
BY_SHAPE[shape_hash]                  -> object/memory IDs
BY_COLOR[color]                       -> object/memory IDs
BY_SIGNATURE[(color, shape_hash)]     -> object/memory IDs
BY_ACTION[action_type]                -> transition IDs
BY_EFFECT[effect_class]               -> transition IDs
BY_SOURCE_ACTION[action_type]         -> transition IDs
```

Use:

- retrieve candidate click targets;
- fetch relevant verified memory;
- find similar component/action outcomes;
- avoid scanning the full history or injecting all memory.

Query result should be bounded to a small top-k and intersected with
level/gameplay applicability flags.

### 5. Transposition and score caches

```text
TRANSITIONS[(state_hash, action)] -> observed effect
SCORES[local_plan_signature]      -> cached utility/value
FEATURES[(state_hash, view_id)]   -> precomputed encoding
```

Use:

- avoid recomputing expensive state features;
- reuse effect observations in candidate search;
- cache repeated local plan/value estimates;
- preserve cached values across model turns or context trims.

Caches must be bounded and invalidated on state, level, HUD phase, or model
version changes.

## Hierarchical key backoff

Use specific-to-coarse lookup rather than one exact key:

```text
K4 = (gameplay_hash, temporal_phase, action_signature)
K3 = (object_graph_hash, action_signature)
K2 = (object_signature, relative_position_bucket, action_signature)
K1 = (modality, change_scope, novelty_bucket, action_type, phase)
K0 = (modality, action_type)
```

Lookup order:

```python
for key in exact_to_coarse_keys(context):
    entry = table.get(key)
    if entry is not None and entry.supported(threshold):
        return entry
return default_route_or_prior
```

Requirements:

- high-specificity entries require minimum support;
- ambiguous/conflicted entries at any level may back off;
- low-specificity entries can only generate candidates or set weak priors;
- no layer may silently override live safety masks.

## Candidate generation before reranking

The ARC3 equivalent of retrieval candidate generation is:

- currently legal controls;
- click candidates from compact components;
- stable continuation from recent effects;
- untried controls;
- inferred inverse direction when evidence supports it;
- nearest/unique same-shape click successor;
- explicit `continue`, `probe`, `replan`, and `abstain` candidates.

The table stack should produce `2-5` candidates. Only those candidates go to a
small Logistic/LightGBM/attention reranker.

Good candidate recall is more important than a better ranker over a weak
candidate set, following the OTTO structural lesson.

## Learned table router

Use a shallow decision tree or small tree ensemble first:

- train on game-disjoint folds;
- features are observable scene/effect summaries;
- each leaf maps to a route distribution;
- compile leaves to a flat tuple-key dictionary;
- runtime performs no neural forward pass.

Compare:

1. deterministic route table;
2. shallow decision-tree compiled table;
3. GBDT router;
4. neural attention router.

If the compiled tree is not worse on complete-game outcome, retain the faster
and more auditable table router.

## Route confidence and abstention

Each route entry should expose:

- support count;
- route probability or prediction interval;
- conflict rate;
- recency;
- fallback route.

Use confidence for:

- top-1 versus top-2 routing;
- whether to veto a known no-op;
- whether to rerank or keep the heuristic first choice;
- whether to request a fresh observation.

Do not route on a singleton table entry. Use fallback or weak priors until the
entry has enough support.

## Update and invalidation rules

After each action:

- update exact and generalized effect counts;
- update route performance counts;
- update support/recency metadata;
- cache precomputed features;
- mark contradictions.

Invalidate or shrink:

- level-specific object/coordinate caches on level transition;
- temporal keys on HUD phase change;
- route cache after contradictory evidence;
- score cache after model/version change;
- low-confidence entries after TTL;
- stale memory entries after a new level or reset.

Keep:

- verified generic game rules;
- action-signature semantics that remain valid within the same game;
- route table version and hashes for reproducibility.

## Data structures

Initial implementation:

```text
dict[tuple[int, ...], RouteEntry]
dict[bytes, EffectEntry]
dict[tuple, list[int]]
OrderedDict or bounded LRU
```

Guidelines:

- static route tables load from versioned JSON or Parquet at notebook startup;
- use stable BLAKE2 digests or packed integer keys, not salted Python `hash()`
  for persistent keys;
- keep the key plus a compact secondary fingerprint for critical vetoes;
- bound every dynamic table;
- keep controller tables outside the ephemeral model Python sandbox so context
  trimming and tool calls cannot erase them;
- account for table memory and lookup latency in runtime telemetry.

For much larger state sets, consider sorted integer arrays plus binary search,
SQLite, MinHash/LSH, or a vector index. None of these should be added before
dictionary and inverted-index hit rates are measured.

## Safety conditions

- a table hit is evidence, not truth;
- never permanently blacklist an action from one observation;
- never use absolute coordinate/game ID as a cross-game route key;
- a broad key can rank candidates but cannot perform a high-impact veto;
- route results must pass current action legality and timeout masks;
- a stale score/cache entry must be invalidated after contradiction;
- all table updates must be observable in status artifacts;
- table hash and schema must be pinned in the candidate manifest.

## Proposed architecture

```text
current observation + recent action-effect history
  -> build full/gameplay/object hashes
  -> exact facts / effect lookup
  -> relation backoff
  -> scene route table
  -> candidate generation through inverted indexes
  -> small reranker on 2-5 candidates
  -> existing heuristic fallback
  -> action commit and cache update
```

The router controls candidate generation and module selection. It does not
replace the scored model and does not bypass action-cost accounting.

## Experiment sequence

1. Exact effect dictionary as a soft prior only.
2. Immediate same-action embargo after no-op/HUD-only.
3. Object inverted index and bounded memory top-k retrieval.
4. Deterministic control/click/mixed scene table.
5. Decision-tree compiled route table.
6. Exact-to-coarse backoff router.
7. Cached transition/score tables around candidate search.
8. Neural/attention router only if table routing saturates.

Metrics:

- exact lookup hit rate;
- generalized lookup hit rate;
- false-veto rate;
- top-k candidate recall;
- route accuracy and route regret;
- no-op/HUD-only actions per level;
- completed levels and full-game RHAE;
- per-game win/loss/tie;
- CPU table lookup latency and memory footprint.

Promotion requires game-held-out completion/RHAE gain, not only table hit rate or
top-1 action accuracy. A route that improves candidate recall but not full-game
outcome is not a score improvement.

## Current state

No routing table has been integrated into the production candidate. No training,
remote dev, kernel push, or submission has been started from this plan.

The first implementation should be the exact effect table as a confidence-aware
prior, followed by object inverted indexing and a deterministic scene route
table. The persistent state-action table must remain bounded and reversible.
