"""Static consistency checks for the private ARC-AGI-3 candidate notebook."""

from __future__ import annotations

import json
import ast
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_dprime"
    / "candidate_duck_dprime.ipynb"
)
PATCH = ROOT / "research" / "stagnation_batch_guard.patch"
METADATA = NOTEBOOK.with_name("kernel-metadata.json")
SOURCE_BUNDLE = ROOT / "research" / "vendor" / "taaf-bundle" / "src"
SOURCE_INCLUDE = "ARC3-Inference/*"


def cell_source(cell: dict) -> str:
    source = cell.get("source", "")
    return "".join(source) if isinstance(source, list) else source


def setup_environment(
    source_text: str,
) -> tuple[dict[str, object], list[str]]:
    start = source_text.index("setup_env = {")
    end = source_text.index("\nif USE_PRIORITY_SCHEDULING:", start)
    tree = ast.parse(source_text[start:end])
    assignment = next(
        node
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "setup_env"
                for target in node.targets)
    )
    assert isinstance(assignment.value, ast.Dict)
    keys = [ast.literal_eval(key) for key in assignment.value.keys]
    values = []
    for value in assignment.value.values:
        try:
            values.append(ast.literal_eval(value))
        except (ValueError, TypeError):
            values.append(ast.unparse(value))
    return dict(zip(keys, values, strict=True)), keys


class CandidateManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.notebook = json.loads(NOTEBOOK.read_text())
        cls.sources = [cell_source(cell) for cell in cls.notebook["cells"]]
        cls.all_source = "\n".join(cls.sources)

    def test_stagnation_patch_is_embedded_exactly(self) -> None:
        marker = "%%writefile /kaggle/stagnation_batch_guard.patch\n"
        cells = [text for text in self.sources if text.startswith(marker)]
        self.assertEqual(len(cells), 1)
        self.assertEqual(cells[0].split("\n", 1)[1], PATCH.read_text())

    def test_stagnation_patch_is_applied_and_disabled(self) -> None:
        self.assertIn(
            '"/kaggle/stagnation_batch_guard.patch"',
            self.all_source,
        )
        for key in (
            "ARC3_STAGNATION_BATCH_LIMIT",
            "ARC3_STAGNATION_REGROUND",
            "ARC3_STAGNATION_PRIORITY_DECAY",
            "ARC3_STAGNATION_SOFT_ACTIONS",
            "ARC3_STAGNATION_HARD_ACTIONS",
            "ARC3_STAGNATION_SOFT_TOKENS",
            "ARC3_STAGNATION_HARD_TOKENS",
            "ARC3_STAGNATION_MIN_LEVEL",
        ):
            self.assertIn(key, self.all_source)
        env, keys = setup_environment(self.all_source)
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(env["ARC3_STAGNATION_BATCH_LIMIT"], "0")
        self.assertEqual(env["ARC3_STAGNATION_REGROUND"], "0")
        self.assertEqual(env["ARC3_STAGNATION_PRIORITY_DECAY"], "0")
        self.assertIn("'ARC3_MAX_ACTIVE_STREAMS': 10", self.all_source)

    def test_embedded_patch_chain_applies_after_writefile(self) -> None:
        marker = "%%writefile /kaggle/harness-changes.patch\n"
        cells = [text for text in self.sources if text.startswith(marker)]
        self.assertEqual(len(cells), 1)
        harness_patch = cells[0].split("\n", 1)[1]
        with tempfile.TemporaryDirectory() as temp_dir:
            work = Path(temp_dir) / "src"
            shutil.copytree(SOURCE_BUNDLE, work)
            patch_path = Path(temp_dir) / "harness-changes.patch"
            # Jupyter %%writefile terminates the cell body with a newline even
            # when the notebook JSON source string does not.
            patch_path.write_text(harness_patch + "\n")
            subprocess.run(
                [
                    "git",
                    "apply",
                    f"--include={SOURCE_INCLUDE}",
                    str(patch_path),
                ],
                cwd=work,
                check=True,
                capture_output=True,
                text=True,
            )
            subprocess.run(
                ["git", "apply", "--check", str(PATCH)],
                cwd=work,
                check=True,
                capture_output=True,
                text=True,
            )

    def test_dev_run_has_a_bounded_panel(self) -> None:
        games_match = re.search(r"(?m)^DEV_GAMES = (\[[^\n]+\])$", self.all_source)
        runtime_match = re.search(
            r"(?m)^DEV_RUNTIME_S = ([0-9]+)$", self.all_source
        )
        concurrency_match = re.search(
            r"(?m)^DEV_CONCURRENCY = len\(DEV_GAMES\)$", self.all_source
        )
        self.assertIsNotNone(games_match)
        self.assertIsNotNone(runtime_match)
        self.assertIsNotNone(concurrency_match)
        games = ast.literal_eval(games_match.group(1))
        self.assertTrue(games)
        self.assertGreaterEqual(int(runtime_match.group(1)), 1200)
        self.assertGreaterEqual(len(games), 1)
        self.assertIn("if g not in DEV_GAMES", self.all_source)

    def test_kernel_remains_private_and_offline(self) -> None:
        metadata = json.loads(METADATA.read_text())
        self.assertTrue(metadata["is_private"])
        self.assertFalse(metadata["enable_internet"])
        self.assertTrue(metadata["enable_gpu"])


if __name__ == "__main__":
    unittest.main()
