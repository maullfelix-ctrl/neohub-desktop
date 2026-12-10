"""Starts NeoHub (also what PyInstaller builds into NeoHub.exe)."""
import sys

from neohub_desktop.main import main

if __name__ == "__main__":
    sys.exit(main())
