#!/usr/bin/env python3
"""Одна команда сборки: данные → расчёты → report.html и harness.html."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"


def run(script: str, *args: str) -> None:
    cmd = [sys.executable, str(SCRIPTS / script), *args]
    print(f"\n$ {' '.join(str(c) for c in cmd)}")
    subprocess.run(cmd, cwd=ROOT, check=True)


def main() -> None:
    refresh = "--refresh" in sys.argv
    if refresh:
        run("fetch.py", "--force")
    else:
        run("fetch.py")
    run("analyze.py")
    run("build_report.py")
    run("build_harness.py")
    print("\nГотово: data/processed/, reports/report.html, reports/harness.html")


if __name__ == "__main__":
    main()
