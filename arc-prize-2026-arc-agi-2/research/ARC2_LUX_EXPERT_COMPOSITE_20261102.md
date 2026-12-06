# ARC2 Lux half-cost expert composite

Recorded:

- UTC: `2026-11-02T12:38:00Z`
- UTC+8: `2026-11-02T20:38:00+08:00`

Status: `local_package_built_static_validated_ab_replay_passed_2_of_2`

## Candidate

`kaggle_kernels/candidate_arc2_lux_expert_composite/`

Kernel:

`intoxicatinglips/arc2-lux-expert-composite`

It combines:

- exact Lux half-cost A/B scheduling: 64 TTT sequences and 8 views per pass;
- frozen pass-A KGMon top-1 as attempt 1;
- structural runner-up and strict cross-pass consensus selection;
- exact-rule CPU prefilter and attempt-2-only rule overlay;
- Astra D4 expert;
- connector assembly expert;
- 2x2 code-pack expert;
- staged fail-open semantics for each sparse expert.

The exact-rule layer covers `82` test-shaped outputs / `76` tasks with zero
wrong unique predictions on the full provided test-shaped audit. It fires zero
times on public evaluation.

## Motivation

The independent Lux A/B smoke recovered `c7f57c3e_0` from Pass B after it was
absent from Pass A. That truth was rank 1 under KGMon, full-probmul and
augmentation-NLL in Pass B, providing direct candidate-generation evidence for
the second seed pool.

This composite keeps the A/B schedule but adds the deterministic expert layers
already validated on the Evgen/Koushik paths.

## Artifact

- notebook `272,947` bytes;
- notebook SHA-256
  `a84ddfa4bd00938889fd1f05b9bd30f02ab4660f7d3467282025e4f3b3d8b1f9`;
- metadata SHA-256
  `07ac1b258510ced75de362c008926683b283c86709d48610568c585eb8030851`;
- manifest SHA-256
  `4cfd6667678232e52447ed405f4f7870a2b7e84f30f46efe19f8d9bdde76b93a`.

Static validation, all embedded module compilation, and local
materialization/patching pass.

## Replay result

The exact Lux A/B candidate pool was replayed through the composite finalizer:

- control: `2/2` tasks;
- composite: `2/2` tasks;
- changed outputs: `0`;
- attempt-1 changes: `0`;
- all grids valid and terminal;
- Astra/connector/code-pack correctly abstained on this two-task panel;
- exact rules are expected to abstain on public evaluation.

Artifact:

`research/ARC2_LUX_EXPERT_COMPOSITE_SMOKE_AB_20261102.json`.

## Claim boundary

The public Lux source's reported `33.89-35.97` results are stochastic
observations, not a stable estimate. No dev push or scoring is authorized.
