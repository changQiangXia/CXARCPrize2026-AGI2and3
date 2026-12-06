# ARC3 Optional-Tool Risk Control

Recorded: `2026-10-25T12:45:53Z`

## Scope

This controller applies only to recognized optional sandbox helpers. Ordinary
action snippets are not counted as optional-tool calls and remain on the base
path.

## Method

For each optional tool:

- run a 20-payload, 10+10 split-conformal latency audit;
- raw conformal quantiles below five seconds are overridden by the
  controller's five-second floor;
- evaluate `max(5s, m * q_conformal)` over the original holdout and an
  external set of 5 remaining public payloads plus 20 memory-dev payloads;
- select the smallest multiplier with zero observed exceedance and no errors
  in both validation sets;
- count errors and latency violations as failures;
- compute a 95% Wilson lower confidence bound on the failure rate;
- after at least three calls, abstain from that tool when the lower bound
  exceeds `0.1`;
- monitor the most recent eight calls and abstain when the rolling median
  reaches 80% of the five-second limit for at least five observations;
- drift blocks use a bounded recovery cooldown: 120 seconds initially,
  doubling to a 600-second cap after repeated drift;
- return a structured `tool_risk_abstained` response before executing a call
  that contains a blocked tool;
- continue to allow snippets without blocked optional tools.

## Calibrated limits

| Tool | Limit seconds |
|---|---:|
| candidate_actions | 5.000 |
| counterfactual_click_scores | 5.000 |
| counterfactual_effect_scores | 5.000 |
| forecast_effect | 5.000 |
| goal_hypotheses | 5.000 |
| hierarchical_lookup | 5.000 |
| object_roles | 5.000 |
| retrieve_similar_objects | 5.000 |
| route_table | 5.000 |
| supervisor_status | 5.000 |
| validate_goal_predicate | 5.000 |
| validate_world_model | 5.000 |

Calibration sources:

- `research/ARC3_TOOL_CALIBRATION_20261025.json`
- `research/ARC3_TOOL_CALIBRATION_DECISION_20261025.json`
- `research/ARC3_TOOL_CALIBRATION_EXTERNAL_VALIDATION_20261025.json`
- one-shot timing: `research/ARC3_EPISTEMIC_PERFORMANCE.json`

## Decision

Safe and full profiles enable the controller. The v3 control profile disables
it.

Status artifact:

`/kaggle/working/tool_risk_control_status.json`

## Runtime drift monitor

The tool risk controller keeps a bounded recent-latency window for every
optional tool. After five observations, a rolling median at or above
`0.8 * limit` blocks that tool and starts a 120-second cooldown. When the
cooldown expires, the latency window is cleared and the tool may be probed
again. A repeated drift doubles the cooldown up to 600 seconds.

Failure-budget blocks are different: they do not expire by time because they
indicate an observed error-rate breach rather than temporal system drift.

The drift monitor never changes or raises the calibrated latency limit and
never affects snippets that contain only base actions.

## Synthetic recovery validation

Synthetic timer sequences validate:

- one isolated 9-second spike does not trigger drift because the rolling
  median remains low;
- five sustained 4.2-second calls block the tool, remain blocked at 119
  seconds, and recover at 120 seconds;
- repeated degradation follows `120 -> 240 -> 480 -> 600` second cooldowns;
- failure-budget blocks remain blocked after 10,000 seconds.

Report:
`research/ARC3_DRIFT_POLICY_SIMULATION.md`

## Claim boundary

Raw 1× quantiles failed the original holdout, but those raw quantiles are all
below the controller's five-second floor. The selected policy is therefore
`max(5s, 1×q)`; it had zero observed exceedance on both the original and
external validation sets. The floor is conservative, but the public games are
not an i.i.d. exchangeable benchmark, so this is not a hidden-score coverage
guarantee.
