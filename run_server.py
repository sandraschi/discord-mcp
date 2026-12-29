"""Entry point for PyInstaller-bundled server."""

import _strptime  # noqa: F401
import sys

sys.path.insert(0, ".")

from discord_mcp.paths import enter_app_folder, is_frozen

if is_frozen():
    # Before the server loads, whoever starts the exe: the desktop app or an AI client.
    enter_app_folder()

from discord_mcp.server import main

main()
