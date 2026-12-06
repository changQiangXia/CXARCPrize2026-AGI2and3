#!/usr/bin/env python3
"""Chunk a Kaggle dataset upload over short resumable GCS connections.

Kaggle's stock CLI can leave one long PUT open when a route stalls. This
uploader uses the same Kaggle blob token, but sends 16 MiB resumable ranges and
queries the committed offset after reconnect.
"""

from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

import requests
from kagglesdk.blobs.types.blob_api_service import (
    ApiBlobType,
    ApiStartBlobUploadRequest,
)
from kagglehub.clients import build_kaggle_client
from kagglehub.datasets import (
    create_dataset_or_version,
    parse_dataset_handle,
)
from kagglehub.gcs_upload import UploadDirectoryInfo


CHUNK_SIZE = 16 * 1024 * 1024
REQUESTS_TIMEOUT = 20
MAX_RETRIES = 12


def _start_blob(path: Path) -> tuple[str, str]:
    with build_kaggle_client() as client:
        request = ApiStartBlobUploadRequest()
        request.type = ApiBlobType.DATASET
        request.name = path.name
        request.content_length = path.stat().st_size
        request.last_modified_epoch_seconds = int(path.stat().st_mtime)
        response = client.blobs.blob_api_client.start_blob_upload(request)
    create_url = response.create_url.replace(
        "://www.googleapis.com/",
        "://storage.googleapis.com/",
        1,
    )
    return create_url, response.token


def _committed_offset(session_uri: str, total: int) -> int:
    response = requests.put(
        session_uri,
        headers={
            "Content-Length": "0",
            "Content-Range": f"bytes */{total}",
        },
        timeout=REQUESTS_TIMEOUT,
    )
    if response.status_code in (200, 201):
        return total
    if response.status_code != 308:
        raise RuntimeError(
            f"status query failed: {response.status_code} {response.text[:500]}"
        )
    value = response.headers.get("Range")
    if not value:
        return 0
    return int(value.rsplit("-", 1)[1]) + 1


def upload_file(path: Path) -> str:
    total = path.stat().st_size
    session_uri, token = _start_blob(path)
    offset = 0
    retries = 0
    started = time.time()
    print(f"START {path.name} bytes={total}", flush=True)
    with path.open("rb") as handle:
        while offset < total:
            handle.seek(offset)
            end = min(total, offset + CHUNK_SIZE) - 1
            payload = handle.read(end - offset + 1)
            try:
                response = requests.put(
                    session_uri,
                    headers={
                        "Content-Type": "application/octet-stream",
                        "Content-Range": f"bytes {offset}-{end}/{total}",
                    },
                    data=payload,
                    timeout=REQUESTS_TIMEOUT,
                )
                if response.status_code in (200, 201):
                    offset = total
                elif response.status_code == 308:
                    offset = _committed_offset(session_uri, total)
                else:
                    raise RuntimeError(
                        "chunk failed: "
                        f"{response.status_code} {response.text[:500]}"
                    )
                retries = 0
            except (requests.ConnectionError, requests.Timeout) as exc:
                retries += 1
                print(
                    f"RETRY {retries}/{MAX_RETRIES} at {offset}: "
                    f"{type(exc).__name__}",
                    flush=True,
                )
                if retries > MAX_RETRIES:
                    raise RuntimeError(
                        f"too many retries at offset {offset}"
                    ) from exc
                time.sleep(min(2**retries, 30))
                try:
                    offset = _committed_offset(session_uri, total)
                except (requests.ConnectionError, requests.Timeout):
                    pass
            elapsed = max(time.time() - started, 0.001)
            rate = offset / elapsed
            print(
                "PROGRESS "
                f"{offset}/{total} ({offset / total:.1%}) "
                f"{rate / 1024**2:.2f} MiB/s",
                flush=True,
            )
    return token


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("handle")
    parser.add_argument("directory", type=Path)
    parser.add_argument("--version-notes", default="")
    args = parser.parse_args()
    if not os.environ.get("KAGGLE_API_TOKEN"):
        raise SystemExit("KAGGLE_API_TOKEN is required")
    directory = args.directory.resolve()
    adapter_path = directory / "adapter_model.safetensors.gz"
    if not adapter_path.is_file():
        adapter_path = directory / "adapter_model.safetensors"
    files = [
        adapter_path,
        directory / "training_manifest.json",
        directory / "README.md",
    ]
    for path in files:
        if not path.is_file():
            raise FileNotFoundError(path)
    tokens = [upload_file(path) for path in files]
    info = UploadDirectoryInfo(name="root", files=tokens)
    create_dataset_or_version(
        parse_dataset_handle(args.handle),
        info,
        args.version_notes,
    )
    print(f"COMPLETE https://www.kaggle.com/datasets/{args.handle}", flush=True)


if __name__ == "__main__":
    main()
