from __future__ import annotations

import json
import tempfile
from pathlib import Path

from src.build_arc2_koushik_v1_astra_stable_seed_candidate import (
    build,
    build_notebook,
)


def test_stable_seed_is_the_only_solver_semantic_change() -> None:
    notebook = build_notebook()
    solver = "".join(notebook["cells"][4]["source"])
    assert "def stable_seed(" in solver
    assert "seed=stable_seed(bk)" in solver
    assert "seed=hash(bk)" not in solver
    compile(solver.split("\n", 1)[1], "<stable-seed-solver>", "exec")


def test_stable_seed_candidate_builds() -> None:
    with tempfile.TemporaryDirectory() as directory:
        manifest = build(Path(directory) / "candidate")
        notebook = json.loads(
            (
                Path(manifest["candidate"])
                / "candidate_arc2_koushik_v1_astra_stable_seed.ipynb"
            ).read_text()
        )
        assert len(notebook["cells"]) == 12
        assert manifest["single_treatment"]["model_unchanged"] is True
        assert manifest["authorization"]["remote_dev_authorized"] is False
