from __future__ import annotations

import ast
import glob
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

from src.build_arc2_koushik_v1_uncovered_tail_candidate import (
    CONTROL_NOTEBOOK,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    build_notebook,
)


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = OUTPUT_DIR / NOTEBOOK_NAME


def _load_decoder(tmp_path):
    notebook = json.loads(NOTEBOOK.read_text())
    source = "".join(notebook["cells"][3]["source"])
    body = source.split("\n", 1)[1]
    path = tmp_path / "arc_decoder.py"
    path.write_text(body)
    spec = importlib.util.spec_from_file_location(
        "uncovered_tail_decoder",
        path,
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _sample(solution, score):
    return {
        "solution": np.asarray(solution),
        "beam_score": 0.0,
        "score_aug": [1.0 - score] * 8,
    }


def test_model_resolver_honors_attached_checkpoint_override(
    tmp_path,
    monkeypatch,
):
    notebook = json.loads(NOTEBOOK.read_text())
    source = "".join(notebook["cells"][4]["source"])
    tree = ast.parse(source.split("\n", 1)[1])
    resolver = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "resolve_model_dir"
    )
    module = ast.Module(body=[resolver], type_ignores=[])
    namespace = {"glob": glob, "os": os}
    exec(compile(module, "<model-resolver>", "exec"), namespace)
    checkpoint = tmp_path / "checkpoint"
    checkpoint.mkdir()
    (checkpoint / "config.json").write_text("{}")
    (checkpoint / "tokenizer.json").write_text("{}")
    monkeypatch.setenv("ARC_MODEL_DIR", str(checkpoint))
    assert namespace["resolve_model_dir"]() == str(checkpoint)


def test_builder_preserves_astra_control_and_adds_one_runtime_cell():
    control = json.loads(CONTROL_NOTEBOOK.read_text())
    notebook = build_notebook()
    assert len(notebook["cells"]) == len(control["cells"]) + 1
    runtime = "".join(notebook["cells"][7]["source"])
    compile(runtime, "<runtime-cell>", "exec")
    assert "zero_primary_candidate_output" not in runtime
    assert "ARC_OUTPUT_SUFFIX" in runtime
    assert "ARC_TRAIN_SEED" in runtime
    assert "291dc1e1" in runtime
    solver = "".join(notebook["cells"][4]["source"])
    assert "def resolve_model_dir():" in solver
    assert "model_name=resolve_model_dir()," in solver
    assert (
        'model_name="/kaggle/input/qwen3_4b_grids15_sft139/'
        'transformers/bfloat16/1"'
        not in solver
    )


def test_selector_changes_only_outputs_without_primary(tmp_path):
    module = _load_decoder(tmp_path)
    decoder = module.ArcDecoder(None, 2)
    decoder.decoded_results = {
        "covered_0": {
            "covered_0.primary.out0": _sample([[1]], -2.0),
            "covered_0.primary2.out0": _sample([[2]], -3.0),
            "covered_0.tail.p3.out0": _sample([[9]], 10.0),
            "covered_0.tail2.p3.out0": _sample([[8]], 9.0),
        },
        "missing_0": {
            "missing_0.tail.p3.out0": _sample([[3]], 1.0),
            "missing_0.tail2.p3.out0": _sample([[4]], 0.0),
        },
    }
    selected = decoder.run_uncovered_tail_selection_algo()
    assert [grid.tolist() for grid in selected["covered_0"]] == [[[1]], [[2]]]
    assert [grid.tolist() for grid in selected["missing_0"]] == [[[3]], [[4]]]
