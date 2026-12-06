"""Extract the composite notebook writefile cells for a local GPU smoke."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = (
    ROOT / "kaggle_kernels" / "arc2_woguoat_triple_pass_pixel_astra"
)
NOTEBOOK = CANDIDATE / "source.ipynb"
LOCAL_WORK = CANDIDATE / "local_work"


def _source(cell: dict) -> str:
    return "".join(cell.get("source", []))


def prepare() -> dict:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    LOCAL_WORK.mkdir(parents=True, exist_ok=True)
    written = []
    for index in (3, 4, 5, 6, 7, 9, 10, 11):
        source = _source(notebook["cells"][index])
        first, body = source.split("\n", 1)
        prefix = "%%writefile "
        if not first.startswith(prefix):
            raise RuntimeError(f"cell {index} lacks writefile marker")
        path = LOCAL_WORK / first[len(prefix) :].strip()
        path.write_text(body.rstrip() + "\n", encoding="utf-8")
        compile(body, str(path), "exec")
        written.append(str(path))
    return {
        "notebook_sha256": __import__("hashlib").sha256(
            NOTEBOOK.read_bytes()
        ).hexdigest(),
        "files": written,
    }


if __name__ == "__main__":
    print(json.dumps(prepare(), indent=2, sort_keys=True))
