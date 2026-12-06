# ARC3 Local Validation After Seven-Plan Incubation

Recorded:

- UTC: `2026-10-25T06:43:00Z`
- UTC+8: `2026-10-25T14:43:00+08:00`

## Verdict

Local technical validation passes. This does **not** provide a hidden-score
estimate and therefore does not change the confirmed comparison with the
scored `30.23` submission.

```text
local_engineering_validation = PASS
candidate_hidden_score_validation = NOT PERFORMED
confirmed_delta_vs_30.23 = 0.00
```

## Candidate validation

- full epistemic candidate static validator: pass;
- deterministic lean static validator: pass;
- six-arm factorial static validator: pass;
- full/lean sandbox integrations: pass;
- six-arm switch matrix: pass;
- every `remote_only` arm remains unmeasured.

Key lean artifact hashes:

| Artifact | SHA-256 |
|---|---|
| standalone lean notebook | `f66994822d6f04563f7ba8121ccaae84402b133e506ab3bacc4ab22a5b29e03e` |
| factorial lean notebook | `f8f7657d6636f0c95b1af69d5a27439b7750d91843f1cbfcf73a140302e6fa12` |
| factorial lean metadata | `4a86b11c9de45a491acb6ea7659a7d2c7245c57081cb93ea9f47bee97920688d` |

## Test suite

| Environment | Python | Result |
|---|---:|---:|
| base | `3.10.8` | `261/261` pass |
| isolated Kaggle | `3.12.15` | `261/261` pass |

There are ResourceWarnings from subprocess pipe cleanup tests, but no test
failures.

## Parametric environment

Environment verification:

- 25 games;
- seed `10000`;
- source commit `52771f57d7a11187805b2168292aeb0719831af1`;
- pass.

Exact-engine random smoke, 40 actions per game:

| Metric | Result |
|---|---:|
| games | `25` |
| levels | `3` |
| positive games | `3` |
| mean score | `0.4074` |

This smoke proves the local environment and scorecard path work. It is not the
epistemic candidate, which cannot be run locally because its exact scored Qwen
serving stack is not deployable in the local 32 GiB vGPU.

## Sandbox performance

On the longest available 475-action public payload:

| Tool | Seconds |
|---|---:|
| `candidate_actions` | `4.59` |
| `retrieve_similar_objects` | `3.38` |
| `hierarchical_lookup` | `2.09` |
| `forecast_effect` | `2.09` |
| `goal_hypotheses` | `1.56` |
| `object_roles` | `0.83` |
| `validate_world_model` | `0.78` |
| `supervisor_status` | `0.71` |
| `counterfactual_effect_scores` | `0.45` |
| `counterfactual_click_scores` | `0.44` |
| `route_table` | `0.44` |

All tools pass the 30-second sandbox limit. Full and lean integration checks
also pass without executing an environment action.

## Artifacts

- [Full candidate readiness](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_EPISTEMIC_CANDIDATE_READINESS.json)
- [Lean readiness](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_EPISTEMIC_LEAN_READINESS.json)
- [Factorial readiness](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_EPISTEMIC_FACTORIAL_READINESS.json)
- [Factorial integration](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_EPISTEMIC_FACTORIAL_INTEGRATION.json)
- [Tool benchmark](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_EPISTEMIC_PERFORMANCE.json)
- [Parametric smoke](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_LOCAL_VALIDATION_PARAMETRIC_SMOKE.json)

## Next required evidence

The only next score-bearing evidence is an explicitly approved matched remote
dev:

```text
control vs deterministic_lean vs full
```

No remote dev, kernel push, competition submission, or Kaggle polling was
performed for this local validation.
