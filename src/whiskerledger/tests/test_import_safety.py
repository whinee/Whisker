from __future__ import annotations

import os
import subprocess
import sys

import pytest


def test_import_whiskerledger_without_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify package import does not require MEMORY_API_KEY to be set."""
    monkeypatch.delenv("MEMORY_API_KEY", raising=False)
    import whiskerledger

    assert hasattr(whiskerledger, "__version__")
    assert whiskerledger.__version__ == "0.1.0"


def test_import_whiskerledger_in_clean_subprocess() -> None:
    """Verify import whiskerledger in completely isolated environment without API key."""
    env = {k: v for k, v in os.environ.items() if k != "MEMORY_API_KEY"}
    code = "import whiskerledger\n" "assert hasattr(whiskerledger, '__version__')\n"
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert result.returncode == 0, f"Import failed: {result.stderr}"
