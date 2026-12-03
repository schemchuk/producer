import subprocess
import sys

import pytest

from producer import __version__
from producer.cli import main


def test_version_flag_prints_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])
    assert exit_info.value.code == 0
    assert capsys.readouterr().out.strip() == f"producer {__version__}"


def test_no_arguments_prints_help(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    assert "usage: producer" in capsys.readouterr().out


def test_module_runs_as_script() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "producer", "--version"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == f"producer {__version__}"
