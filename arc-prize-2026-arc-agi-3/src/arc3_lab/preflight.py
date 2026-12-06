"""Fail-closed readiness checks for local and remote ARC-AGI-3 runs."""

from __future__ import annotations

import hashlib
import json
import os
import urllib.request
from pathlib import Path
from typing import Any, Mapping

from .panels import Panel


class PreflightError(ValueError):
    """Preflight inputs are malformed."""


def sha256_file(path: Path, *, chunk_size: int = 8 * 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(chunk_size), b""):
            digest.update(block)
    return digest.hexdigest()


def _check(
    name: str,
    status: str,
    detail: str,
) -> dict[str, str]:
    if status not in {"pass", "fail", "skip"}:
        raise PreflightError(f"invalid status: {status}")
    return {"name": name, "status": status, "detail": detail}


def check_model(
    model_dir: Path,
    *,
    expected_sha256: Mapping[str, str] | None = None,
) -> list[dict[str, str]]:
    checks = []
    model_dir = model_dir.expanduser().resolve()
    if not model_dir.is_dir():
        return [_check("model_dir", "fail", f"missing directory: {model_dir}")]
    checks.append(_check("model_dir", "pass", str(model_dir)))
    required = ("config.json", "tokenizer.json")
    for name in required:
        path = model_dir / name
        checks.append(
            _check(
                f"model/{name}",
                "pass" if path.is_file() and path.stat().st_size > 0 else "fail",
                str(path),
            )
        )
    files = sorted(path for path in model_dir.iterdir() if path.is_file())
    total = sum(path.stat().st_size for path in files)
    weight_files = [
        path
        for path in files
        if path.name.endswith((".safetensors", ".bin", ".gguf"))
    ]
    checks.append(
        _check(
            "model_files",
            "pass" if weight_files and total > 0 else "fail",
            f"{len(files)} files, {len(weight_files)} weight files, {total} bytes",
        )
    )
    for name, expected in sorted((expected_sha256 or {}).items()):
        path = model_dir / name
        if not path.is_file():
            checks.append(_check(f"sha256/{name}", "fail", "missing file"))
            continue
        actual = sha256_file(path)
        checks.append(
            _check(
                f"sha256/{name}",
                "pass" if actual == expected else "fail",
                actual,
            )
        )
    return checks


def check_environment(
    environment_dir: Path,
    panel: Panel,
) -> list[dict[str, str]]:
    environment_dir = environment_dir.expanduser().resolve()
    if not environment_dir.is_dir():
        return [
            _check(
                "environment_dir",
                "fail",
                f"missing directory: {environment_dir}",
            )
        ]
    found = {
        path.name.split("-", 1)[0]
        for path in environment_dir.iterdir()
        if path.is_dir()
    }
    missing = sorted(set(panel.games) - found)
    checks = [
        _check("environment_dir", "pass", str(environment_dir)),
        _check(
            "environment_panel",
            "pass" if not missing else "fail",
            f"{len(found)} games; missing={missing}",
        ),
    ]
    return checks


def check_artifacts(path: Path) -> list[dict[str, str]]:
    path = path.expanduser().resolve()
    parent = path if path.suffix == "" else path.parent
    while not parent.exists() and parent != parent.parent:
        parent = parent.parent
    probe = parent / f".arc3-lab-write-{os.getpid()}"
    try:
        parent.mkdir(parents=True, exist_ok=True)
        probe.write_text("ok\n", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        return [_check("artifact_writable", "fail", f"{parent}: {exc}")]
    return [_check("artifact_writable", "pass", str(parent))]


def check_server(url: str, *, timeout_seconds: float = 5.0) -> list[dict[str, str]]:
    if not url:
        return [_check("server_health", "skip", "no server URL supplied")]
    try:
        with urllib.request.urlopen(url, timeout=timeout_seconds) as response:
            status = int(getattr(response, "status", 0))
            body = response.read(256)
    except Exception as exc:  # noqa: BLE001
        return [_check("server_health", "fail", f"{url}: {exc}")]
    ok = 200 <= status < 300
    return [
        _check(
            "server_health",
            "pass" if ok else "fail",
            f"{url}: HTTP {status}, {len(body)} bytes",
        )
    ]


def check_event_evidence(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return [_check("event_log", "fail", f"missing file: {path}")]
    actions = 0
    with path.open(encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if str(row.get("type") or "").lower() == "action":
                actions += 1
    return [
        _check(
            "event_log",
            "pass" if actions > 0 else "fail",
            f"{path}: {actions} action events",
        )
    ]


def run_preflight(
    *,
    model_dir: Path | None = None,
    expected_model_sha256: Mapping[str, str] | None = None,
    environment_dir: Path | None = None,
    panel: Panel | None = None,
    artifact_path: Path | None = None,
    server_url: str | None = None,
    event_log: Path | None = None,
) -> dict[str, Any]:
    checks: list[dict[str, str]] = []
    if model_dir is not None:
        checks.extend(
            check_model(
                model_dir,
                expected_sha256=expected_model_sha256,
            )
        )
    if environment_dir is not None:
        if panel is None:
            raise PreflightError("panel is required with environment_dir")
        checks.extend(check_environment(environment_dir, panel))
    if artifact_path is not None:
        checks.extend(check_artifacts(artifact_path))
    if server_url is not None:
        checks.extend(check_server(server_url))
    if event_log is not None:
        checks.extend(check_event_evidence(event_log))
    failed = [item for item in checks if item["status"] == "fail"]
    skipped = [item for item in checks if item["status"] == "skip"]
    return {
        "schema_version": 1,
        "ok": not failed,
        "checks": checks,
        "failed": len(failed),
        "skipped": len(skipped),
    }
