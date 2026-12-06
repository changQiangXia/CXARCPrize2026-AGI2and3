# ARC3 Operator Counterfactual Audit

- Created: `2026-10-24T16:17:42.175997+00:00`
- Panel: `skyfall_generated`
- Checkpoints examined: `65`
- Probes tested: `198`
- Probe errors: `0`
- Probe effective rate: `0.768`
- Probe meaningful-change rate: `0.768`
- Probe matches actual next action: `34`
- Actual next action non-noop/meaningful: `194` / `194`
- Inferred probes tested/effective: `10` / `9`

| Game | Checkpoint | Probe | Reason | Probe effect | Actual next | Actual effect |
|---|---:|---|---|---|---|---|
| conduit-watch | 8 | INTERACT | mixed | local_change | INTERACT | local_change |
| conduit-watch | 8 | MOUSE(row=61,col=30) | coordinate center | noop | INTERACT | local_change |
| conduit-watch | 8 | MOUSE(row=1,col=1) | coordinate center | noop | INTERACT | local_change |
| conduit-watch | 16 | INTERACT | mixed | noop | INTERACT | noop |
| conduit-watch | 16 | MOUSE(row=61,col=31) | coordinate center | noop | INTERACT | noop |
| conduit-watch | 16 | MOUSE(row=29,col=31) | coordinate center | local_change | INTERACT | noop |
| conduit-watch | 16 | MOUSE(row=1,col=7) | coordinate center | noop | INTERACT | noop |
| conduit-watch | 24 | INTERACT | mixed | noop | MOUSE(row=33,col=33) | local_change |
| conduit-watch | 24 | MOUSE(row=61,col=30) | coordinate center | noop | MOUSE(row=33,col=33) | local_change |
| conduit-watch | 24 | MOUSE(row=1,col=1) | coordinate center | noop | MOUSE(row=33,col=33) | local_change |
| conduit-watch | 32 | INTERACT | mixed | local_change | INTERACT | local_change |
| conduit-watch | 32 | MOUSE(row=61,col=31) | coordinate center | noop | INTERACT | local_change |
| conduit-watch | 32 | MOUSE(row=39,col=29) | coordinate center | noop | INTERACT | local_change |
| conduit-watch | 48 | INTERACT | mixed | noop | MOUSE(row=25,col=21) | local_change |
| conduit-watch | 48 | MOUSE(row=61,col=31) | coordinate center | noop | MOUSE(row=25,col=21) | local_change |
| conduit-watch | 48 | MOUSE(row=17,col=29) | coordinate center | noop | MOUSE(row=25,col=21) | local_change |
| conduit-watch | 64 | INTERACT | mixed | local_change | INTERACT | local_change |
| conduit-watch | 64 | MOUSE(row=61,col=31) | coordinate center | noop | INTERACT | local_change |
| conduit-watch | 64 | MOUSE(row=33,col=29) | coordinate center | noop | INTERACT | local_change |
| conduit-watch | 64 | MOUSE(row=25,col=21) | coordinate center | noop | INTERACT | local_change |
| convoy-in-the-fog | 8 | INTERACT | changes | local_change | INTERACT | local_change |
| convoy-in-the-fog | 8 | MOUSE(row=15,col=41) | coordinate center | local_change | INTERACT | local_change |
| convoy-in-the-fog | 8 | MOUSE(row=63,col=19) | coordinate center | local_change | INTERACT | local_change |
| convoy-in-the-fog | 8 | MOUSE(row=5,col=36) | coordinate center | local_change | INTERACT | local_change |
| convoy-in-the-fog | 16 | INTERACT | changes | local_change | INTERACT | local_change |
| convoy-in-the-fog | 16 | MOUSE(row=11,col=41) | coordinate center | local_change | INTERACT | local_change |
| convoy-in-the-fog | 16 | MOUSE(row=63,col=24) | coordinate center | local_change | INTERACT | local_change |
| convoy-in-the-fog | 16 | MOUSE(row=20,col=49) | coordinate center | local_change | INTERACT | local_change |
| convoy-in-the-fog | 24 | INTERACT | changes | local_change | INTERACT | local_change |
| convoy-in-the-fog | 24 | MOUSE(row=15,col=41) | coordinate center | local_change | INTERACT | local_change |
| convoy-in-the-fog | 24 | MOUSE(row=22,col=32) | coordinate center | local_change | INTERACT | local_change |
| convoy-in-the-fog | 24 | MOUSE(row=63,col=12) | coordinate center | local_change | INTERACT | local_change |
| convoy-in-the-fog | 32 | INTERACT | mixed | local_change | MOUSE(row=30,col=26) | local_change |
| convoy-in-the-fog | 32 | MOUSE(row=41,col=27) | coordinate center | local_change | MOUSE(row=30,col=26) | local_change |
| convoy-in-the-fog | 32 | MOUSE(row=63,col=22) | coordinate center | local_change | MOUSE(row=30,col=26) | local_change |
| convoy-in-the-fog | 32 | MOUSE(row=33,col=33) | coordinate center | local_change | MOUSE(row=30,col=26) | local_change |
| convoy-in-the-fog | 48 | INTERACT | mixed | local_change | INTERACT | local_change |
| convoy-in-the-fog | 48 | MOUSE(row=41,col=27) | coordinate center | local_change | INTERACT | local_change |
| convoy-in-the-fog | 48 | MOUSE(row=63,col=19) | coordinate center | local_change | INTERACT | local_change |
| convoy-in-the-fog | 48 | MOUSE(row=53,col=30) | coordinate center | local_change | INTERACT | local_change |
| convoy-in-the-fog | 64 | INTERACT | mixed | local_change | MOUSE(row=10,col=30) | local_change |
| convoy-in-the-fog | 64 | MOUSE(row=21,col=25) | coordinate center | local_change | MOUSE(row=10,col=30) | local_change |
| convoy-in-the-fog | 64 | MOUSE(row=63,col=19) | coordinate center | local_change | MOUSE(row=10,col=30) | local_change |
| convoy-in-the-fog | 64 | MOUSE(row=13,col=37) | coordinate center | local_change | MOUSE(row=10,col=30) | local_change |
| core-ward-phase-gates | 8 | INTERACT | changes | local_change | INTERACT | local_change |
| core-ward-phase-gates | 8 | MOUSE(row=31,col=31) | coordinate center | noop | INTERACT | local_change |
| core-ward-phase-gates | 8 | MOUSE(row=35,col=24) | coordinate center | noop | INTERACT | local_change |
| core-ward-phase-gates | 16 | INTERACT | changes | local_change | INTERACT | local_change |
| core-ward-phase-gates | 16 | MOUSE(row=33,col=31) | coordinate center | noop | INTERACT | local_change |
| core-ward-phase-gates | 16 | MOUSE(row=42,col=8) | coordinate center | local_change | INTERACT | local_change |
| core-ward-phase-gates | 24 | INTERACT | changes | local_change | INTERACT | local_change |
| core-ward-phase-gates | 24 | MOUSE(row=33,col=31) | coordinate center | local_change | INTERACT | local_change |
| core-ward-phase-gates | 32 | INTERACT | changes | local_change | INTERACT | local_change |
| core-ward-phase-gates | 32 | MOUSE(row=31,col=33) | coordinate center | local_change | INTERACT | local_change |
| core-ward-phase-gates | 32 | MOUSE(row=34,col=8) | coordinate center | local_change | INTERACT | local_change |
| core-ward-phase-gates | 48 | INTERACT | changes | local_change | INTERACT | local_change |
| core-ward-phase-gates | 48 | MOUSE(row=37,col=41) | coordinate center | noop | INTERACT | local_change |
| core-ward-phase-gates | 48 | MOUSE(row=30,col=8) | coordinate center | local_change | INTERACT | local_change |
| core-ward-phase-gates | 48 | MOUSE(row=48,col=8) | coordinate center | local_change | INTERACT | local_change |
| core-ward-phase-gates | 64 | INTERACT | changes | local_change | MOUSE(row=35,col=7) | local_change |
| core-ward-phase-gates | 64 | MOUSE(row=37,col=41) | coordinate center | noop | MOUSE(row=35,col=7) | local_change |
| core-ward-phase-gates | 64 | MOUSE(row=36,col=8) | coordinate center | local_change | MOUSE(row=35,col=7) | local_change |
| echo-quilt | 8 | INTERACT | untried | local_change | LEFT | local_change |
| echo-quilt | 8 | RIGHT | changes | local_change | LEFT | local_change |
| echo-quilt | 8 | LEFT | changes | local_change | LEFT | local_change |
| echo-quilt | 16 | DOWN | changes | local_change | UP | local_change |
| echo-quilt | 16 | RIGHT | changes | local_change | UP | local_change |
| echo-quilt | 16 | LEFT | changes | local_change | UP | local_change |
| echo-quilt | 24 | RIGHT | changes | local_change | DOWN | local_change |
| echo-quilt | 24 | DOWN | changes | local_change | DOWN | local_change |
| echo-quilt | 24 | UP | changes | local_change | DOWN | local_change |
| echo-quilt | 32 | RIGHT | changes | local_change | RIGHT | local_change |
| echo-quilt | 32 | DOWN | changes | local_change | RIGHT | local_change |
| echo-quilt | 32 | UP | changes | local_change | RIGHT | local_change |
| echo-quilt | 48 | RIGHT | mixed | local_change | DOWN | global_change |
| echo-quilt | 48 | UP | changes | local_change | DOWN | global_change |
| echo-quilt | 48 | INTERACT | changes | local_change | DOWN | global_change |
| echo-quilt | 64 | RIGHT | mixed | local_change | INTERACT | local_change |
| echo-quilt | 64 | UP | mixed | local_change | INTERACT | local_change |
| echo-quilt | 64 | DOWN | mixed | local_change | INTERACT | local_change |
| key-strip-rover | 8 | UP | inferred d=[-4, 0] | local_change | LEFT | local_change |
| key-strip-rover | 8 | LEFT | changes | local_change | LEFT | local_change |
| key-strip-rover | 8 | RIGHT | changes | local_change | LEFT | local_change |
| key-strip-rover | 16 | LEFT | changes | local_change | DOWN | local_change |
| key-strip-rover | 16 | DOWN | changes | local_change | DOWN | local_change |
| key-strip-rover | 16 | RIGHT | changes | local_change | DOWN | local_change |
| key-strip-rover | 24 | RIGHT | changes | local_change | RIGHT | local_change |
| key-strip-rover | 24 | LEFT | changes | local_change | RIGHT | local_change |
| key-strip-rover | 24 | DOWN | changes | noop | RIGHT | local_change |
| key-strip-rover | 32 | RIGHT | changes | noop | DOWN | global_change |
| key-strip-rover | 32 | DOWN | changes | global_change | DOWN | global_change |
| key-strip-rover | 32 | LEFT | changes | noop | DOWN | global_change |
| key-strip-rover | 48 | UP | untried | local_change | DOWN | local_change |
| key-strip-rover | 48 | DOWN | mixed | local_change | DOWN | local_change |
| key-strip-rover | 48 | RIGHT | changes | noop | DOWN | local_change |
| key-strip-rover | 64 | DOWN | mixed | local_change | LEFT | local_change |
| key-strip-rover | 64 | RIGHT | changes | local_change | LEFT | local_change |
| key-strip-rover | 64 | LEFT | changes | local_change | LEFT | local_change |
| lantern-path-parity-trace | 8 | UP | inferred d=[-4, 0] | local_change | LEFT | local_change |
| lantern-path-parity-trace | 8 | RIGHT | changes | local_change | LEFT | local_change |
| lantern-path-parity-trace | 8 | DOWN | changes | local_change | LEFT | local_change |
| lantern-path-parity-trace | 16 | LEFT | changes | local_change | LEFT | local_change |
| lantern-path-parity-trace | 16 | RIGHT | changes | local_change | LEFT | local_change |
| lantern-path-parity-trace | 16 | DOWN | changes | local_change | LEFT | local_change |
| lantern-path-parity-trace | 24 | LEFT | changes | local_change | UP | local_change |
| lantern-path-parity-trace | 24 | UP | changes | local_change | UP | local_change |
| lantern-path-parity-trace | 24 | RIGHT | changes | local_change | UP | local_change |
| lantern-path-parity-trace | 32 | LEFT | changes | local_change | UP | local_change |
| lantern-path-parity-trace | 32 | UP | changes | local_change | UP | local_change |
| lantern-path-parity-trace | 32 | DOWN | changes | local_change | UP | local_change |
| lantern-path-parity-trace | 48 | DOWN | mixed | local_change | DOWN | local_change |
| lantern-path-parity-trace | 48 | LEFT | changes | local_change | DOWN | local_change |
| lantern-path-parity-trace | 48 | UP | changes | local_change | DOWN | local_change |
| lantern-path-parity-trace | 64 | DOWN | mixed | local_change | UP | local_change |
| lantern-path-parity-trace | 64 | RIGHT | changes | local_change | UP | local_change |
| lantern-path-parity-trace | 64 | LEFT | changes | local_change | UP | local_change |
| pump-flow-match-glow | 8 | LEFT | inferred d=[0, -4] | local_change | RIGHT | local_change |
| pump-flow-match-glow | 8 | RIGHT | changes | local_change | RIGHT | local_change |
| pump-flow-match-glow | 8 | UP | changes | local_change | RIGHT | local_change |
| pump-flow-match-glow | 16 | RIGHT | changes | local_change | LEFT | local_change |
| pump-flow-match-glow | 16 | UP | changes | local_change | LEFT | local_change |
| pump-flow-match-glow | 16 | INTERACT | changes | noop | LEFT | local_change |
| pump-flow-match-glow | 24 | RIGHT | changes | local_change | UP | local_change |
| pump-flow-match-glow | 24 | UP | changes | local_change | UP | local_change |
| pump-flow-match-glow | 24 | INTERACT | changes | noop | UP | local_change |
| pump-flow-match-glow | 32 | RIGHT | changes | local_change | INTERACT | local_change |
| pump-flow-match-glow | 32 | UP | changes | local_change | INTERACT | local_change |
| pump-flow-match-glow | 32 | INTERACT | changes | local_change | INTERACT | local_change |
| pump-flow-match-glow | 48 | LEFT | changes | local_change | RIGHT | local_change |
| pump-flow-match-glow | 48 | RIGHT | changes | local_change | RIGHT | local_change |
| pump-flow-match-glow | 48 | UP | changes | local_change | RIGHT | local_change |
| pump-flow-match-glow | 64 | INTERACT | mixed | noop | UP | local_change |
| pump-flow-match-glow | 64 | LEFT | changes | local_change | UP | local_change |
| pump-flow-match-glow | 64 | RIGHT | changes | local_change | UP | local_change |
| pump-phase-time-echo | 8 | MOUSE(row=33,col=41) | coordinate center | local_change | MOUSE(row=32,col=40) | local_change |
| pump-phase-time-echo | 16 | MOUSE(row=0,col=23) | coordinate center | local_change | MOUSE(row=56,col=16) | local_change |
| pump-phase-time-echo | 24 | MOUSE(row=0,col=31) | coordinate center | local_change | MOUSE(row=44,col=40) | local_change |
| pump-phase-time-echo | 24 | MOUSE(row=45,col=29) | coordinate center | local_change | MOUSE(row=44,col=40) | local_change |
| pump-phase-time-echo | 32 | MOUSE(row=0,col=31) | coordinate center | local_change | MOUSE(row=20,col=52) | local_change |
| pump-phase-time-echo | 32 | MOUSE(row=21,col=5) | coordinate center | local_change | MOUSE(row=20,col=52) | local_change |
| pump-phase-time-echo | 48 | MOUSE(row=0,col=31) | coordinate center | local_change | MOUSE(row=44,col=52) | local_change |
| pump-phase-time-echo | 48 | MOUSE(row=45,col=29) | coordinate center | local_change | MOUSE(row=44,col=52) | local_change |
| pump-phase-time-echo | 64 | MOUSE(row=0,col=31) | coordinate center | local_change | MOUSE(row=8,col=4) | local_change |
| pump-phase-time-echo | 64 | MOUSE(row=9,col=5) | coordinate center | local_change | MOUSE(row=8,col=4) | local_change |
| seamlock | 8 | MOUSE(row=60,col=31) | coordinate center | local_change | MOUSE(row=6,col=2) | local_change |
| seamlock | 8 | MOUSE(row=1,col=31) | coordinate center | local_change | MOUSE(row=6,col=2) | local_change |
| seamlock | 8 | MOUSE(row=7,col=19) | coordinate center | local_change | MOUSE(row=6,col=2) | local_change |
| seamlock | 16 | MOUSE(row=60,col=31) | coordinate center | local_change | MOUSE(row=6,col=2) | local_change |
| seamlock | 16 | MOUSE(row=1,col=30) | coordinate center | local_change | MOUSE(row=6,col=2) | local_change |
| seamlock | 16 | MOUSE(row=21,col=39) | coordinate center | local_change | MOUSE(row=6,col=2) | local_change |
| seamlock | 24 | MOUSE(row=60,col=31) | coordinate center | local_change | MOUSE(row=14,col=2) | local_change |
| seamlock | 24 | MOUSE(row=1,col=30) | coordinate center | local_change | MOUSE(row=14,col=2) | local_change |
| seamlock | 32 | MOUSE(row=60,col=31) | coordinate center | local_change | MOUSE(row=22,col=2) | local_change |
| seamlock | 32 | MOUSE(row=1,col=30) | coordinate center | local_change | MOUSE(row=22,col=2) | local_change |
| seamlock | 32 | MOUSE(row=7,col=31) | coordinate center | local_change | MOUSE(row=22,col=2) | local_change |
| seamlock | 48 | MOUSE(row=60,col=31) | coordinate center | local_change | MOUSE(row=6,col=2) | local_change |
| seamlock | 48 | MOUSE(row=1,col=30) | coordinate center | local_change | MOUSE(row=6,col=2) | local_change |
| seamlock | 48 | MOUSE(row=9,col=51) | coordinate center | local_change | MOUSE(row=6,col=2) | local_change |
| seamlock | 64 | MOUSE(row=60,col=31) | coordinate center | local_change | MOUSE(row=6,col=18) | local_change |
| seamlock | 64 | MOUSE(row=1,col=30) | coordinate center | local_change | MOUSE(row=6,col=18) | local_change |
| seamlock | 64 | MOUSE(row=23,col=17) | coordinate center | local_change | MOUSE(row=6,col=18) | local_change |
| tidegate-mosaic | 8 | MOUSE(row=35,col=31) | coordinate center | noop | MOUSE(row=10,col=4) | local_change |
| tidegate-mosaic | 8 | MOUSE(row=31,col=15) | coordinate center | noop | MOUSE(row=10,col=4) | local_change |
| tidegate-mosaic | 8 | MOUSE(row=0,col=59) | coordinate center | noop | MOUSE(row=10,col=4) | local_change |
| tidegate-mosaic | 16 | ACTION7 | changes | noop | MOUSE(row=10,col=2) | local_change |
| tidegate-mosaic | 16 | MOUSE(row=35,col=31) | coordinate center | noop | MOUSE(row=10,col=2) | local_change |
| tidegate-mosaic | 16 | MOUSE(row=30,col=33) | coordinate center | noop | MOUSE(row=10,col=2) | local_change |
| tidegate-mosaic | 16 | MOUSE(row=3,col=13) | coordinate center | noop | MOUSE(row=10,col=2) | local_change |
| tidegate-mosaic | 24 | ACTION7 | changes | local_change | MOUSE(row=10,col=30) | local_change |
| tidegate-mosaic | 24 | MOUSE(row=35,col=31) | coordinate center | noop | MOUSE(row=10,col=30) | local_change |
| tidegate-mosaic | 24 | MOUSE(row=37,col=39) | coordinate center | noop | MOUSE(row=10,col=30) | local_change |
| tidegate-mosaic | 24 | MOUSE(row=3,col=15) | coordinate center | noop | MOUSE(row=10,col=30) | local_change |
| tidegate-mosaic | 32 | ACTION7 | changes | local_change | MOUSE(row=10,col=42) | local_change |
| tidegate-mosaic | 32 | MOUSE(row=35,col=31) | coordinate center | noop | MOUSE(row=10,col=42) | local_change |
| tidegate-mosaic | 32 | MOUSE(row=31,col=27) | coordinate center | noop | MOUSE(row=10,col=42) | local_change |
| tidegate-mosaic | 32 | MOUSE(row=3,col=27) | coordinate center | noop | MOUSE(row=10,col=42) | local_change |
| tidegate-mosaic | 48 | ACTION7 | changes | local_change | ACTION7 | local_change |
| tidegate-mosaic | 48 | MOUSE(row=35,col=31) | coordinate center | noop | ACTION7 | local_change |
| tidegate-mosaic | 48 | MOUSE(row=31,col=25) | coordinate center | noop | ACTION7 | local_change |
| tidegate-mosaic | 48 | MOUSE(row=3,col=7) | coordinate center | noop | ACTION7 | local_change |
| twin-signal-rendezvous | 8 | DOWN | inferred d=[4, 0] | noop | LEFT | local_change |
| twin-signal-rendezvous | 8 | RIGHT | inferred d=[0, 4] | local_change | LEFT | local_change |
| twin-signal-rendezvous | 8 | UP | changes | noop | LEFT | local_change |
| twin-signal-rendezvous | 16 | DOWN | inferred d=[4, 0] | local_change | UP | local_change |
| twin-signal-rendezvous | 16 | RIGHT | inferred d=[0, 4] | local_change | UP | local_change |
| twin-signal-rendezvous | 16 | UP | changes | local_change | UP | local_change |
| twin-signal-rendezvous | 24 | DOWN | inferred d=[4, 0] | local_change | UP | local_change |
| twin-signal-rendezvous | 24 | RIGHT | untried | local_change | UP | local_change |
| twin-signal-rendezvous | 24 | LEFT | mixed | local_change | UP | local_change |
| twin-signal-rendezvous | 32 | DOWN | inferred d=[4, 0] | local_change | DOWN | local_change |
| twin-signal-rendezvous | 32 | RIGHT | untried | local_change | DOWN | local_change |
| twin-signal-rendezvous | 32 | LEFT | mixed | local_change | DOWN | local_change |
| twin-signal-rendezvous | 48 | RIGHT | untried | local_change | UP | local_change |
| twin-signal-rendezvous | 48 | LEFT | mixed | local_change | UP | local_change |
| twin-signal-rendezvous | 48 | UP | changes | local_change | UP | local_change |
| twin-signal-rendezvous | 64 | RIGHT | inferred d=[0, 4] | local_change | INTERACT | local_change |
| twin-signal-rendezvous | 64 | LEFT | changes | local_change | INTERACT | local_change |
| twin-signal-rendezvous | 64 | UP | changes | local_change | INTERACT | local_change |

Real-engine OOD evidence for operator action effects; not a hidden ARC-AGI-3 score estimate.
