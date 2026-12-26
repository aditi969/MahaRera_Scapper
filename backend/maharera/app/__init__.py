"""RERA Insight backend application package."""
import os
import sys
from pathlib import Path

# Ensure the project, backend, and MahaRERA platform packages are importable.
PLATFORM_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = Path(__file__).resolve().parents[3]

for p in (str(PROJECT_ROOT), str(BACKEND_DIR), str(PLATFORM_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)
