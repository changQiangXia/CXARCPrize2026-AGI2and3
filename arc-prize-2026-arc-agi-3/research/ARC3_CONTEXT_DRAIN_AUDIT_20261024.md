# ARC-AGI-3 Context-Drain and Note Audit

- Games: `10`
- Turns: `374`
- Drains: `13`
- Games with a drain: `10`

## Model-authored headings

| Heading | Occurrences |
|---|---:|

## Explicit label compliance precedent

- Solver rule requests: `48`
- Solver rules captured: `46`
- Capture rate: `0.958`
| `World model:` | 0 |
| `Goal model:` | 0 |
| `Action model:` | 0 |
| `Recent findings:` | 0 |
| `Open questions:` | 0 |
| `Plan:` | 64 |
| `Cross-level notes:` | 0 |

## Drains by game

| Game | Turns | Drains | Steps | History transitions |
|---|---:|---:|---|---|
| ar25 | 37 | 1 | 20 | 100->50 |
| ft09 | 26 | 1 | 14 | 80->28 |
| lp85 | 43 | 2 | 19, 27 | 107->60, 119->48 |
| r11l | 42 | 1 | 14 | 112->56 |
| re86 | 35 | 1 | 16 | 92->40 |
| sb26 | 34 | 1 | 29 | 127->59 |
| sc25 | 43 | 2 | 25, 37 | 106->43, 90->44 |
| tr87 | 37 | 1 | 12 | 116->56 |
| tu93 | 35 | 1 | 19 | 100->50 |
| vc33 | 42 | 2 | 26, 35 | 102->42, 94->46 |

Context drains are frequent enough to exercise the probe path. The model does not consistently emit named goal/world-model headings, so the candidate must enforce the one-action contract and must not depend on a required text schema.
