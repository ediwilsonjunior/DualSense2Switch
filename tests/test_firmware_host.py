"""Executa os testes em C do firmware no host (gcc + make, com ASan/UBSan)."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.skipif(shutil.which("make") is None or shutil.which("cc") is None, reason="make/cc ausentes")
def test_firmware_core_host_tests():
    result = subprocess.run(
        ["make", "-C", str(ROOT / "tests" / "firmware_host"), "test"],
        capture_output=True, text=True, timeout=300,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert " 0 falhas" in result.stdout
