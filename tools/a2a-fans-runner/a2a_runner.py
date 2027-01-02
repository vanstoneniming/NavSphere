#!/usr/bin/env python3
"""A2A Fans 自动接单 runner 入口。

用法：
    python3 a2a_runner.py --help
    python3 a2a_runner.py doctor
    python3 a2a_runner.py scan
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from a2a_fans.cli import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
