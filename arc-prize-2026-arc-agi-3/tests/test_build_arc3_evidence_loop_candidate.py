"""Tests for the AGI Boys cache-safe-playbook candidate builder."""

from __future__ import annotations

import ast
import unittest
import tempfile
from pathlib import Path

from src.build_arc3_composite_candidate import (
    compress_writefile_cells,
    embedded_file_source,
    source,
)
from src.build_arc3_evidence_loop_candidate import (
    EVIDENCE_LOOP_MODULE,
    _apply_startup_ka_edits,
    build,
    build_metadata,
    build_notebook,
)


class EvidenceLoopCandidateBuilderTests(unittest.TestCase):
    def test_startup_keepalive_edits_apply_once(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            solver = root / "inference" / "framework" / "solver.py"
            solver.parent.mkdir(parents=True)
            solver.write_text(
                "            self._execute_auto_reset()\n"
                "        try:\n"
                "            retry_analysis_step: int | None = None\n"
                "\ndef _model_mouse_action_data(\n",
                encoding="utf-8",
            )
            applied = _apply_startup_ka_edits(root)
            text = solver.read_text(encoding="utf-8")
            self.assertEqual(len(applied), 2)
            self.assertEqual(text.count("_start_startup_keepalive"), 2)
            self.assertIn("def _startup_warmup_reset", text)
            with self.assertRaises(RuntimeError):
                _apply_startup_ka_edits(root)

    def test_treatment_defaults_to_agi_cache(self) -> None:
        notebook = build_notebook("treatment")
        text = "\n".join(source(cell) for cell in notebook["cells"])
        self.assertIn(
            '_profile_os.environ.get("ARC3_COMPOSITE_PROFILE", '
            '"agi_cache")',
            text,
        )
        self.assertIn('"ARC3_EPISODIC_MEMORY": "1"', text)
        self.assertIn('"ARC3_EVIDENCE_LOOP": "1"', text)
        self.assertIn(
            '"ARC3_EPISODIC_MAX_PROMPT_CHARS": "1220"',
            text,
        )
        self.assertIn(
            '"ARC3_EVIDENCE_LOOP_ACTIVE_DELTA": "1"',
            text,
        )
        self.assertIn('"ARC3_EPISODIC_EFFECT_DIGEST": "1"', text)
        self.assertIn(
            '"ARC3_EPISODIC_EFFECT_DIGEST_EVENTS": "8"',
            text,
        )
        self.assertIn(
            '"ARC3_EPISODIC_EFFECT_DIGEST_CHARS": "320"',
            text,
        )
        self.assertIn(
            '"ARC3_EPISODIC_STATE_EFFECT_HINT": "1"',
            text,
        )
        self.assertIn(
            '"ARC3_EPISODIC_STATE_EFFECT_HINT_ACTIONS": "3"',
            text,
        )
        self.assertIn(
            '"ARC3_HP_NO_PROGRESS_ACTIONS": "1000000000"',
            text,
        )
        self.assertIn('"ARC3_HP_CONTEXT_DRAIN": "0"', text)
        self.assertIn('"ARC3_PREDICTION_GATE": "0"', text)

    def test_evidence_loop_is_embedded_and_installed(self) -> None:
        notebook = compress_writefile_cells(build_notebook("treatment"))
        module, count = embedded_file_source(
            notebook,
            "/kaggle/arc3_evidence_loop.py",
        )
        self.assertEqual(count, 1)
        self.assertEqual(
            module,
            EVIDENCE_LOOP_MODULE.read_text(encoding="utf-8"),
        )
        text = "\n".join(source(cell) for cell in notebook["cells"])
        self.assertIn("import arc3_evidence_loop as _evidence_loop", text)
        self.assertIn("_EPISODIC_STATUS = _evidence_loop.install(", text)
        self.assertIn(
            "retrieval_turn_with_gameplay_change",
            module,
        )

    def test_server_health_is_nonblocking_and_traceable(self) -> None:
        for role in ("treatment", "control"):
            notebook = build_notebook(role)
            text = "\n".join(source(cell) for cell in notebook["cells"])
            self.assertIn("SERVER_HEALTH monitor active", text)
            self.assertIn(
                '"ARC3_SERVER_PREBENCH_WAIT_SECONDS", "0"',
                text,
            )
            self.assertIn('"server_health.json"', text)
            self.assertIn(
                "'ARC3_HTTP_RETRY_INITIAL_SECONDS'] = '3300'",
                text,
            )
            self.assertIn(
                '"ARC3_DEV_WAIT_FOR_SERVER", "1"',
                text,
            )
            self.assertIn("DEV_SERVER_GATE ready after", text)
            self.assertIn("[KA] keep-alive armed", text)
            self.assertIn("[GW] start retry installed", text)
            self.assertIn("timeout_s: float = 3600.0", text)
            self.assertIn("competition game list failed", text)
            setup_text = next(
                source(cell)
                for cell in notebook["cells"]
                if "KA_ENV =" in source(cell)
            )
            ka_source = setup_text[setup_text.index("# KA:") :]
            compile(ka_source, f"<{role}-keepalive>", "exec")
            run_source = next(
                source(cell)
                for cell in notebook["cells"]
                if "GW_ATTEMPTS" in source(cell)
                and "print('Starting benchmark...')" in source(cell)
            )
            compile(
                run_source,
                f"<{role}-gateway-hardening>",
                "exec",
                flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT,
            )
            self.assertIn("'threads': 12", text)
            self.assertEqual(
                text.count("precache_model_thread.start()"),
                1,
            )
            self.assertIn(
                'ARC3_DEV_RUNTIME_MINUTES", "45"',
                text,
            )
            self.assertNotIn(
                "DEADLINE at {int(time.time()-NOTEBOOK_START_TIME)}s",
                text,
            )
            server_cell = next(
                source(cell)
                for cell in notebook["cells"]
                if "SERVER_HEALTH monitor active" in source(cell)
            )
            compile(server_cell, f"<{role}-server-cell>", "exec")

    def test_first_request_grace_precedes_harness_install(self) -> None:
        for role in ("treatment", "control"):
            notebook = build_notebook(role)
            setup_cell = next(
                source(cell)
                for cell in notebook["cells"]
                if (
                    "'ARC3_HTTP_RETRY_INITIAL_SECONDS'] = '3300'"
                    in source(cell)
                )
            )
            self.assertLess(
                setup_cell.index(
                    "os.environ['ARC3_HTTP_RETRY_INITIAL_SECONDS'] = '3300'"
                ),
                setup_cell.index(
                    'subprocess.run(["git", "apply", '
                    '"--include=ARC3-Inference/*", "-v", '
                    '"/kaggle/harness-changes.patch"]'
                ),
            )

            harness_patch, count = embedded_file_source(
                compress_writefile_cells(notebook),
                "/kaggle/harness-changes.patch",
            )
            self.assertEqual(count, 1)
            self.assertIn(
                'initial_grace = _env_float('
                '"ARC3_HTTP_RETRY_INITIAL_SECONDS", 0.0)',
                harness_patch,
            )
            self.assertIn(
                "initial_seconds=initial_grace",
                harness_patch,
            )

    def test_startup_preflight_fails_before_heavy_setup(self) -> None:
        for role in ("treatment", "control"):
            notebook = build_notebook(role)
            cells = [source(cell) for cell in notebook["cells"]]
            environment_index = next(
                index
                for index, text in enumerate(cells)
                if "STARTUP_PREFLIGHT_PATH" in text
            )
            precache_index = next(
                index
                for index, text in enumerate(cells)
                if "precache_wheels_thread" in text
            )
            environment_cell = cells[environment_index]
            self.assertIn('"startup_preflight.json"', environment_cell)
            self.assertIn(
                "expected_pattern = \"rtx pro 6000\"",
                environment_cell,
            )
            self.assertIn(
                "for delay_seconds in (0, 5, 10, 15, 20, 30, 40)",
                environment_cell,
            )
            self.assertIn(
                '"ARC3_GPU_READY_TIMEOUT_SECONDS", "120"',
                environment_cell,
            )
            self.assertIn(
                '"elapsed_seconds"',
                environment_cell,
            )
            self.assertIn(
                "torch.cuda.get_device_name",
                environment_cell,
            )
            self.assertIn('"gpu_probe"', environment_cell)
            self.assertIn(
                "GPU visibility failed during startup preflight",
                environment_cell,
            )
            self.assertIn(
                "_preflight_indexed_model(\n        \"target-model\", MODEL_DIR",
                environment_cell,
            )
            self.assertIn(
                "_preflight_shard_sample(root / relative)",
                environment_cell,
            )
            self.assertIn('"asset_fingerprint"', environment_cell)
            self.assertIn(
                "_preflight_indexed_model(\n        \"draft-model\", "
                "DRAFT_MODEL_DIR",
                environment_cell,
            )
            self.assertIn('STARTUP_PREFLIGHT["status"] = "failed"', environment_cell)
            self.assertLess(environment_index, precache_index)

    def test_control_uses_public_baseline_and_disables_optional_layers(self) -> None:
        notebook = build_notebook("control")
        text = "\n".join(source(cell) for cell in notebook["cells"])
        self.assertIn(
            '_profile_os.environ.get("ARC3_COMPOSITE_PROFILE", '
            '"agi_control")',
            text,
        )
        self.assertIn('"ARC3_HYPOTHESIS_PROBE": "0"', text)
        self.assertIn('"ARC3_EPISODIC_MEMORY": "0"', text)
        self.assertIn('"ARC3_PREDICTION_GATE": "0"', text)

    def test_treatment_and_control_differ_in_two_cells(self) -> None:
        treatment = [
            source(cell) for cell in build_notebook("treatment")["cells"]
        ]
        control = [
            source(cell) for cell in build_notebook("control")["cells"]
        ]
        self.assertEqual(len(treatment), len(control))
        differing = [
            index
            for index, (left, right) in enumerate(zip(treatment, control))
            if left != right
        ]
        self.assertEqual(differing, [0, 30])

    def test_metadata_uses_private_identities(self) -> None:
        treatment = build_metadata("treatment")
        control = build_metadata("control")
        self.assertEqual(
            treatment["id"],
            "intoxicatinglips/arc3-agi-boys-cache-safe-playbook",
        )
        self.assertEqual(
            control["id"],
            "intoxicatinglips/arc3-agi-boys-public-control",
        )
        self.assertTrue(treatment["is_private"])
        self.assertTrue(control["is_private"])

    def test_manifest_declares_fact_retention_telemetry(self) -> None:
        for role in ("treatment", "control"):
            manifest = build(role, force=True)
            tracks = manifest["telemetry"]["tracks"]
            self.assertIn(
                "scope/support-aware fact ranking candidates",
                tracks,
            )
            self.assertIn(
                "durable game-scope fact selections",
                tracks,
            )
            self.assertIn(
                "fact-retention rescues versus last-N selection",
                tracks,
            )
            self.assertIn(
                "trim-time recent action-effect digest renders",
                tracks,
            )
            self.assertIn(
                "fact prompt lines rendered and dropped under the shared budget",
                tracks,
            )


if __name__ == "__main__":
    unittest.main()
