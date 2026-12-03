#!/usr/bin/env python3
"""Convenience entry: run python3 start.py from the repository root."""
from pathlib import Path
import runpy

if __name__ == '__main__':
    entry = Path(__file__).resolve().parent / 'apps/power_deck_monitor/start.py'
    runpy.run_path(str(entry), run_name='__main__')
