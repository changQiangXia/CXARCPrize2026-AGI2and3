# ARC3 Top3 Action-Prior Epistemic Lean

This private candidate changes one solved-memory representation relative to
`candidate_duck_memory_fork_retry_frontier_epistemic_lean`.

When at least one level has been solved, the memory block appends:

```text
Next-level control candidate prior (evidence, not command): A, B, C
```

The actions are ranked by frequency across all stored solved-level action tails
in the current game, with recency as the tie-breaker. Click coordinates,
RESET, and UNDO are excluded. `SPACE` and `ACTION5` are canonicalized to
`INTERACT`.

The line is suppressed until at least 30 prior control observations exist, so
early levels do not receive an under-supported prior.

The raw winning action tails remain present. The prior is a candidate set, not
an action command.

## Public-route evidence

Exact replay of 25 verified public routes covered 158 cross-level transitions.
On the 95 transitions whose first action is a control:

- random control route-first match: `23.9%`;
- previous-tail top1 route match: `26.3%`;
- all-history top1 route match: `40.0%`;
- previous-tail top3 route recall: `74.7%`;
- all-history top3 route recall: `80.0%`.

History top1 transfer was too weak for a hard rule. Top3 recall supports a
candidate-set representation only.

Support-gated all-history top3 recall:

| Minimum prior controls | Eligible transitions | Games | Top3 recall |
|---:|---:|---:|---:|
| 20 | 76 | 16 | `80.3%` |
| 30 | 71 | 16 | `81.7%` |
| 40 | 65 | 15 | `83.1%` |
| 60 | 55 | 14 | `85.5%` |
| 100 | 37 | 13 | `83.8%` |

The candidate uses `30` as the coverage/precision compromise.

Per-game ungated-vs-gated comparison at the `30` threshold:

- transition coverage: `74.7%`;
- games with at least one gated prior: `16`;
- top3 recall: 6 wins, 8 ties, 2 losses;
- immediate effect: 5 wins, 11 ties, 0 losses;
- mean per-game recall delta: `+3.66` points;
- mean per-game effect delta: `+5.70` points.

This is robustness evidence for the gate, not score evidence.

Full agreement between previous-tail and all-history top3 showed `86.1%` top3
recall, but only on 36 post-hoc-selected transitions. It is recorded as
exploratory and is not used as an agreement gate.

## Switches

```text
ARC3_SLM_ACTION_PRIOR=1
ARC3_SLM_ACTION_PRIOR_LIMIT=3
ARC3_SLM_ACTION_PRIOR_MIN_ACTIONS=30
```

The matched control uses `ARC3_SLM_ACTION_PRIOR=0`. All model, serving,
fork/retry, frontier, epistemic-tool, and learned-prior-off defaults are
otherwise identical to the lean candidate.

## Claim boundary

This is an unmeasured local candidate. It has no remote score, and route-first
matching is not complete-game RHAE. The scored `30.23` result belongs to
memory-v3.

## Artifact hashes

| Artifact | SHA-256 |
|---|---|
| notebook | `b21d2d13e64d8b1ca266d96db86dee063d97e81832bad4732305b99d2ea61d51` |
| kernel metadata | `e621959deb9647863f2ed378af4b230295a3ddfbb056eadcf406337c1ea58862` |
| patched memory source | `b1bb4c2d270538fb4879b8ebb85d5e9cfabb0e9d0f874c16a76d9dc2d388d106` |

Build:

```bash
python3 -m src.build_arc3_top3_action_prior_candidate --force
```

Validate:

```bash
python3 -m src.validate_arc3_frontier_epistemic_candidate \
  --candidate kaggle_kernels/candidate_duck_memory_top3prior_fork_retry_frontier_epistemic_lean \
  --output research/ARC3_TOP3_PRIOR_CANDIDATE_READINESS.json

python3 -m src.validate_arc3_top3_prior_candidate
```

No kernel push, remote dev, submission, polling, or training is performed.
