from typer.testing import CliRunner

from parakh.cli import app


def test_version_prints_installed_version():
    result = CliRunner().invoke(app, ["version"])
    assert result.exit_code == 0
    assert result.output.strip() == "0.1.0"
