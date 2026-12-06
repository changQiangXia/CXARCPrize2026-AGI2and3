"""Push and run a private Kaggle kernel with the signed-upload host fallback."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.upload_kaggle_dataset_with_host_fallback import rewrite_upload_url


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--no-run", action="store_true")
    args = parser.parse_args()

    from kaggle.api.kaggle_api_extended import KaggleApi

    api = KaggleApi()
    api.authenticate()
    original = api.upload_complete

    def upload_with_host_fallback(path, url, quiet, resume=False):
        return original(path, rewrite_upload_url(url), quiet, resume=resume)

    api.upload_complete = upload_with_host_fallback
    response = api.kernels_push(
        str(args.folder.resolve()),
        no_run=args.no_run,
    )
    print(
        json.dumps(
            {
                "ref": getattr(response, "ref", None),
                "version_number": getattr(response, "version_number", None),
                "error": getattr(response, "error", None),
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
