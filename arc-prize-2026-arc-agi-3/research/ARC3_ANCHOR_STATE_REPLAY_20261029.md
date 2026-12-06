# ARC3 expanded anchor state replay

Recorded at `2026-10-29 11:08 Asia/Shanghai`.

## Result

All 500 Tufa benchmark histories were replayed against the exact public game
environments. Every selected decision anchor now has an exact board-state
hash.

- 500/500 runs replayed without a recorded error;
- 5,998/5,998 anchors captured;
- 4,069 unique full-board state hashes;
- 1,929 repeated state rows;
- 0 level mismatches;
- 0 state hashes crossing train/validation;
- the 300 pass-0 anchors with rich event boards matched exactly:
  **300/300, 0 mismatch**;
- serial local replay time: about 70 seconds.

Machine artifacts:

- `research/ARC3_EVENT_ANCHOR_STATE_REPLAY_ALL_20261029.json`
- `research/ARC3_EVENT_ANCHOR_STATE_REPLAY_P0_20261029.json`
- `research/ARC3_EVENT_ANCHOR_STATE_REPLAY_VALIDATION_20261029.json`

Build:

```bash
PYTHONPATH=$PWD \
  external/arc-agi-parametric-25/.venv/bin/python \
  -m src.replay_arc3_event_anchor_states --scope all \
  --output research/ARC3_EVENT_ANCHOR_STATE_REPLAY_ALL_20261029.json
```

Validate:

```bash
python -m src.validate_arc3_anchor_state_replay
```

## What the duplicate count means

Each selected anchor is a useful decision-position reference. Several anchors
restore to the same 64x64 board because of:

- automatic retries from the same initial state;
- resets within the same level;
- repeated no-op or cyclic states;
- levels that share an identical opening board.

The state hash view therefore gives both a raw decision panel and a smaller
deduplicated mechanism panel. Neither view may be treated as a set of
independent games.

## Validation

The validator checks:

- 500 unique run IDs;
- 5,998 unique anchor IDs;
- every anchor has a non-null state hash and shape;
- every replayed level equals the level recorded in the anchor bank;
- all 300 rich-event anchors match their recorded boards;
- duplicate counts and unique-state counts agree with the artifact;
- no identical state hash appears in both tune and holdout.

The event-board parser has a separate regression test because action-event
boards are post-action frames: the state before action `i` is the initial board
for `i=0` and action `i-1`'s board otherwise.

## Claim boundary

These are state hashes, not model predictions or labels. A repeated state is
not a new sample. State-level comparisons must still be aggregated or
bootstrapped by game cluster, and all conclusions must be checked separately
for the 17-game tune split and 8-game locked holdout.
