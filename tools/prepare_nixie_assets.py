#!/usr/bin/env python3
"""Optional standalone header generator; normal Device Builder builds do this automatically."""
from pathlib import Path
import runpy
import sys

directory = Path(__file__).resolve().parents[1] / "firmware" / "orbdeck_components" / "orbdeck_nixie_assets"
sys.path.insert(0, str(directory))
runpy.run_path(str(directory / "prepare.py"), run_name="__main__")
