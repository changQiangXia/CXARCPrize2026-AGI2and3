"""Tests for fail-closed GPU experiment availability checks."""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from src.arc3_lab.gpu_gate import check_gpu_gate


class GpuGateTests(unittest.TestCase):
    def _runner(self, app_row: str, used_mib: int = 0):
        def run(command, **kwargs):
            query = " ".join(command)
            if "query-gpu=" in query:
                output = (
                    f"0, NVIDIA Test GPU, 8.9, {used_mib}, 32768\n"
                )
            else:
                output = app_row
            return subprocess.CompletedProcess(
                command,
                0,
                stdout=output,
                stderr="",
            )

        return run

    def test_live_compute_process_and_memory_block(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            report = check_gpu_gate(
                runner=self._runner(
                    "48579, python, 14000\n",
                    used_mib=14000,
                ),
                proc_root=Path(temp),
            )
        self.assertFalse(report["ok"])
        self.assertEqual(len(report["compute_applications"]), 1)
        self.assertGreaterEqual(len(report["blockers"]), 2)

    def test_live_arc2_process_blocks_even_when_memory_is_low(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            proc = Path(temp) / "123"
            proc.mkdir()
            (proc / "cmdline").write_bytes(
                b"python\0/work/arc-prize-2026-arc-agi-2/train.py\0"
            )

            def run(command, **kwargs):
                if "query-gpu=" in " ".join(command):
                    output = "0, NVIDIA Test GPU, 8.9, 0, 32768\n"
                else:
                    output = ""
                return subprocess.CompletedProcess(
                    command, 0, stdout=output, stderr=""
                )

            report = check_gpu_gate(runner=run, proc_root=Path(temp))
        self.assertFalse(report["ok"])
        self.assertEqual(report["arc2_pids"], [123])

    def test_idle_gpu_passes(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            report = check_gpu_gate(
                runner=self._runner(""),
                proc_root=Path(temp),
            )
        self.assertTrue(report["ok"])
        self.assertEqual(report["blockers"], [])


if __name__ == "__main__":
    unittest.main()
