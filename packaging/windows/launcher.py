"""Entry script for PyInstaller. PyInstaller needs a script, not a package."""

import sys

from scriptorio_qt.__main__ import main

sys.exit(main())
