# ARC3 Safe-Arbiter Qwen Router

Recorded: `2026-10-31T04:50:00Z`

## Architecture

Two action-prior mechanisms are separated by tree confidence:

```text
observed no-op / repeated visible state
  -> tree margin >= 0.25: existing tree prior and safe arbiter remain authoritative
  -> tree margin < 0.25: Qwen advisor may inject one evidence-checked action
```

This avoids asking the primary model to reconcile two simultaneous action
recommendations. It also keeps Qwen inference off high-confidence tree states.

## Component evidence

Tree safe arbiter:

- mean dev RHAE `71.082`;
- 5 full wins;
- 323 arbiter checks, 3 high-confidence replacements, 0 errors.

Qwen advisor:

- H87 v7 was an active treatment with mean RHAE `77.183`;
- control mean `65.144`, paired delta `+12.038`;
- 5 wins / 4 ties / 1 score loss;
- `tu93` lost three levels because two accepted recommendations proposed an
  action already observed to cause `game_over`.

Safe Qwen gate:

- evidence vetoes no-op and game-over actions;
- first-token margin threshold `0.3`;
- single-control states are skipped as non-actionable;
- retrospective exact-state mapping removed both dangerous tu93 repeats;
- 6 accepted recommendations were followed in the next model batch; after the
  margin, single-control skip, and evidence gates, the early tu93 level-3
  action remains and both dangerous followed tu93 repeats are blocked;
- game ID is parsed from the runtime filename and included in the cache key.

## Runtime composition audit

The exact AGI Boys `ToolAgent` contract was exercised with mocked tree and Qwen
inference:

- tree, arbiter, and Qwen all install;
- high tree margin: tree prior is present, Qwen is skipped;
- low tree margin: Qwen infers once and injects one advisory line;
- high-confidence tree action replacement still rewrites `UP` to `LEFT`;
- Qwen skip count `1`, inference count `1`, injection count `1`, errors `0`.

Evidence: `research/ARC3_SAFE_ARBITER_QWEN_ROUTER_RUNTIME.json`.

## Observed routing overlap

H87 v7 has 13 exact-matched accepted Qwen decisions. Its entire event stream
has one high-confidence tree action:

- tree: `ar25`, action 18;
- Qwen accepted decisions: sb26 actions 33-41, sc25 action 27, and tu93
  actions 23-147.

The overlap is empty. The observed Qwen interventions are therefore not
suppressed by the one tree high-confidence action. This supports component
complementarity, but the safe Qwen gate still removes lower-margin decisions,
so aggregate score remains unmeasured.

Evidence: `research/ARC3_QWEN_TREE_ROUTING_OVERLAP_20261031.json`.

## Candidate

- directory: `kaggle_kernels/arc3_safe_arbiter_qwen_router/`;
- kernel: `intoxicatinglips/arc3-safe-arbiter-qwen-router`;
- notebook SHA-256:
  `67b09ca151d314330423cfa8fd8107d2db6d42ac85d904effab6685e930dad52`;
- advisor source SHA-256:
  `48967c816c558f7d7338821a684fb0ef0eb48ceab36ac6a8946b4e12c092d577`;
- composite status: `held_after_qwen_attribution_rejection`.

No push, dev, or scoring action exists.

## Claim boundary

The components have separate evidence and the runtime order is verified, but
the composite trajectory has not been run under the production model. More
importantly, `research/ARC3_QWEN_BEHAVIORAL_EFFECT_20261031.json` finds zero
causal action divergences from the H84 control at matching accepted states.
The Qwen/router stack is therefore held, not promoted. Router gains,
lost-win behavior, and hidden transfer remain unmeasured.
