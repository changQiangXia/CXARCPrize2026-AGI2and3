from __future__ import annotations

import unittest

import numpy as np

from src.audit_arc3_parametric_tree_ood import _interior_change


class ParametricTreeOODTests(unittest.TestCase):
    def test_border_only_change_is_not_interior_effect(self) -> None:
        before = np.zeros((16, 16), dtype=np.int16)
        border = before.copy()
        border[0, 0] = 2
        interior = before.copy()
        interior[8, 8] = 2
        self.assertFalse(_interior_change(before, border))
        self.assertTrue(_interior_change(before, interior))

    def test_shape_change_is_interior(self) -> None:
        self.assertTrue(
            _interior_change(
                np.zeros((16, 16), dtype=np.int16),
                np.zeros((8, 8), dtype=np.int16),
            )
        )


if __name__ == "__main__":
    unittest.main()
