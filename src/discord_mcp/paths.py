"""Where settings and data live.

From source: `.env` and `data/` in the repo. In the installed desktop app the code sits in a
temp folder that PyInstaller deletes on exit, so nothing may be stored next to it. run_server.py
calls enter_app_folder(), which switches to %LOCALAPPDATA%\\ai.fleet.discord-mcp before anything loads, and everything goes there.
"""

import os
import shutil
import sys
from pathlib import Path


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def enter_app_folder() -> Path:
    """Installed app only: make its data folder the working directory.

    0.3.0 kept these files next to the backend exe; take them along once.
    """
    folder = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "ai.fleet.discord-mcp"
    folder.mkdir(parents=True, exist_ok=True)
    old = Path(sys.executable).parent
    for name in (".env", "rules.json", "slack_bridge.json", "data"):
        source, target = old / name, folder / name
        if target.exists():
            continue
        part = folder / f"{name}.part"  # renamed when complete, so an interrupted copy starts over
        if source.is_dir():
            shutil.rmtree(part, ignore_errors=True)
            shutil.copytree(source, part)
        elif source.is_file():
            shutil.copy2(source, part)
        else:
            continue
        part.rename(target)
    os.chdir(folder)
    return folder


def data_dir() -> Path:
    root = Path.cwd() if is_frozen() else Path(__file__).resolve().parents[2]
    return root / "data"


def dotenv_candidates() -> list[Path]:
    """`.env` files in order of preference. The installed app only looks in its own folder."""
    cwd = Path.cwd()
    if is_frozen():
        return [cwd / ".env"]
    return [cwd / ".env", *(p / ".env" for p in cwd.parents), Path(__file__).resolve().parents[2] / ".env"]


def dotenv_write_path() -> Path:
    cwd_env = Path.cwd() / ".env"
    if is_frozen():
        return cwd_env
    return next((p for p in dotenv_candidates() if p.is_file()), cwd_env)
