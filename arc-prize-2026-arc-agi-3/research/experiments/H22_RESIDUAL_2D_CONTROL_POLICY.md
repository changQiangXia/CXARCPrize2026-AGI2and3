# H22: Residual 2D Action-Query Control Policy

Recorded:

- UTC: `2026-10-25T06:10:00Z`
- UTC+8: `2026-10-25T14:10:00+08:00`

## Pre-registration

- Hypothesis H1: a small candidate-action cross-attention policy with explicit
  2D position information and a residual repeat-last prior beats repeat-last on
  game-held-out official-public control checkpoints.
- Primary metric: route-next control top-1 on game-grouped folds.
- MDE: `+0.03` absolute.
- Required evidence: at least 7 represented games improve, game-cluster
  bootstrap lower bound above zero, and the fixed game split moves in the same
  direction.
- Kill rule: no arm reaches the MDE, or the apparent gain exists in only one
  seed/split.
- Cost ceiling: 45 minutes of one serial local training process.

## Arms

1. `cnn_prior`: convolutional visual encoder plus repeat-last residual.
2. `attention_2d`: action-query cross-attention over a 16x16 spatial token grid
   with explicit 2D sinusoidal positions.
3. `attention_2d_d4`: the same model trained with action-consistent board
   rotations/reflections and correspondingly transformed control directions.

The first arm establishes whether a visual encoder adds anything over the
repeat heuristic. The second isolates action-query attention plus 2D positions.
The third isolates verified-in-code coordinate/action-consistent augmentation;
it is not assumed semantically valid for every game, so it is an ablation, not
a default.

## Data and leakage boundary

- official-public successful-route checkpoints only;
- target is the verified next control, not a successful-route preference pair;
- game-level folds and the fixed public split;
- no game ID, source ID, level ID, absolute action index, hidden state, or
  candidate order;
- `parametric_25` and Skyfall are evaluation-only and are not read here.

## Status

Completed. Rejected. No candidate integration, remote dev, kernel push,
submission, polling loop, or parallel training was performed.

## Result

Coarse screen used one seed, 40 epochs, five game-grouped folds:

| Arm | CV top-1 | CV delta | Game W/T/L | Fixed delta |
|---|---:|---:|---:|---:|
| `cnn_prior` | `0.4776` | `-0.1166` | `4/7/7` | `-0.0942` |
| `attention_2d` | `0.3879` | `-0.2063` | `6/1/11` | `-0.1304` |
| `attention_2d_d4` | `0.5695` | `-0.0247` | `4/11/3` | `-0.0145` |
| repeat-last baseline | `0.5942` | `0` | `0/18/0` | `0` |

Action-consistent D4 augmentation recovered most of the attention model's loss,
which is useful evidence for future representation work, but it did not exceed
repeat-last and its game-cluster lower bound remained negative (`-0.0892`).
Because the coarse screen failed the preregistered kill rule, no extra seeds or
epochs were spent.

Decision: reject all three arms. Keep the deterministic repeat/continuation
prior and do not embed a neural control policy.

Artifacts:

- `research/ARC3_CONTROL_POLICY_AUDIT_COARSE.json`
- `src/audit_arc3_control_policy.py`
- `tests/test_audit_arc3_control_policy.py`
