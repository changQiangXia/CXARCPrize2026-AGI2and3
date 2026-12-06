"""Extract the embedded 100-trajectory ARC-AGI-3 audit into a JSON artifact."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_NOTEBOOK = (
    ROOT
    / "research"
    / "kernels"
    / "skarin-2780"
    / "arc-agi-3-27-80-lb-100-trajectory-audit.ipynb"
)
DEFAULT_OUTPUT = ROOT / "research" / "public_audit_100.json"


def notebook_source(cell: dict) -> str:
    source = cell.get("source", "")
    return "".join(source) if isinstance(source, list) else source


def extract_evidence(notebook_path: Path) -> dict:
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    marker = "_audit_evidence = _audit_json.loads(r'''"
    matches: list[dict] = []
    for cell in notebook["cells"]:
        if cell.get("cell_type") != "code":
            continue
        source = notebook_source(cell)
        if marker not in source:
            continue
        start = source.index(marker) + len(marker)
        end = source.index("''')", start)
        matches.append(json.loads(source[start:end]))
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one embedded audit payload, found {len(matches)}"
        )
    evidence = matches[0]
    records = evidence.get("records", [])
    if len(records) != 100:
        raise RuntimeError(f"expected 100 records, found {len(records)}")
    keys = [
        (record["pass_id"], record["full_game_id"]) for record in records
    ]
    if len(set(keys)) != 100:
        raise RuntimeError("pass_id/full_game_id records are not unique")
    return evidence


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--notebook", type=Path, default=DEFAULT_NOTEBOOK)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    evidence = extract_evidence(args.notebook)
    payload = json.dumps(evidence, indent=2) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(payload, encoding="utf-8")
    print(
        "wrote",
        args.output,
        "records=",
        len(evidence["records"]),
        "sha256=",
        hashlib.sha256(payload.encode()).hexdigest(),
    )


if __name__ == "__main__":
    main()
