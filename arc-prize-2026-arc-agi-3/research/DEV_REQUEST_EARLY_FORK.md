# ARC3 Early Fork Dev Request

Status: local-ready; remote request not authorized.

## Question

Does one early level-1 goal fork, plus at most one contradiction retry after a
no-op/HUD-only probe, complete more levels than the matched H14 recovery
policy?

## Exact pair

- Control: `ARC3_HYPOTHESIS_PROBE=1`, `ARC3_HP_EARLY_FORK=0`
- Treatment: `ARC3_HYPOTHESIS_PROBE=1`, `ARC3_HP_EARLY_FORK=1`
- Same notebook, model, serving stack, memory layer, scheduler, concurrency,
  ten streams, context policy, and prompt limits.

## Minimum run

- `stable_screen` panel;
- four paired passes per arm;
- no competition submission;
- download installation status, per-game metrics, requests, events, and
  benchmark artifacts.

## Stop conditions

- fail-closed install;
- missing early-fork status;
- any first-action/OOM/runtime regression;
- more than two early-fork calls in one game;
- inability to pair all game IDs and passes.

Do not push or run without explicit approval.
