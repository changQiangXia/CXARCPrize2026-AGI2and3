"""Tests for offline serving-log profiling."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.arc3_lab.serving_profile import (
    ProfileError,
    compare_serving_profiles,
    profile_serve_log,
    render_comparison_markdown,
    render_profile_markdown,
    summarize_benchmark,
    summarize_request_logs,
)


class ServingProfileTests(unittest.TestCase):
    def test_profile_extracts_cache_decode_and_action_shares(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            serve = root / "serve.log"
            serve.write_text(
                "\n".join(
                    [
                        "Prefill batch, #new-seq: 1, #new-token: 20, "
                        "#cached-token: 80, full token usage: 0.10, "
                        "mamba usage: 0.20, #running-req: 2, #queue-req: 0, "
                        "#pending-token: 0, cuda graph: False, "
                        "input throughput (token/s): 1000.00",
                        "Decode batch, #running-req: 3, #full token: 300, "
                        "full token usage: 0.10, mamba num: 12, "
                        "mamba usage: 0.20, accept len: 2.50, "
                        "accept rate: 0.50, cuda graph: True, "
                        "gen throughput (token/s): 400.00, #queue-req: 0",
                        "Decode batch, #running-req: 10, #full token: 1000, "
                        "full token usage: 0.30, mamba num: 40, "
                        "mamba usage: 0.50, accept len: 3.00, "
                        "accept rate: 0.75, cuda graph: True, "
                        "gen throughput (token/s): 800.00, #queue-req: 0",
                        "ReqTimeStats(rid=r1, input_len=100, "
                        "cached_input_len=80, output_len=20, attempts=0, "
                        "type=unified): queue_duration=1.00ms, "
                        "initial_prefill_elapsed=20.00ms, "
                        "post_prefill_elapsed=79.00ms, "
                        "forward_duration=100.00ms",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            benchmark = root / "benchmark.json"
            benchmark.write_text(
                json.dumps(
                    {
                        "start_time": "2026-01-01T00:00:00",
                        "end_time": "2026-01-01T00:00:10",
                        "game_runs": [
                            {
                                "history": [
                                    {
                                        "generated_tokens": 0,
                                        "wallclock_seconds": 0.1,
                                    },
                                    {
                                        "generated_tokens": 100,
                                        "wallclock_seconds": 9.1,
                                    },
                                ]
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            report = profile_serve_log(
                serve,
                benchmark=benchmark,
                configured_graph_bs=[1, 2, 4, 7, 8, 9, 10],
            )
            markdown = render_profile_markdown(report)

        self.assertAlmostEqual(report["requests"]["cache_hit_rate"], 0.8)
        self.assertAlmostEqual(
            report["optimization_budget"][
                "initial_prefill_share_of_forward"
            ],
            0.2,
        )
        self.assertEqual(
            report["cuda_graph_shapes"]["observed_not_configured"],
            [3],
        )
        self.assertEqual(
            report["cuda_graph_shapes"][
                "sample_routes_to_capture_shape"
            ]["3->4"],
            1,
        )
        self.assertEqual(report["benchmark"]["model_calls"], 1)
        self.assertEqual(report["benchmark"]["zero_token_actions"], 1)
        self.assertAlmostEqual(
            report["benchmark"]["model_call_share_of_action_wallclock"],
            9.0 / 9.1,
        )
        self.assertIn("Serving Profile", markdown)

    def test_request_usage_reports_image_and_cache_shares(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "game_p0_requests.jsonl"
            path.write_text(
                json.dumps({"event": "request", "messages": []})
                + "\n"
                + json.dumps(
                    {
                        "event": "response",
                        "finish_reason": "length",
                        "usage": {
                            "prompt_tokens": 100,
                            "completion_tokens": 20,
                            "reasoning_tokens": 5,
                            "prompt_tokens_details": {
                                "cached_tokens": 80,
                                "image_tokens": 25,
                            },
                        },
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            report = summarize_request_logs([path])
        self.assertEqual(report["responses_with_usage"], 1)
        self.assertEqual(report["prompt_tokens"], 100)
        self.assertAlmostEqual(
            report["prompt_token_shares"]["cached_input"],
            0.8,
        )
        self.assertAlmostEqual(
            report["prompt_token_shares"]["image"],
            0.25,
        )
        self.assertAlmostEqual(
            report["reasoning_share_of_completion"],
            0.25,
        )
        self.assertEqual(report["finish_reasons"]["length"], 1)

    def test_benchmark_summary_uses_per_game_action_deltas(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            benchmark = Path(temp) / "benchmark.json"
            benchmark.write_text(
                json.dumps(
                    {
                        "game_runs": [
                            {
                                "history": [
                                    {
                                        "generated_tokens": 0,
                                        "wallclock_seconds": 100.0,
                                    },
                                    {
                                        "generated_tokens": 50,
                                        "wallclock_seconds": 104.0,
                                    },
                                ]
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            report = summarize_benchmark(benchmark)
        self.assertAlmostEqual(report["action_wallclock_seconds"], 104.0)
        self.assertAlmostEqual(
            report["model_call_share_of_action_wallclock"],
            4.0 / 104.0,
        )

    def test_missing_serve_log_is_explicit(self) -> None:
        with self.assertRaises(ProfileError):
            profile_serve_log(Path("/definitely/missing/serve.log"))

    def test_comparison_requires_compatible_workload(self) -> None:
        control = {
            "requests": {
                "count": 10,
                "input_tokens": 1000,
                "output_tokens": 100,
                "cache_hit_rate": 0.8,
                "forward_ms": {"sum": 1000.0},
            },
            "optimization_budget": {
                "initial_prefill_share_of_forward": 0.1,
            },
            "decode": {
                "throughput_tokens_s": {"median": 100.0, "p90": 120.0},
                "accept_length": {"median": 2.0},
            },
            "benchmark": {
                "games": 2,
                "actions": 20,
                "generated_tokens": 100,
                "action_wallclock_seconds": 20.0,
                "model_call_seconds": {"sum": 10.0},
                "model_call_tokens_per_second": {"median": 50.0},
            },
        }
        treatment = json.loads(json.dumps(control))
        treatment["requests"]["cache_hit_rate"] = 0.9
        treatment["optimization_budget"][
            "initial_prefill_share_of_forward"
        ] = 0.08
        treatment["decode"]["throughput_tokens_s"]["median"] = 120.0
        report = compare_serving_profiles(control, treatment)
        self.assertTrue(report["workload_compatible"])
        verdicts = {
            item["name"]: item["verdict"]
            for item in report["metrics"]
        }
        self.assertEqual(verdicts["cache_hit_rate"], "improved")
        self.assertEqual(verdicts["initial_prefill_share"], "improved")
        self.assertEqual(verdicts["decode_median_tokens_s"], "improved")
        self.assertIn("Serving Comparison", render_comparison_markdown(report))

        treatment["benchmark"]["actions"] = 24
        incompatible = compare_serving_profiles(control, treatment)
        self.assertFalse(incompatible["workload_compatible"])
        self.assertIn("not A/B evidence", incompatible["claim_boundary"])


if __name__ == "__main__":
    unittest.main()
