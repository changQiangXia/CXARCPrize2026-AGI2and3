"""Tests for ARC2 LoRA adapter averaging."""

from __future__ import annotations

import unittest

import torch

from src.merge_arc2_lora_adapters import weighted_average


class MergeArc2LoraAdaptersTests(unittest.TestCase):
    def test_weighted_average(self) -> None:
        first = {
            "a": torch.tensor([1.0, 3.0]),
            "b": torch.tensor([[2.0]]),
        }
        second = {
            "a": torch.tensor([3.0, 7.0]),
            "b": torch.tensor([[6.0]]),
        }
        merged = weighted_average([first, second], [1.0, 3.0])
        self.assertTrue(torch.equal(merged["a"], torch.tensor([2.5, 6.0])))
        self.assertTrue(torch.equal(merged["b"], torch.tensor([[5.0]])))

    def test_rejects_signature_mismatch(self) -> None:
        with self.assertRaises(ValueError):
            weighted_average(
                [
                    {"a": torch.zeros(2)},
                    {"a": torch.zeros(3)},
                ]
            )


if __name__ == "__main__":
    unittest.main()
