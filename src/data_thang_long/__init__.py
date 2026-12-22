from __future__ import annotations

import os
import sys
from pathlib import Path


def main() -> None:
    print("Hello from data-thang-long!")


def web() -> None:
    import uvicorn

    project_root = Path(__file__).resolve().parents[2]
    os.chdir(project_root)

    root_str = str(project_root)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)

    existing_pythonpath = os.environ.get("PYTHONPATH", "")
    path_parts = [p for p in existing_pythonpath.split(os.pathsep) if p]
    if root_str not in path_parts:
        os.environ["PYTHONPATH"] = os.pathsep.join([root_str, *path_parts])

    args = [
        "app.rag_api:app",
        "--host",
        "0.0.0.0",
        "--port",
        "8000",
        "--reload",
        "--reload-dir",
        "app",
        "--reload-dir",
        "scripts",
        "--reload-dir",
        "src",
        *sys.argv[1:],
    ]
    uvicorn.main(args)
