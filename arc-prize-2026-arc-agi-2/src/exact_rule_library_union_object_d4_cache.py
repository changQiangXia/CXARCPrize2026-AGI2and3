"""Union of exact rules, verified search, and parallel object-D4 programmes."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import exact_rule_library_union


_CACHE = None
_CACHE_PATH = None


def _content_key(task: dict, test_input: list[list[int]]) -> str:
    encoded = json.dumps(
        {"train": task["train"], "test_input": test_input},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _cache():
    global _CACHE, _CACHE_PATH
    path = Path(
        os.environ.get(
            "ARC_OBJECT_D4_CACHE",
            "/kaggle/working/object_d4_predictions.json",
        )
    )
    if _CACHE is None or path != _CACHE_PATH:
        try:
            _CACHE = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            _CACHE = {}
        _CACHE_PATH = path
    return _CACHE


def exact_predictions(task: dict, test_input: list[list[int]]) -> dict:
    predictions = exact_rule_library_union.exact_predictions(
        task,
        test_input,
    )
    entry = _cache().get(_content_key(task, test_input))
    if entry and valid_grid(entry.get("grid")):
        for reason in entry.get("programs", ["object_d4"]):
            predictions[reason] = entry["grid"]
    return predictions


def valid_grid(grid: object) -> bool:
    return exact_rule_library_union.valid_grid(grid)
