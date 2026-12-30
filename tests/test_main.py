"""Tests for the command-line entry point."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_help_prints_usage_and_exits():
    result = subprocess.run(
        [sys.executable, "-m", "votervis", "--help"],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert "usage" in result.stdout
    assert "--help" in result.stdout
    assert "Select Electoral System" not in result.stdout
