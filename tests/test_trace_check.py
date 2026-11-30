import subprocess
import sys


def test_trace_check_lists_acceptance_subcriteria():
    result = subprocess.run(
        [sys.executable, "tools/trace_check.py"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "R01.a" in result.stdout
    assert "R13.b" in result.stdout
