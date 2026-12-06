# ARC3 H87: bounded Qwen3-1.7B action advisor

Recorded:

- UTC: `2026-10-29T19:23:00Z`
- UTC+8: `2026-10-30T03:23:00+08:00`
- Competition: `arc-prize-2026-arc-agi-3`

## Why this replaces the small-guard path

H84-H86 changed only local safety behavior: a planning toolkit, no-op guards,
an effect table, and repeated-state evidence. They did not materially change
the model's action preferences.

H87 instead adapts a pretrained checkpoint as a low-frequency private action
critic. The base model remains responsible for the full game; the advisor is
never allowed to execute actions.

## Artifact

- control:
  `intoxicatinglips/arc3-adaptive-toolkit-click-guard` v1;
- treatment:
  `intoxicatinglips/arc3-qwen-action-advisor` v1;
- treatment notebook SHA-256:
  `6b1a4e57b0b09f21cfda52c74997d61b5ad63bd9ee78fbbefa7d48139db18841`;
- treatment module SHA-256:
  `60ce5b17a5986da7b4b974a35dcae06e800438b2802ca67d0ba21cd97b2e7996`;
- private model dataset:
  `intoxicatinglips/arc3-qwen3-1-7b-action-advisor-v1`;
- fixed merged model: Qwen3-1.7B plus LoRA, 3,457,099,490 bytes on disk;
- runtime quantization: bitsandbytes NF4 4-bit;
- internet disabled during competition runs.

## Training

The model starts from the existing public `Qwen/Qwen3-1.7B` checkpoint. It is
LoRA-adapted, not trained from random initialization.

Input:

- current 64x64 character grid;
- level;
- last action;
- recent measured action/effect evidence.

Output:

- one legal primitive action: `UP`, `DOWN`, `LEFT`, `RIGHT`, or `SPACE`.

Training used observable states from the 25 public competition environments.
The final adapter used all 25 games after two game-disjoint validation folds.

Final training:

- 1,750 examples;
- 438 optimizer steps;
- 17,432,576 trainable parameters;
- epoch losses `0.21382` and `0.11158`;
- serial RTX 4080 SUPER run, 1,721 seconds.

## Game-disjoint validation

### Fold A

Holdout games: `sk48`, `ka59`, `ls20`, `re86`, `bp35`.

| Cohort | Cases | Qwen | Repeat last | Delta | Qwen wins / losses |
|---|---:|---:|---:|---:|---:|
| All | 100 | 68.00% | 60.00% | +8.00pp | 8 / 0 |
| Last visible effect = no-op | 46 | 47.83% | 30.43% | +17.39pp | 8 / 0 |

### Fold B

Holdout games: `ar25`, `ft09`, `lp85`, `tr87`, `wa30`.

| Cohort | Cases | Qwen | Repeat last | Delta | Qwen wins / losses |
|---|---:|---:|---:|---:|---:|
| All | 300 | 70.67% | 68.33% | +2.33pp | 9 / 0 |
| Last visible effect = no-op | 93 | 35.48% | 25.81% | +9.68pp | 9 / 0 |

### Fold C

Holdout games: `cd82`, `dc22`, `g50t`, `m0r0`, `sb26`.

| Cohort | Cases | Qwen | Repeat last | Delta | Qwen wins / losses |
|---|---:|---:|---:|---:|---:|
| All | 342 | 41.52% | 34.50% | +7.02pp | 24 / 0 |
| Last visible effect = no-op | 151 | 39.74% | 23.84% | +15.89pp | 24 / 0 |

Across the three game-disjoint folds, the no-op trigger cohort has `41` paired
wins and `0` losses against repeat-last.

### Confidence caveat

A first-action-token probability calibration over the same folds did **not**
produce a stable high-precision abstention threshold:

- no-op states where the model proposed a different action had only about
  `23%` exact agreement with the recorded public trajectory;
- requiring probability `>=0.4` retained `38.2%` of those proposals and about
  `22.8%` exact agreement;
- the recorded trajectory is only one valid/observed route, so exact-action
  agreement understates alternate useful moves;
- nevertheless, confidence is not treated as calibrated completion
  probability.

This is why the injected text explicitly says the prior may be wrong and why
the primary model retains decision authority.

The trigger cohort is the relevant one because the production wrapper only
runs after an observed no-op or repeated visible state.

## Runtime integration

The advisor:

- loads lazily after the primary serving model is already running;
- runs only on an evidence-backed stall;
- uses 4-bit NF4 so it does not consume the primary server's full GPU
  envelope;
- has a serialized inference lock;
- caches bounded identical states;
- allows at most 40 calls per game and 10 per level;
- enforces a 12-second cooldown per game;
- inserts one advisory line into the user prompt;
- never changes the fixed system prompt;
- never calls `action()`, RESET, or UNDO;
- fails open on missing weights, load errors, or inference errors.

Injected text:

```text
Local ARC action critic (low-frequency private prior; may be wrong):
consider <ACTION>. Ignore it if stronger observed evidence points elsewhere.
```

Telemetry:

- `/kaggle/working/qwen_action_advisor_status.json`;
- `/kaggle/working/qwen_action_advisor/<game>.jsonl`.

## Local verification

