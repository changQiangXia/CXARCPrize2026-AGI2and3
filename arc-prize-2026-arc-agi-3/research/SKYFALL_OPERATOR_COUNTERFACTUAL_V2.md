# ARC3 Operator Counterfactual Audit

- Created: `2026-10-24T20:14:39.752794+00:00`
- Panel: `skyfall_generated`
- Checkpoints examined: `65`
- Probes tested: `99`
- Probe errors: `0`
- Probe effective rate: `0.869`
- Probe meaningful-change rate: `0.869`
- Probe matches actual next action: `39`
- Probe matches next/future canonical state: `48` / `48`
- Probe advances canonical trajectory: `48`
- Rank-1 probes advancing canonical trajectory: `45` / `65`
- Actual next action non-noop/meaningful: `98` / `98`
- Inferred probes tested/effective: `0` / `0`
- Control rank-1 effectiveness: `0.904`

| Game | Checkpoint | Probe | Reason | Probe effect | Actual next | Actual effect |
|---|---:|---|---|---|---|---|
| conduit-watch | 8 | INTERACT | mixed | local_change | INTERACT | local_change |
| conduit-watch | 16 | INTERACT | mixed | noop | INTERACT | noop |
| conduit-watch | 24 | INTERACT | mixed | noop | MOUSE(row=33,col=33) | local_change |
| conduit-watch | 32 | INTERACT | mixed | local_change | INTERACT | local_change |
| conduit-watch | 48 | INTERACT | mixed | noop | MOUSE(row=25,col=21) | local_change |
| conduit-watch | 64 | INTERACT | mixed | local_change | INTERACT | local_change |
| convoy-in-the-fog | 8 | INTERACT | continue stable effect | local_change | INTERACT | local_change |
| convoy-in-the-fog | 16 | INTERACT | continue stable effect | local_change | INTERACT | local_change |
| convoy-in-the-fog | 24 | INTERACT | changes | local_change | INTERACT | local_change |
| convoy-in-the-fog | 32 | INTERACT | mixed | local_change | MOUSE(row=30,col=26) | local_change |
| convoy-in-the-fog | 48 | INTERACT | mixed | local_change | INTERACT | local_change |
| convoy-in-the-fog | 64 | INTERACT | mixed | local_change | MOUSE(row=10,col=30) | local_change |
| core-ward-phase-gates | 8 | INTERACT | continue stable effect | local_change | INTERACT | local_change |
| core-ward-phase-gates | 16 | INTERACT | continue stable effect | local_change | INTERACT | local_change |
| core-ward-phase-gates | 24 | INTERACT | changes | local_change | INTERACT | local_change |
| core-ward-phase-gates | 32 | INTERACT | changes | local_change | INTERACT | local_change |
| core-ward-phase-gates | 48 | INTERACT | continue stable effect | local_change | INTERACT | local_change |
| core-ward-phase-gates | 64 | INTERACT | continue stable effect | local_change | MOUSE(row=35,col=7) | local_change |
| echo-quilt | 8 | LEFT | continue stable effect | local_change | LEFT | local_change |
| echo-quilt | 8 | RIGHT | changes | local_change | LEFT | local_change |
| echo-quilt | 16 | UP | continue stable effect | local_change | UP | local_change |
| echo-quilt | 16 | DOWN | changes | local_change | UP | local_change |
| echo-quilt | 24 | DOWN | continue stable effect | local_change | DOWN | local_change |
| echo-quilt | 24 | RIGHT | changes | local_change | DOWN | local_change |
| echo-quilt | 32 | RIGHT | continue stable effect | local_change | RIGHT | local_change |
| echo-quilt | 32 | DOWN | changes | local_change | RIGHT | local_change |
| echo-quilt | 48 | DOWN | continue stable effect | global_change | DOWN | global_change |
| echo-quilt | 48 | RIGHT | mixed | local_change | DOWN | global_change |
| echo-quilt | 64 | LEFT | continue stable effect | local_change | INTERACT | local_change |
| echo-quilt | 64 | RIGHT | mixed | local_change | INTERACT | local_change |
| key-strip-rover | 8 | LEFT | continue stable effect | local_change | LEFT | local_change |
| key-strip-rover | 8 | RIGHT | changes | local_change | LEFT | local_change |
| key-strip-rover | 16 | DOWN | continue stable effect | local_change | DOWN | local_change |
| key-strip-rover | 16 | LEFT | changes | local_change | DOWN | local_change |
| key-strip-rover | 24 | RIGHT | continue stable effect | local_change | RIGHT | local_change |
| key-strip-rover | 24 | LEFT | changes | local_change | RIGHT | local_change |
| key-strip-rover | 32 | DOWN | continue stable effect | global_change | DOWN | global_change |
| key-strip-rover | 32 | RIGHT | changes | noop | DOWN | global_change |
| key-strip-rover | 48 | DOWN | mixed | local_change | DOWN | local_change |
| key-strip-rover | 48 | RIGHT | changes | noop | DOWN | local_change |
| key-strip-rover | 64 | LEFT | continue stable effect | local_change | LEFT | local_change |
| key-strip-rover | 64 | DOWN | mixed | local_change | LEFT | local_change |
| lantern-path-parity-trace | 8 | LEFT | continue stable effect | local_change | LEFT | local_change |
| lantern-path-parity-trace | 8 | RIGHT | changes | local_change | LEFT | local_change |
| lantern-path-parity-trace | 16 | DOWN | continue stable effect | local_change | LEFT | local_change |
| lantern-path-parity-trace | 16 | LEFT | changes | local_change | LEFT | local_change |
| lantern-path-parity-trace | 24 | UP | continue stable effect | local_change | UP | local_change |
| lantern-path-parity-trace | 24 | LEFT | changes | local_change | UP | local_change |
| lantern-path-parity-trace | 32 | UP | continue stable effect | local_change | UP | local_change |
| lantern-path-parity-trace | 32 | LEFT | changes | local_change | UP | local_change |
| lantern-path-parity-trace | 48 | LEFT | continue stable effect | local_change | DOWN | local_change |
| lantern-path-parity-trace | 48 | DOWN | mixed | local_change | DOWN | local_change |
| lantern-path-parity-trace | 64 | UP | continue stable effect | local_change | UP | local_change |
| lantern-path-parity-trace | 64 | DOWN | mixed | local_change | UP | local_change |
| pump-flow-match-glow | 8 | INTERACT | continue stable effect | noop | RIGHT | local_change |
| pump-flow-match-glow | 8 | RIGHT | changes | local_change | RIGHT | local_change |
| pump-flow-match-glow | 16 | LEFT | continue stable effect | local_change | LEFT | local_change |
| pump-flow-match-glow | 16 | RIGHT | changes | local_change | LEFT | local_change |
| pump-flow-match-glow | 24 | UP | continue stable effect | local_change | UP | local_change |
| pump-flow-match-glow | 24 | RIGHT | changes | local_change | UP | local_change |
| pump-flow-match-glow | 32 | DOWN | continue stable effect | local_change | INTERACT | local_change |
| pump-flow-match-glow | 32 | RIGHT | changes | local_change | INTERACT | local_change |
| pump-flow-match-glow | 48 | RIGHT | continue stable effect | local_change | RIGHT | local_change |
| pump-flow-match-glow | 48 | LEFT | changes | local_change | RIGHT | local_change |
| pump-flow-match-glow | 64 | UP | continue stable effect | local_change | UP | local_change |
| pump-flow-match-glow | 64 | INTERACT | mixed | noop | UP | local_change |
| pump-phase-time-echo | 8 | MOUSE(row=21,col=17) | repeat click target | local_change | MOUSE(row=32,col=40) | local_change |
| pump-phase-time-echo | 16 | MOUSE(row=45,col=53) | unique same-shape successor | local_change | MOUSE(row=56,col=16) | local_change |
| pump-phase-time-echo | 24 | MOUSE(row=33,col=53) | repeat click target | local_change | MOUSE(row=44,col=40) | local_change |
| pump-phase-time-echo | 32 | MOUSE(row=21,col=41) | persist last click coordinate | local_change | MOUSE(row=20,col=52) | local_change |
| pump-phase-time-echo | 48 | MOUSE(row=45,col=53) | unique same-shape successor | local_change | MOUSE(row=44,col=52) | local_change |
| pump-phase-time-echo | 64 | MOUSE(row=45,col=17) | persist last click coordinate | local_change | MOUSE(row=8,col=4) | local_change |
| seamlock | 8 | MOUSE(row=7,col=1) | unique same-shape successor | local_change | MOUSE(row=6,col=2) | local_change |
| seamlock | 16 | MOUSE(row=5,col=3) | unique same-shape successor | local_change | MOUSE(row=6,col=2) | local_change |
| seamlock | 24 | MOUSE(row=15,col=3) | unique same-shape successor | local_change | MOUSE(row=14,col=2) | local_change |
| seamlock | 32 | MOUSE(row=23,col=3) | unique same-shape successor | local_change | MOUSE(row=22,col=2) | local_change |
| seamlock | 48 | MOUSE(row=9,col=3) | unique same-shape successor | local_change | MOUSE(row=6,col=2) | local_change |
| seamlock | 64 | MOUSE(row=5,col=19) | unique same-shape successor | local_change | MOUSE(row=6,col=18) | local_change |
| tidegate-mosaic | 8 | MOUSE(row=31,col=25) | nearest gameplay change | noop | MOUSE(row=10,col=4) | local_change |
| tidegate-mosaic | 16 | ACTION7 | changes | noop | MOUSE(row=10,col=2) | local_change |
| tidegate-mosaic | 16 | MOUSE(row=11,col=33) | persist last click coordinate | local_change | MOUSE(row=10,col=2) | local_change |
| tidegate-mosaic | 24 | ACTION7 | changes | local_change | MOUSE(row=10,col=30) | local_change |
| tidegate-mosaic | 24 | MOUSE(row=23,col=15) | nearest gameplay change | noop | MOUSE(row=10,col=30) | local_change |
| tidegate-mosaic | 32 | ACTION7 | changes | local_change | MOUSE(row=10,col=42) | local_change |
| tidegate-mosaic | 32 | MOUSE(row=27,col=19) | nearest gameplay change | noop | MOUSE(row=10,col=42) | local_change |
| tidegate-mosaic | 48 | ACTION7 | changes | local_change | ACTION7 | local_change |
| tidegate-mosaic | 48 | MOUSE(row=27,col=7) | nearest gameplay change | noop | ACTION7 | local_change |
| twin-signal-rendezvous | 8 | LEFT | continue stable effect | local_change | LEFT | local_change |
| twin-signal-rendezvous | 8 | UP | changes | noop | LEFT | local_change |
| twin-signal-rendezvous | 16 | UP | continue stable effect | local_change | UP | local_change |
| twin-signal-rendezvous | 16 | LEFT | changes | local_change | UP | local_change |
| twin-signal-rendezvous | 24 | INTERACT | continue stable effect | local_change | UP | local_change |
| twin-signal-rendezvous | 24 | LEFT | mixed | local_change | UP | local_change |
| twin-signal-rendezvous | 32 | LEFT | mixed | local_change | DOWN | local_change |
| twin-signal-rendezvous | 32 | UP | changes | local_change | DOWN | local_change |
| twin-signal-rendezvous | 48 | UP | continue stable effect | local_change | UP | local_change |
| twin-signal-rendezvous | 48 | LEFT | mixed | local_change | UP | local_change |
| twin-signal-rendezvous | 64 | DOWN | continue stable effect | local_change | INTERACT | local_change |
| twin-signal-rendezvous | 64 | LEFT | changes | local_change | INTERACT | local_change |

Real-engine OOD evidence for operator action effects; not a hidden ARC-AGI-3 score estimate.
