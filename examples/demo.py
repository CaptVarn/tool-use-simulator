#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

# Allow running from examples/ while importing from project root
sys.path.append(str(Path(__file__).resolve().parents[1]))

from simulator import main

if __name__ == "__main__":
    raise SystemExit(main())