- full project suite: `660 passed, 6 subtests passed`;
- H87 static validator: all checks pass;
- real ToolAgent prompt wrapper: injected on no-op, not injected on novel
  state, cache/inference limits exercised, missing model fails open;
- 4-bit fixed-model benchmark in the Kaggle Python 3.12 environment: 100
  states, 74% action accuracy versus 60% repeat-last;
- 4-bit no-op cohort: 58.70% versus 30.43%;
- real 4-bit advisor smoke: loaded, inferred, and correctly refused to inject
  when its proposal repeated the last action.

## Dev pair

Pushed at `2026-10-29T19:21Z`:

- control v1: `RUNNING`;
- treatment v1: `RUNNING`.

The first status check is scheduled for approximately one hour after launch,
then every ten minutes until both kernels reach a terminal state. No scoring
submission has been made at this record's timestamp.

### Treatment v1 result: invalid for the advisor

Both kernels completed:

- control: mean RHAE `65.144`, 57 levels, 3 wins;
- treatment v1: mean RHAE `79.223`, 63 levels, 5 wins;
- paired RHAE W/T/L: `4/3/3`;
- paired level delta: `+6`.

However, treatment telemetry said:

```text
ARC3_QWEN_ACTION_ADVISOR_STATUS
{'installed': False,
 'reason': "activation_error:
   FileNotFoundError('ARC3 Qwen advisor checkpoint is not mounted')",
 'fail_open': True}
```

Therefore treatment v1 was effectively H84 plus a no-op wrapper. The large
apparent gain is run variance, not advisor evidence.

A no-GPU mount probe established the actual path:

```text
/kaggle/input/datasets/intoxicatinglips/
  arc3-qwen3-1-7b-action-advisor-v1
```

All 13 expected files and exact uploaded byte sizes were present.

### Treatment v2 result: mount fixed, trigger still inert

The mount path fix worked, but the evidence trigger was still tied to the
wrong object:

- treatment v2 mean RHAE `73.36`, 60 levels, 4 wins;
- control mean `65.14`, 57 levels, 3 wins;
- advisor status: `loaded=false`, `triggers=0`, `inferences=0`, `errors=0`;
- no OOM, startup failure, or worker exception.

Receipt events contained 23 `board_changed=false` actions, but the status saw
none because the primary agent records that flag in
`previous_step_summary`, while the advisor only inspected history frames.

The trigger was corrected to consume:

```text
previous_step_summary.board_changed is False
or previous_step_summary.gameplay_changed is False
```

The real ToolAgent wrapper audit now verifies both direct no-op history and a
summary-only no-op with changing frame hashes.

### Treatment v3 result: class patch did not reach worker instances

- treatment v3 mean RHAE `64.41`, 55 levels, 4 wins;
- control mean `65.14`, 57 levels, 3 wins;
- advisor still reported `loaded=false`, `triggers=0`;
- transcripts nevertheless contained many explicit real NO-OP actions.

The class-level `_build_user_prompt` patch was therefore not guaranteed to
reach the actual worker instances' prompt path. H87 v4 now binds the wrapper
on every `ToolAgent.__init__` as an instance attribute, while retaining the
class patch for pre-existing instances.

New telemetry distinguishes:

- `advise_calls`;
- summary `board_changed=false` and `gameplay_changed=false`;
- history-derived no-ops;
- visual repeats.

The updated real-constructor audit passes both direct and summary no-op
trigger paths.

### Treatment v4 result: wrapper active, action vocabulary mismatch

Treatment v4 completed with no runtime failure. The new telemetry proved the
instance wrapper was active:

- `advise_calls=529`;
- history-derived no-ops `38`;
- summary `board_changed=false` `4`;
- summary `gameplay_changed=false` `19`;
- visual repeats `30`;
- `triggers=0`, `loaded=false`.

The remaining gate was `valid_actions`: the host supplied engine names
`ACTION1..ACTION5`, while the advisor accepted only display names. The v5
candidate maps:

```text
ACTION1 -> UP
ACTION2 -> DOWN
ACTION3 -> LEFT
ACTION4 -> RIGHT
ACTION5 -> SPACE
```

A real 4-bit advisor smoke with engine action names then produced:

```text
triggers=1, loaded=true, inferences=1, errors=0
```

v5 is running its full matched dev check.

### Same-code variance across ineffective v1-v3

Because v1-v3 had no active advisor, their spread is a direct warning about the
one-pass dev panel:

| Run | Advisor active | Mean RHAE | Levels |
|---|---|---:|---:|
| control v1 | no | 65.14 | 57 |
| treatment v1 | no | 79.22 | 63 |
| treatment v2 | no | 73.36 | 60 |
| treatment v3 | no | 64.41 | 55 |

The effective same-code mean range is `14.82` RHAE points and `8` levels.
One-pass per-game losses therefore cannot be treated as causal proof of model
regression. The dev gate must first require integration and mechanism activity,
then use this distribution as context for the score.

## Claim boundary

The action-accuracy folds establish a transferable next-action signal on public
traces. They do not establish hidden-game RHAE. Remote dev must confirm 4-bit
loading, trigger telemetry, inference latency, absence of GPU pressure, and no
catastrophic game regression before the single scoring attempt is used.
