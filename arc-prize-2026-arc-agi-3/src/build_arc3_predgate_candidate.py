"""Build a memory-plus-prediction-gate ARC3 candidate from the frozen base."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc3_memory_candidate import (
    build_metadata as build_memory_metadata,
    build_notebook as build_memory_notebook,
)


OUTPUT_DIR = ROOT / "kaggle_kernels" / "candidate_duck_memory_predgate"
NOTEBOOK_NAME = "candidate_duck_memory_predgate.ipynb"
GATE_MODULE = ROOT / "src" / "arc3_prediction_gate.py"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def build_notebook() -> dict:
    notebook = build_memory_notebook()
    cells = copy.deepcopy(notebook["cells"])

    title_hits = [
        cell
        for cell in cells
        if _source(cell).startswith("# ARC3 Franzen Memory Candidate")
    ]
    if len(title_hits) != 1:
        raise RuntimeError("memory candidate title cell must occur exactly once")
    title_hits[0]["source"] = _lines(
        "# ARC3 Franzen Memory + Prediction Gate Candidate\n\n"
        "This candidate starts from the exact `dfranzen` v1 base and keeps the "
        "validated solved-level memory layer. It adds one behavioral mechanism: "
        "every paid action must carry a code-graded visible consequence, and a "
        "batch stops at the first mismatch.\n\n"
        "The gate parses all predictions before the first paid action, rejects "
        "missing or malformed predictions without spending an action, and "
        "executes batch steps one at a time so a bad theory cannot consume the "
        "rest of the queue. `ARC3_PREDICTION_GATE=0` leaves the memory candidate "
        "unchanged as the control.\n"
    )

    module_text = GATE_MODULE.read_text(encoding="utf-8")
    module_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _lines(
            "%%writefile /kaggle/arc3_prediction_gate.py\n"
            + module_text
        ),
    }
    memory_module_anchors = [
        index
        for index, cell in enumerate(cells)
        if _source(cell).startswith(
            "%%writefile /kaggle/arc3_solved_level_memory.py\n"
        )
    ]
    if len(memory_module_anchors) != 1:
        raise RuntimeError("memory module cell must occur exactly once")
    cells.insert(memory_module_anchors[0] + 1, module_cell)

    activation_source = """
# Install the prediction gate before any model request is issued.
import sys as _pg_sys
from pathlib import Path as _PGPath

os.environ.setdefault("ARC3_PREDICTION_GATE", "1")
_pg_sys.path.insert(0, "/kaggle")
import arc3_prediction_gate as _pg

_PG_STATUS = _pg.install(
    status_path=_PGPath("/kaggle/working/prediction_gate_status.json"),
    metrics_path=_PGPath("/kaggle/working/prediction_gate_metrics.json"),
)
print("ARC3_PREDICTION_GATE_STATUS", _PG_STATUS, flush=True)
if not _PG_STATUS.get("installed"):
    raise RuntimeError(f"prediction gate failed to install: {_PG_STATUS}")
_PG_SELF_TEST = _pg.run_self_test()
_PGPath("/kaggle/working/prediction_gate_self_test.json").write_text(
    json.dumps(_PG_SELF_TEST, indent=2, sort_keys=True) + "\\n",
    encoding="utf-8",
)
print("ARC3_PREDICTION_GATE_SELF_TEST", _PG_SELF_TEST, flush=True)
if not _PG_SELF_TEST.get("ok"):
    raise RuntimeError(f"prediction gate self-test failed: {_PG_SELF_TEST}")
""".strip()
    memory_activation_anchors = [
        index
        for index, cell in enumerate(cells)
        if "SOLVED_LEVEL_MEMORY_STATUS" in _source(cell)
        and "install_solved_level_memory" in _source(cell)
    ]
    if len(memory_activation_anchors) != 1:
        raise RuntimeError("memory activation cell must occur exactly once")
    cells.insert(
        memory_activation_anchors[0] + 1,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(activation_source + "\n"),
        },
    )
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict:
    metadata = build_memory_metadata()
    metadata["id"] = "intoxicatinglips/arc3-franzen-memory-predgate-candidate"
    metadata["title"] = "ARC3 Franzen Memory Prediction Gate Candidate"
    metadata["code_file"] = NOTEBOOK_NAME
    return metadata


def build(output_dir: Path = OUTPUT_DIR, *, force: bool = False) -> dict:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    if not force and (notebook_path.exists() or metadata_path.exists()):
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    notebook = build_notebook()
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "base_candidate": "candidate_duck_memory",
        "mechanism": "solved-level memory + prediction-gated action",
        "control_switch": "ARC3_PREDICTION_GATE=0",
        "candidate_switch": "ARC3_PREDICTION_GATE=1",
        "status_artifact": "/kaggle/working/prediction_gate_status.json",
        "metrics_artifact": "/kaggle/working/prediction_gate_metrics.json",
        "self_test_artifact": "/kaggle/working/prediction_gate_self_test.json",
        "claim_vocabulary": [
            "noop",
            "change",
            "cell X,Y=V",
            "move X,Y DX,DY",
            "vanish X,Y",
            "region X0:X1,Y0:Y1",
            "level+1",
            "win",
        ],
        "files": {
            "notebook": {
                "path": str(notebook_path),
                "sha256": _sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path),
                "sha256": _sha256(metadata_path),
            },
            "prediction_gate_module": {
                "path": str(GATE_MODULE),
                "sha256": _sha256(GATE_MODULE),
            },
        },
    }
    (output_dir / "candidate_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build(args.output_dir, force=args.force), indent=2))


if __name__ == "__main__":
    main()
