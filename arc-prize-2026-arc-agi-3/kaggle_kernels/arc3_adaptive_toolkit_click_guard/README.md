# ARC3 Adaptive Toolkit Click Guard

- Kernel: `intoxicatinglips/arc3-adaptive-toolkit-click-guard`
- Control: `intoxicatinglips/arc3-adaptive-toolkit-repeat-guard`
- Control SHA-256: `77691a8a2744d7374a5ebbcade0aea37c72ca68291d4d5da4db9650182c8dbba`
- Added: `ARC3_CLICK_COORDINATE_CAP=10`
- Scope: one Python snippet and one exact MOUSE(row,col)
- A seventh same-coordinate execution is refused before it runs
- The next snippet starts with no click counts
- Verified executor and ordinary action calls both use the guard
- No push, remote dev, or competition submission is authorized

Local event-log upper bounds for cap 10: startup-hardened dev has 1 hit group and 5 actions after the first over-cap position; adaptive-floor dev has 2 hit groups and 2 actions. This targets palette/spell-slot loops while allowing a new turn to continue.
