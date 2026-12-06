from __future__ import annotations

import unittest

import numpy as np

from src.audit_arc3_budget_sensor import (
    _longest_color_runs,
    estimate_remaining_actions,
    longest_run,
    pick_counter_track,
    scan_counter_tracks,
)


def _countdown_frames(
    counts: tuple[int, ...],
    *,
    row: int = 14,
    color: int = 7,
    size: int = 16,
) -> list[np.ndarray]:
    frames = []
    for count in counts:
        frame = np.zeros((size, size), dtype=np.int16)
        frame[row, 1 : 1 + count] = color
        if count < size - 2:
            frame[row, 1 + count : size - 1] = 2
        frames.append(frame)
    return frames


class BudgetSensorTests(unittest.TestCase):
    def test_longest_run_is_contiguous(self) -> None:
        self.assertEqual(longest_run([7, 7, 1, 7, 7, 7, 7], 7), 4)
        self.assertEqual(longest_run([1, 2, 1, 1], 7), 0)
        runs = _longest_color_runs(
            np.asarray([[7, 7, 1, 7], [7, 7, 7, 7]], dtype=np.int16)
        )
        np.testing.assert_array_equal(runs[:, 7], [2, 4])

    def test_shrinking_edge_bar_is_detected(self) -> None:
        frames = _countdown_frames((12, 11, 10, 9, 8, 7))
        tracks = scan_counter_tracks(frames)
        self.assertTrue(tracks)
        self.assertEqual(tracks[0].orientation, "row")
        self.assertEqual(tracks[0].side, "bottom")
        self.assertTrue(any(track.color == 7 for track in tracks))

    def test_estimator_returns_near_remaining_actions(self) -> None:
        frames = _countdown_frames(tuple(range(16, 6, -1)))
        estimate = estimate_remaining_actions(frames[:8])
        self.assertIsNotNone(estimate)
        assert estimate is not None
        self.assertEqual(estimate["observed_actions"], 7)
        self.assertLessEqual(abs(estimate["remaining_actions"] - 9), 1)
        self.assertGreater(estimate["confidence"], 0.5)

    def test_quantised_two_and_three_pixel_steps_are_supported(self) -> None:
        counts = (24, 22, 19, 17, 14, 12, 9, 7, 4, 2)
        frames = _countdown_frames(counts, row=30, size=32)
        estimate = estimate_remaining_actions(frames[:8])
        self.assertIsNotNone(estimate)
        assert estimate is not None
        self.assertEqual(estimate["track"]["quantum"], 2)
        self.assertLessEqual(abs(estimate["remaining_actions"] - 3), 1)

    def test_static_bar_is_not_a_counter(self) -> None:
        frames = _countdown_frames((12, 12, 12, 12, 12, 12))
        self.assertEqual(scan_counter_tracks(frames), [])

    def test_scattered_cells_are_not_a_bar(self) -> None:
        frames = []
        for count in (12, 11, 10, 9, 8):
            frame = np.zeros((16, 16), dtype=np.int16)
            positions = np.linspace(0, 14, count, dtype=int)
            positions = np.unique(positions)
            frame[14, positions[::2]] = 7
            frames.append(frame)
        self.assertEqual(scan_counter_tracks(frames), [])

    def test_increasing_bar_is_not_reported_as_the_shrinking_colour(self) -> None:
        frames = []
        for count in (2, 4, 6, 8, 10):
            frame = np.zeros((16, 16), dtype=np.int16)
            frame[14, 1 : 1 + count] = 7
            frames.append(frame)
        track = pick_counter_track(frames)
        self.assertIsNotNone(track)
        assert track is not None
        self.assertNotEqual(track.color, 7)

    def test_too_short_prefix_has_no_estimate(self) -> None:
        frames = _countdown_frames((9, 8, 7))
        self.assertEqual(scan_counter_tracks(frames), [])
        self.assertIsNone(estimate_remaining_actions(frames))


if __name__ == "__main__":
    unittest.main()
