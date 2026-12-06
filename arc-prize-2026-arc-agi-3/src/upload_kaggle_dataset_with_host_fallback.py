"""Upload a Kaggle dataset, retrying Google's signed URL on a sibling host.

Some AutoDL egress paths blackhole ``www.googleapis.com`` while
``storage.googleapis.com`` serves the same resumable-upload endpoint. The
signed query string remains unchanged; only the hostname is rewritten.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit


def rewrite_upload_url(url: str) -> str:
    parts = urlsplit(url)
    if parts.hostname != "www.googleapis.com":
        return url
    netloc = "storage.googleapis.com"
    if parts.port is not None:
        netloc += f":{parts.port}"
    return urlunsplit(
        (parts.scheme, netloc, parts.path, parts.query, parts.fragment)
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--new", action="store_true")
    parser.add_argument("--version-notes", default="network host fallback")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--dir-mode", choices=["skip", "zip", "tar"], default="skip")
    args = parser.parse_args()

    from kaggle.api.kaggle_api_extended import KaggleApi

    api = KaggleApi()
    api.authenticate()
    original = api.upload_complete

    def upload_with_host_fallback(path, url, quiet, resume=False):
        rewritten = rewrite_upload_url(url)
        if rewritten != url and not quiet:
            print(
                f"Upload host fallback for {Path(path).name}: "
                f"{urlsplit(url).hostname} -> {urlsplit(rewritten).hostname}",
                flush=True,
            )
        return original(path, rewritten, quiet, resume=resume)

    api.upload_complete = upload_with_host_fallback
    if args.new:
        response = api.dataset_create_new(
            str(args.folder.resolve()),
            quiet=args.quiet,
            convert_to_csv=False,
            dir_mode=args.dir_mode,
        )
    else:
        response = api.dataset_create_version(
            str(args.folder.resolve()),
            args.version_notes,
            quiet=args.quiet,
            convert_to_csv=False,
            dir_mode=args.dir_mode,
        )
    print(
        json.dumps(
            {
                "status": getattr(response, "status", None),
                "error": getattr(response, "error", None),
                "ref": getattr(response, "ref", None),
                "version_number": getattr(response, "version_number", None),
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
