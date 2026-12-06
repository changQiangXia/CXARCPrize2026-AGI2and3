"""Compare executable cells of archived ARC3 public notebooks."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ARCHIVE = ROOT / "research" / "public_arc3"
DEFAULT_BASE = (
    DEFAULT_ARCHIVE
    / "dfranzen"
    / "v001__scriptVersionId-354090904"
    / "source.ipynb"
)

CATEGORY_MARKERS: dict[str, tuple[str, ...]] = {
    "scheduler": (
        "priority_value",
        "PriorityGate",
        "fresh_first",
        "level-1 priority",
        "ARC3_PRIORITY",
        "queue",
    ),
    "memory": (
        "solved_level",
        "Rule for level",
        "memory_sections",
        "persistent memory",
        "notes",
    ),
    "watchdog_stagnation": (
        "watchdog",
        "stagnation",
        "reground",
        "tactical audit",
        "action 18",
        "action=18",
    ),
    "visual_context": (
        "MULTIMODAL_UPSCALE",
        "DIFF_IMAGE",
        "ANIMATION",
        "visual",
        "image",
    ),
    "tooling": (
        "python_tool",
        "tool_agent",
        "persistent_functions",
        "retained_functions",
        "frame_diff",
    ),
    "runtime_reliability": (
        "sha256",
        "startup",
        "mount",
        "input path",
        "watchdog",
        "artifact",
        "fallback",
    ),
    "model_serving": (
        "sglang",
        "pennyroyal",
        "AutoRound",
        "speculative",
        "kv-cache",
        "batch",
    ),
}


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def cell_source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    source = "".join(value) if isinstance(value, list) else str(value)
    return source.replace("\r\n", "\n").rstrip()


def code_cells(path: Path) -> list[dict[str, str]]:
    notebook = json.loads(path.read_text(encoding="utf-8"))
    result = []
    for index, cell in enumerate(notebook.get("cells", [])):
        if cell.get("cell_type") != "code":
            continue
        source = cell_source(cell)
        result.append(
            {
                "index": str(index),
                "source": source,
                "sha256": sha256(source),
            }
        )
    return result


def categories(source: str) -> list[str]:
    lowered = source.lower()
    found = [
        name
        for name, markers in CATEGORY_MARKERS.items()
        if any(marker.lower() in lowered for marker in markers)
    ]
    return found or ["unclassified"]


def summary_lines(source: str, limit: int = 12) -> list[str]:
    useful = []
    for raw in source.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", "!", "%")):
            continue
        useful.append(line[:300])
        if len(useful) >= limit:
            break
    return useful


def executable_sha(cells: list[dict[str, str]]) -> str:
    joined = "\n\n# <CELL>\n\n".join(cell["source"] for cell in cells)
    return sha256(joined)


def relative_name(path: Path, archive: Path) -> str:
    parts = path.relative_to(archive).parts
    return f"{parts[0]}/{parts[1]}"


def compare(base: list[dict[str, str]], current: list[dict[str, str]]) -> dict[str, Any]:
    base_hashes = [cell["sha256"] for cell in base]
    current_hashes = [cell["sha256"] for cell in current]
    matcher = difflib.SequenceMatcher(
        a=base_hashes,
        b=current_hashes,
        autojunk=False,
    )
    added: list[dict[str, Any]] = []
    removed: list[dict[str, Any]] = []
    replaced_cells: list[dict[str, Any]] = []
    for tag, a0, a1, b0, b1 in matcher.get_opcodes():
        if tag in {"insert", "replace"}:
            for cell in current[b0:b1]:
                added.append(
                    {
                        "cell_index": int(cell["index"]),
                        "sha256": cell["sha256"],
                        "categories": categories(cell["source"]),
                        "lines": summary_lines(cell["source"]),
                    }
                )
        if tag in {"delete", "replace"}:
            for cell in base[a0:a1]:
                removed.append(
                    {
                        "base_cell_index": int(cell["index"]),
                        "sha256": cell["sha256"],
                        "categories": categories(cell["source"]),
                    }
                )
        if tag == "replace":
            replaced_cells.append(
                {
                    "base_cells": [
                        int(cell["index"]) for cell in base[a0:a1]
                    ],
                    "current_cells": [
                        int(cell["index"]) for cell in current[b0:b1]
                    ],
                }
            )
    category_counts: dict[str, int] = {}
    for item in added:
        for category in item["categories"]:
            category_counts[category] = category_counts.get(category, 0) + 1
    return {
        "base_code_cells": len(base),
        "current_code_cells": len(current),
        "exact_cell_matches": sum(
            block.size for block in matcher.get_matching_blocks()
        ),
        "added_or_replaced_cells": len(added),
        "removed_or_replaced_base_cells": len(removed),
        "added_categories": category_counts,
        "added": added,
        "removed": removed,
        "replacements": replaced_cells,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    parser.add_argument("--base", type=Path, default=DEFAULT_BASE)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "research" / "PUBLIC_NOTEBOOK_CELL_DIFFS.json",
    )
    args = parser.parse_args()
    base = code_cells(args.base)
    notebooks = sorted(args.archive.glob("*/*/source.ipynb"))
    entries = []
    for path in notebooks:
        cells = code_cells(path)
        is_base = path.resolve() == args.base.resolve()
        entries.append(
            {
                "notebook": relative_name(path, args.archive),
                "path": str(path.relative_to(ROOT)),
                "is_base": is_base,
                "executable_sha256": executable_sha(cells),
                "comparison": (
                    {
                        "base_code_cells": len(base),
                        "current_code_cells": len(cells),
                        "exact_cell_matches": len(base),
                        "added_or_replaced_cells": 0,
                        "removed_or_replaced_base_cells": 0,
                        "added_categories": {},
                        "added": [],
                        "removed": [],
                        "replacements": [],
                    }
                    if is_base
                    else compare(base, cells)
                ),
            }
        )
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "base": str(args.base.relative_to(ROOT)),
        "notebooks": entries,
    }
    args.output.write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
    )
    by_sha: dict[str, list[str]] = {}
    for item in entries:
        by_sha.setdefault(item["executable_sha256"], []).append(item["notebook"])
    print(
        json.dumps(
            {
                "output": str(args.output),
                "notebooks": len(entries),
                "exact_executable_groups": {
                    digest: names
                    for digest, names in by_sha.items()
                    if len(names) > 1
                },
                "diff_summary": {
                    item["notebook"]: {
                        "cells": item["comparison"]["current_code_cells"],
                        "added": item["comparison"]["added_or_replaced_cells"],
                        "categories": item["comparison"]["added_categories"],
                    }
                    for item in entries
                },
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
