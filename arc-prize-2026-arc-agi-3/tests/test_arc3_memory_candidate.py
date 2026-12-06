"""Static tests for the generated exact-base memory candidate."""

from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.build_arc3_memory_candidate import (
    BASE_NOTEBOOK,
    BASE_SHA256,
    MEMORY_MODULE,
    build,
)


def _source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


class MemoryCandidateTests(unittest.TestCase):
    def test_build_preserves_base_and_adds_only_memory_candidate(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            manifest = build(Path(temp) / "candidate")
            root = Path(manifest["candidate"])
            notebook = json.loads(
                (root / "candidate_duck_memory.ipynb").read_text()
            )
            metadata = json.loads(
                (root / "kernel-metadata.json").read_text()
            )
            all_source = "\n".join(
                _source(cell) for cell in notebook["cells"]
            )
        self.assertTrue(metadata["is_private"])
        self.assertFalse(metadata["enable_internet"])
        self.assertEqual(metadata["machine_shape"], "NvidiaRtxPro6000")
        self.assertNotIn("replace the slot priority", all_source)
        self.assertNotIn("stagnation_batch_guard.patch", all_source)
        self.assertIn("SOLVED_LEVEL_MEMORY_STATUS", all_source)
        self.assertIn(
            "SERVER_STARTUP_TIMEOUT = int(",
            all_source,
        )
        self.assertIn(
            'ARC3_SOLVED_LEVEL_MEMORY", "1"',
            all_source,
        )
        self.assertEqual(
            manifest["base"]["public_score"],
            34.3,
        )
        self.assertEqual(
            manifest["control_switch"],
            "ARC3_SOLVED_LEVEL_MEMORY=0",
        )

    def test_generated_files_are_nonempty_and_hashed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            manifest = build(Path(temp) / "candidate")
            for name in ("notebook", "metadata", "memory_module"):
                item = manifest["files"][name]
                self.assertTrue(Path(item["path"]).is_file())
                self.assertEqual(len(item["sha256"]), 64)

    def test_only_infrastructure_and_memory_cells_differ_from_base(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            manifest = build(Path(temp) / "candidate")
            candidate = json.loads(
                (
                    Path(manifest["candidate"])
                    / "candidate_duck_memory.ipynb"
                ).read_text()
            )
        base = json.loads(BASE_NOTEBOOK.read_text())
        candidate_cells = [
            cell
            for cell in candidate["cells"]
            if not _source(cell).startswith("# ARC3 Franzen Memory Candidate")
            and not _source(cell).startswith(
                "%%writefile /kaggle/arc3_solved_level_memory.py\n"
            )
            and not _source(cell).startswith(
                "# Enable solved-level memory"
            )
        ]
        self.assertEqual(
            len(candidate_cells),
            len(base["cells"]),
        )
        changed = []
        for base_cell, candidate_cell in zip(
            base["cells"],
            candidate_cells,
            strict=True,
        ):
            before = _source(base_cell)
            after = _source(candidate_cell)
            if before != after:
                changed.append((before, after))
        self.assertEqual(len(changed), 3)
        timeout_change = next(
            item
            for item in changed
            if "SERVER_STARTUP_TIMEOUT = 12 * 60" in item[0]
        )
        before, after = timeout_change
        self.assertEqual(
            after.replace(
                "SERVER_STARTUP_TIMEOUT = int("
                'os.getenv("ARC3_SERVER_STARTUP_TIMEOUT_S", "3300"))',
                "SERVER_STARTUP_TIMEOUT = 12 * 60",
            ),
            before,
        )
        launcher_change = next(
            item
            for item in changed
            if item[0].startswith("# Paste this entire file")
        )
        _before, launcher_after = launcher_change
        for marker in (
            "remove system sitecustomize",
            'env["PYTHONPATH"] = str(clean_py_dir)',
            "/usr/local/nvidia/lib64:/usr/lib/x86_64-linux-gnu:",
            '"stub" not in str(path).lower()',
        ):
            self.assertIn(marker, launcher_after)
        self.assertNotIn("stagnation_batch_guard", launcher_after)
        patch_change = next(
            item
            for item in changed
            if item[0].startswith(
                "%%writefile /kaggle/harness-changes.patch\n"
            )
        )
        _patch_before, patch_after = patch_change
        self.assertIn("_sandbox_bootstrap.py", patch_after)
        self.assertIn(
            '[sys.executable, "-I", "-S", bootstrap_path]',
            patch_after,
        )

    def test_embedded_memory_module_matches_source(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            manifest = build(Path(temp) / "candidate")
            notebook = json.loads(
                (
                    Path(manifest["candidate"])
                    / "candidate_duck_memory.ipynb"
                ).read_text()
            )
        module_cells = [
            _source(cell)
            for cell in notebook["cells"]
            if _source(cell).startswith(
                "%%writefile /kaggle/arc3_solved_level_memory.py\n"
            )
        ]
        self.assertEqual(len(module_cells), 1)
        self.assertEqual(
            module_cells[0].split("\n", 1)[1],
            MEMORY_MODULE.read_text(),
        )

    def test_frozen_harness_patch_exposes_memory_hooks(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = build(root / "candidate")
            notebook = json.loads(
                (
                    Path(manifest["candidate"])
                    / "candidate_duck_memory.ipynb"
                ).read_text()
            )
            patch_cells = [
                _source(cell)
                for cell in notebook["cells"]
                if _source(cell).startswith(
                    "%%writefile /kaggle/harness-changes.patch\n"
                )
            ]
            self.assertEqual(len(patch_cells), 1)
            bundle = root / "src"
            shutil.copytree(
                Path(__file__).resolve().parents[1]
                / "research"
                / "vendor"
                / "taaf-bundle"
                / "src",
                bundle,
            )
            patch_path = root / "harness-changes.patch"
            patch_path.write_text(
                patch_cells[0].split("\n", 1)[1] + "\n"
            )
            subprocess.run(
                [
                    "git",
                    "apply",
                    "--include=ARC3-Inference/*",
                    str(patch_path),
                ],
                cwd=bundle,
                check=True,
                capture_output=True,
                text=True,
            )
            tree = ast.parse(
                (
                    bundle
                    / "ARC3-Inference"
                    / "inference"
                    / "agent"
                    / "tool_agent.py"
                ).read_text()
            )
            tool_agent = next(
                node
                for node in tree.body
                if isinstance(node, ast.ClassDef)
                and node.name == "ToolAgent"
            )
            methods = {
                node.name
                for node in tool_agent.body
                if isinstance(node, ast.FunctionDef)
            }
        for hook in (
            "analyze",
            "_build_user_prompt",
            "_note_history_evicted",
            "_trim_messages_for_context",
        ):
            self.assertIn(hook, methods)
        self.assertEqual(len(BASE_SHA256), 64)

    def test_memory_installer_patches_real_patched_tool_agent(self) -> None:
        root = Path(__file__).resolve().parents[1]
        code = """
import inference.agent.tool_agent as ta
from inference.agent.runtime_state import load_runtime_state
from src.solved_level_memory import MemoryConfig, install_solved_level_memory
status = install_solved_level_memory(
    ta.ToolAgent,
    load_runtime_state,
    config=MemoryConfig(),
    strict=True,
)
assert status["installed"] is True, status
assert ta.ToolAgent._solved_level_memory_installed is True
print("real-tool-agent-install-ok")
"""
        env = dict(os.environ)
        env["PYTHONPATH"] = os.pathsep.join(
            [
                str(root),
                str(root / "research" / "work" / "dprime-patched" / "ARC3-Inference"),
            ]
        )
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=root,
            env=env,
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("real-tool-agent-install-ok", result.stdout)


if __name__ == "__main__":
    unittest.main()
