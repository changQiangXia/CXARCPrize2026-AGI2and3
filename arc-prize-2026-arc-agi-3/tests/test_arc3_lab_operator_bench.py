"""Tests for guarded exact-shape operator benchmark execution."""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from src.arc3_lab.operator_bench import (
    OperatorBenchError,
    build_operator_manifest,
    execute_operator_benchmarks,
    parse_gdn_replayssm_output,
)


def _repo(root: Path) -> Path:
    files = [
        "benchmark/kernels/attention/bench_gdn_replayssm_decode.py",
        "test/registered/kernels/benchmark/attention/bench_qsa_indexer.py",
        "test/registered/kernels/benchmark/mamba/bench_causal_conv1d.py",
    ]
    for relative in files:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("print('ok')\n", encoding="utf-8")
    return root


class OperatorBenchTests(unittest.TestCase):
    def test_manifest_uses_exact_gdn_shape_and_is_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            repo = _repo(Path(temp))
            manifest = build_operator_manifest(
                repo,
                python_executable="/venv/bin/python",
            )
        self.assertEqual(manifest["status"], "dry_run")
        gdn = manifest["cases"][0]
        command = gdn["command"]
        self.assertIn("48", command)
        self.assertIn("10", command)
        self.assertIn("--batch-sizes", command)

    def test_execute_is_blocked_before_subprocess_when_gpu_is_busy(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)

            def fail_if_called(*args, **kwargs):
                self.fail("runner must not be called while the GPU is busy")

            with self.assertRaises(OperatorBenchError):
                execute_operator_benchmarks(
                    _repo(root / "repo"),
                    root / "out",
                    gate=lambda **kwargs: {
                        "ok": False,
                        "blockers": ["ARC2 active"],
                    },
                    runner=fail_if_called,
                )

    def test_execute_captures_logs_after_gate_passes(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)

            def runner(command, **kwargs):
                gdn = "bench_gdn_replayssm_decode.py" in command[1]
                stdout = (
                    "B=10  packed=0.4000 ms\n"
                    "    L=16   replay=0.3200 ms  speedup=1.25x  "
                    "state-traffic=1.06x\n"
                    if gdn
                    else "benchmark ok\n"
                )
                return subprocess.CompletedProcess(
                    command,
                    0,
                    stdout=stdout,
                    stderr="",
                )

            manifest = execute_operator_benchmarks(
                _repo(root / "repo"),
                root / "out",
                gate=lambda **kwargs: {"ok": True, "blockers": []},
                runner=runner,
            )
            self.assertEqual(manifest["status"], "completed")
            self.assertTrue(
                (
                    root
                    / "out"
                    / "gdn_replayssm_decode_b10"
                    / "stdout.log"
                ).is_file()
            )
            self.assertTrue(
                (root / "out" / "benchmark_manifest.json").is_file()
            )

    def test_gdn_speedup_output_is_parsed(self) -> None:
        output = (
            "GDN ReplaySSM decode microbench\n"
            "B=10  packed=0.4000 ms\n"
            "    L=8    replay=0.3200 ms  speedup=1.25x  "
            "state-traffic=1.12x\n"
        )
        parsed = parse_gdn_replayssm_output(output)
        self.assertEqual(parsed["batches"][0]["batch"], 10)
        self.assertAlmostEqual(
            parsed["batches"][0]["replay"][0]["speedup"],
            1.25,
        )


if __name__ == "__main__":
    unittest.main()
