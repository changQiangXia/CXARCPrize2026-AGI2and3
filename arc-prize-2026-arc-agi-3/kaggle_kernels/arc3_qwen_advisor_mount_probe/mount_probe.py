from __future__ import annotations

import json
import os
from pathlib import Path


root = Path("/kaggle/input")
payload = {
    "input_exists": root.is_dir(),
    "input_entries": sorted(path.name for path in root.iterdir())
    if root.is_dir()
    else [],
}
matches = []
for current, dirnames, filenames in os.walk(root):
    dirnames.sort()
    filenames.sort()
    if "config.json" in filenames and "model.safetensors.index.json" in filenames:
        matched = Path(current)
        matches.append(
            {
                "path": str(matched),
                "files": [
                    {
                        "name": path.name,
                        "bytes": path.stat().st_size,
                    }
                    for path in sorted(matched.iterdir())
                    if path.is_file()
                ],
            }
        )
payload["model_matches"] = matches
Path("/kaggle/working/mount_probe.json").write_text(
    json.dumps(payload, indent=2, sort_keys=True) + "\n",
    encoding="utf-8",
)
print(json.dumps(payload, indent=2, sort_keys=True))
