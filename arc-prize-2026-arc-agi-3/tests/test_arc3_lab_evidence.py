"""Tests for the queryable ARC3 evidence store."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.arc3_lab.evidence import EvidenceError, EventTimeline, write_grid_png


class EventTimelineTests(unittest.TestCase):
    def make_timeline(self, root: Path) -> EventTimeline:
        rows = [
            {
                "id": 0,
                "action_display": "RESET",
                "level": 1,
                "state": "PLAYING",
                "board": [[0, 0], [0, 0]],
            },
            {
                "id": 1,
                "action_name": "ACTION1",
                "action_display": "UP",
                "level": 1,
                "state": "PLAYING",
                "board_changed": True,
                "board": [[0, 1], [0, 0]],
                "animation_frames": [
                    [[0, 2], [0, 0]],
                    [[0, 1], [0, 0]],
                ],
            },
            {
                "id": 2,
                "action_name": "ACTION2",
                "action_display": "DOWN",
                "level": 2,
                "state": "PLAYING",
                "board_changed": False,
                "board": [[0, 1], [0, 0]],
            },
        ]
        path = root / "events.jsonl"
        path.write_text(
            "\n".join(json.dumps(row) for row in rows) + "\n",
            encoding="utf-8",
        )
        return EventTimeline.from_path(path)

    def test_animation_crop_and_pixels(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            timeline = self.make_timeline(Path(temp))
            self.assertEqual(len(timeline), 3)
            inspected = timeline.inspect(1, bbox=(0, 2, 0, 1), animated=True)
            self.assertEqual(inspected["frame_count"], 2)
            self.assertEqual(inspected["grids"][0], [[0, 2]])
            self.assertTrue(inspected["images"][0].startswith("data:image/png;base64,"))
            pixels = timeline.read_pixels(1, bbox=(1, 2, 0, 2))
            self.assertEqual(pixels["rows"], [[1], [0]])

    def test_transition_search_and_errors(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            timeline = self.make_timeline(Path(temp))
            transition = timeline.transition(1)
            self.assertEqual(transition["changed_cells"], 1)
            self.assertEqual(
                timeline.search(action="DOWN", changed=False)[0]["event"],
                2,
            )
            with self.assertRaises(EvidenceError):
                timeline.read_pixels(1, bbox=(0, 3, 0, 1))

    def test_png_export(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = write_grid_png(
                [[0, 1], [2, 3]],
                Path(temp) / "frame.png",
                scale=2,
            )
            self.assertTrue(path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))


if __name__ == "__main__":
    unittest.main()

