"""Tests for H57 public25 output auditing helpers."""

from __future__ import annotations

import unittest

from src.audit_arc3_h57_public25_eval import _bootstrap_ci


class H57Public25AuditTests(unittest.TestCase):
    def test_bootstrap_ci_is_deterministic_and_positive(self) -> None:
        first = _bootstrap_ci([1.0] * 25, iterations=1000, seed=3)
        second = _bootstrap_ci([1.0] * 25, iterations=1000, seed=3)
        self.assertEqual(first, second)
        self.assertEqual(first, (1.0, 1.0))

    def test_bootstrap_ci_contains_zero_for_mixed_noise(self) -> None:
        low, high = _bootstrap_ci(
            [-2.0, -1.0, 0.0, 1.0, 2.0],
            iterations=4000,
            seed=3,
        )
        self.assertLess(low, 0.0)
        self.assertGreater(high, 0.0)


if __name__ == "__main__":
    unittest.main()
