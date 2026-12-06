# ARC3 Epistemic Factorial

Matched private arms over the same frozen ARC3 frontier controller:

| Arm | Roles/goals/candidates | Lookup/route/supervisor/world model | Effect/click priors |
|---|---|---|---|
| `control` | off | off | off |
| `role_goal` | on | off | off |
| `routing_supervisor` | off | on | off |
| `effect_model` | off | off | both on |
| `full` | on | on | on |
| `deterministic_lean` | on | on | both off |

Notebook hashes:

| Arm | SHA-256 |
|---|---|
| `control` | `13408b349ecc8292d72f4eb513d75f4b3353735729a5c4ee19df9b56372d5778` |
| `role_goal` | `fd0aa6870f7a97d4368920b7efaea93a8978402b75c65c3f53aaff639ee4c6dd` |
| `routing_supervisor` | `48d519a3d0f44d5f05576ffc2a57d85127389a9f8aee2154baeceb10ed4de041` |
| `effect_model` | `dbd95c517bed00988d89a1aa20661a8e7dcda2895f23dc571a2432734d09a541` |
| `full` | `b5b38831a427cf6c89f510e411372c8335418934885d02df630be2bf3567f86f` |
| `deterministic_lean` | `f8f7657d6636f0c95b1af69d5a27439b7750d91843f1cbfcf73a140302e6fa12` |

If only three remote arms can be approved, use `control`,
`deterministic_lean`, and `full`. The other arms remain available for a later
mechanism-isolation wave.

Build and validate:

```bash
python3 -m src.build_arc3_epistemic_factorial --force
python3 -m src.validate_arc3_epistemic_factorial
python3 -m src.verify_arc3_epistemic_factorial
```

No arm has been pushed, remotely evaluated, or submitted. Explicit user
approval is required before any remote action.
