# ARC3 Memory V3 Adaptive Floor Semantic Compaction

- Kernel: `intoxicatinglips/arc3-memory-v3-adaptive-floor-semantic-compaction`
- Control:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-dead-reasoning`
- Control notebook SHA-256:
  `e07a151ab2138daf804983db82ae61e3d82e1f66bd0f01445a99b77a3162c80e`
- Treatment: 8,192-token rolling summary interval
- Drain may stop at a summary checkpoint
- Summary does not immediately replace all history
- Summary thinking is disabled; output cap is frozen at 12,288 tokens
- H58 dead-reasoning repair remains byte-exact
- No model, scheduler, vision, guard, or gameplay-policy change
- No push, remote dev, or competition submission is authorized

Motivation: public discussion `752191` reports a 9.24 to 63.08 mean
RHAE change when summary compaction replaced direct truncation on four
public games. That evidence is single-run and uses another model, so
this candidate treats summaries as a pre-registered experiment rather
than a confirmed gain. The frozen harness already implements the
mechanism and the adaptive context controller already emits the drain
signals it uses.
