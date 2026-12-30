"""Tests for the command-line entry point."""

import subprocess
import sys
from pathlib import Path

MAIN = Path(__file__).resolve().parent.parent / "main.py"


def test_help_prints_usage_and_exits(tmp_path):
    # Run from another directory to check that the imports still resolve.
    result = subprocess.run(
        [sys.executable, str(MAIN), "--help"],
        cwd=tmp_path,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert "usage" in result.stdout
    assert "--help" in result.stdout
    assert "Select Electoral System" not in result.stdout
