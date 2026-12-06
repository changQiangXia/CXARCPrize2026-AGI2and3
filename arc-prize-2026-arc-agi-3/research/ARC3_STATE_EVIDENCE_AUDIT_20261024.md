# ARC-AGI-3 State-Evidence Operator Replay

- Games: `10`
- Checkpoints: `13`
- Effect counts: `{'local_change': 8, 'global_change': 3, 'border_only': 2}`
- Interior cycle periods: `{'0': 10, '1': 2, '4': 1}`
- Mean rendered chars: `878.2`
- Max rendered chars: `1035`
- Mean foreground colors: `5.00`
- Matched component moves: `19`
- Action-effect transitions observed: `403`
- Action-effect mean/max chars: `186.7` / `253`
- Combined evidence mean/max chars: `1065.9` / `1251`
- Checkpoints with control effects: `7`
- Checkpoints with click outcomes: `9`
- Checkpoints with state-dependent controls: `4`
- Checkpoints with ranked controls: `7`
- Top control probe matches/differs from next recorded action: `3` / `4`
- Checkpoints with inferred inverse controls: `2`
- Inferred inverse controls: `3`
- Inferred controls with exact future-delta support: `2/3`
- Future observations of inferred controls: `19`
- Memory-dev completed signal mix: `{'levels': 47, 'actions': 1142, 'local': 1039, 'noop': 13, 'global': 26, 'border_only': 17, 'nonlocal_rate': 0.04903677758318739, 'noop_rate': 0.01138353765323993, 'border_only_rate': 0.0148861646234676}`
- Memory-dev incomplete signal mix: `{'levels': 9, 'actions': 104, 'local': 93, 'levels_with_cycle_tail': 1, 'border_only': 2, 'nonlocal_rate': 0.019230769230769232, 'noop_rate': 0.0, 'border_only_rate': 0.019230769230769232}`
- Public-25 completed signal mix: `{'levels': 17, 'actions': 666, 'local': 499, 'border_only': 97, 'noop': 41, 'global': 12, 'nonlocal_rate': 0.22522522522522523, 'noop_rate': 0.06156156156156156, 'border_only_rate': 0.14564564564564564}`
- Public-25 incomplete signal mix: `{'levels': 25, 'actions': 3054, 'local': 2066, 'global': 8, 'border_only': 480, 'noop': 475, 'levels_with_cycle_tail': 9, 'nonlocal_rate': 0.3153241650294695, 'noop_rate': 0.15553372626064177, 'border_only_rate': 0.15717092337917485}`
- Persistent-cycle completed levels triggered: `5/17`
- Persistent-cycle incomplete levels triggered: `13/25`
- Persistent-cycle trigger counts: completed `8`, incomplete `24`
- Memory-dev persistent-cycle completed levels triggered: `2/47`
- Memory-dev persistent-cycle incomplete levels triggered: `0/9`
- Memory-dev persistent-cycle trigger counts: completed `3`, incomplete `0`

## Checkpoint evidence

| Game | Step | Action | Effect | Cycle | Evidence chars |
|---|---:|---:|---|---:|---:|
| ar25 | 20 | 96 | local_change | 0 | 906 |
| ft09 | 14 | 71 | local_change | 0 | 790 |
| lp85 | 19 | 67 | global_change | 0 | 866 |
| lp85 | 27 | 104 | global_change | 0 | 870 |
| r11l | 14 | 37 | border_only | 1 | 936 |
| re86 | 16 | 170 | local_change | 0 | 852 |
| sb26 | 29 | 151 | local_change | 0 | 868 |
| sc25 | 25 | 75 | local_change | 0 | 793 |
| sc25 | 37 | 141 | local_change | 0 | 791 |
| tr87 | 12 | 135 | global_change | 0 | 904 |
| tu93 | 19 | 71 | local_change | 4 | 1035 |
| vc33 | 26 | 70 | border_only | 1 | 932 |
| vc33 | 35 | 103 | local_change | 0 | 874 |

This replay verifies board, control-effect, probe-trigger, and prompt-size operators on real observations. It does not estimate a score gain.

## First rendered example

```text
Code-derived visible evidence at this checkpoint:
- Grid 64x64; background `b`.
- Foreground components: `W` x21 (largest=1 px), `c` x4 (largest=36 px), `Y` x3 (largest=108 px), `B` x3 (largest=63 px), `S` x1 (largest=168 px).
- Largest components: `S` 168px at `[27, 0, 29, 62]` centered `(28,31)`, `Y` 108px at `[9, 33, 26, 47]` centered `(17,40)`, `B` 63px at `[63, 0, 63, 62]` centered `(63,31)`.
- Active foreground bbox: `[0, 0, 63, 63]` in `[r0,c0,r1,c1]` form.
- Last transition effect: `local_change`; changed=460, bbox=`[3, 0, 38, 63]`.
- Border-only change: `false`. Treat border-only changes as HUD/timer evidence, not gameplay progress.
- Matched component moves: `W` Δ(r,c)=`[3, 0]` 1px, `W` Δ(r,c)=`[3, 0]` 1px, `W` Δ(r,c)=`[3, 0]` 1px.
- Primary probes (not commands): controls DOWN(continue stable effect), RIGHT(changes).
- No period-1..4 interior cycle was detected in the recent window.
```
