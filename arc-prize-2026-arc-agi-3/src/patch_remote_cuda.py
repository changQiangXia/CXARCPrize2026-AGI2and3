"""Patch the private D-prime candidate to replace bundled CUDA driver stubs.

The v1 dev run had a healthy 96 GiB RTX PRO 6000, while the candidate's
Pennyroyal virtual environment reported CUDA unavailable. The serving bundle
contained an unusable libcuda stub, and the original notebook only replaced it
when no libcuda.so existed. This patch always points both driver names at the
valid, non-empty host driver and isolates sitecustomize.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_dprime"
    / "candidate_duck_dprime.ipynb"
)
BACKUP = ROOT / "research" / "candidate_duck_dprime_before_cuda_fix.ipynb"

OLD_DRIVER_BLOCK = '''if not (libdir / "libcuda.so").exists():
    candidates = []
    for directory in ("/usr/local/nvidia/lib64", "/usr/local/nvidia/lib", "/usr/lib/x86_64-linux-gnu", "/usr/lib64"):
        candidates += sorted(p for p in Path(directory).glob("libcuda.so*") if p.is_file())
    if not candidates:
        code = 'import torch; torch.cuda.init(); print(open("/proc/self/maps").read())'
        maps = run([PYTHON, "-c", code], env=install_env).stdout
        candidates = [Path(p) for p in re.findall(r"(/[^\\s]*libcuda\\.so[^\\s]*)", maps)]
    if not candidates: raise RuntimeError("GPU driver libcuda.so not found")
    link = libdir / "libcuda.so"
    if link.is_symlink(): link.unlink()
    link.symlink_to(candidates[0].resolve())'''

NEW_DRIVER_BLOCK = '''# The wheelhouse may contain a non-empty but unusable libcuda stub, so a
# plain exists() test is insufficient. Always replace both driver names with a
# non-empty host driver and remove system sitecustomize from the venv path.
clean_py_dir = Path(PREFIX) / "clean_python"
clean_py_dir.mkdir(parents=True, exist_ok=True)
(clean_py_dir / "sitecustomize.py").write_text("# Isolated sitecustomize\\n")
for pdir in Path(VENV).glob("lib/python*/site-packages"):
    (pdir / "sitecustomize.py").write_text("# Isolated venv sitecustomize\\n")

candidates = []
for directory in (
    "/usr/local/nvidia/lib64",
    "/usr/local/nvidia/lib",
    "/usr/lib/x86_64-linux-gnu",
    "/usr/lib64",
):
    candidates += [
        path
        for path in Path(directory).glob("libcuda.so*")
        if path.is_file()
        and path.stat().st_size > 0
        and "stub" not in str(path).lower()
    ]
if not candidates:
    code = 'import torch; torch.cuda.init(); print(open("/proc/self/maps").read())'
    maps = run([PYTHON, "-c", code], env=install_env).stdout
    candidates = [
        Path(path)
        for path in re.findall(r"(/[^\\s]*libcuda\\.so[^\\s]*)", maps)
        if "stub" not in path.lower()
    ]
if not candidates:
    raise RuntimeError("Host GPU driver libcuda.so not found")

# Prefer a versioned shared object over a bare/debug symlink, then resolve it.
target_driver = sorted(
    {path.resolve() for path in candidates},
    key=lambda path: (0 if ".so." in path.name else 1, -len(path.name)),
)[0]
print(f"Host GPU driver libcuda: {target_driver}")
for directory in {libdir, lib64}:
    if not directory.exists() or directory.is_symlink():
        continue
    for link_name in ("libcuda.so", "libcuda.so.1"):
        link = directory / link_name
        if link.is_symlink() or link.exists():
            link.unlink()
        link.symlink_to(target_driver)
        print(f"Symlinked {link} -> {target_driver}")'''

OLD_RUNTIME_ENV = '''env = dict(os.environ)
env.pop("PYTHONPATH", None)
cache = f"{PREFIX}/cache"'''

NEW_RUNTIME_ENV = '''env = dict(os.environ)
env["PYTHONPATH"] = str(clean_py_dir)
cache = f"{PREFIX}/cache"'''

OLD_LD_PATH = '''    "LD_LIBRARY_PATH": f"{CUDA_HOME}/lib64:{CUDA_HOME}/lib:" + env.get("LD_LIBRARY_PATH", ""),'''

NEW_LD_PATH = '''    "LD_LIBRARY_PATH": (
        f"{CUDA_HOME}/lib64:{CUDA_HOME}/lib:"
        "/usr/local/nvidia/lib64:/usr/lib/x86_64-linux-gnu:"
        + env.get("LD_LIBRARY_PATH", "")
    ),'''

OLD_STARTUP_TIMEOUT = "SERVER_STARTUP_TIMEOUT = 12 * 60"
NEW_STARTUP_TIMEOUT = (
    "SERVER_STARTUP_TIMEOUT = int(os.getenv(\"ARC3_SERVER_STARTUP_TIMEOUT_S\", \"3300\"))"
)


def source(cell: dict) -> str:
    value = cell["source"]
    return "".join(value) if isinstance(value, list) else value


def replace_once(value: str, old: str, new: str, label: str) -> str:
    count = value.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one match, found {count}")
    return value.replace(old, new, 1)


def main() -> None:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    changed = False
    for cell in notebook["cells"]:
        if cell["cell_type"] != "code":
            continue
        cell_source = source(cell)
        if OLD_DRIVER_BLOCK in cell_source:
            cell_source = replace_once(
                cell_source, OLD_DRIVER_BLOCK, NEW_DRIVER_BLOCK, "libcuda block"
            )
            cell_source = replace_once(
                cell_source, OLD_RUNTIME_ENV, NEW_RUNTIME_ENV, "runtime PYTHONPATH"
            )
            cell_source = replace_once(
                cell_source, OLD_LD_PATH, NEW_LD_PATH, "LD_LIBRARY_PATH"
            )
            cell["source"] = cell_source
            changed = True
        elif OLD_STARTUP_TIMEOUT in cell_source:
            cell_source = replace_once(
                cell_source,
                OLD_STARTUP_TIMEOUT,
                NEW_STARTUP_TIMEOUT,
                "server startup timeout",
            )
            cell["source"] = cell_source
            changed = True
    if not changed:
        raise RuntimeError("Target serving cell was not found")

    BACKUP.parent.mkdir(parents=True, exist_ok=True)
    if not BACKUP.exists():
        shutil.copy2(NOTEBOOK, BACKUP)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=NOTEBOOK.parent, delete=False
    ) as handle:
        json.dump(notebook, handle, ensure_ascii=False, indent=1)
        temp_path = Path(handle.name)
    temp_path.replace(NOTEBOOK)
    print("patched", NOTEBOOK)


if __name__ == "__main__":
    main()
