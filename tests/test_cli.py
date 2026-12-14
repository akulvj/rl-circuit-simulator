"""Smoke tests for the command-line interface."""

from rl_circuit_simulator.cli import main


def test_ohm_command_prints_result(capsys):
    exit_code = main(["ohm", "-v", "9", "-r", "100"])
    out = capsys.readouterr().out
    assert exit_code == 0
    assert "0.09" in out  # current in A
    assert "0.81" in out  # power in W


def test_ohm_command_rejects_bad_input(capsys):
    exit_code = main(["ohm", "-v", "9"])  # only one value given
    assert exit_code == 2
    assert "error" in capsys.readouterr().err


def test_rl_command_runs_and_writes_plot(tmp_path, capsys):
    png = tmp_path / "rl.png"
    exit_code = main([
        "rl", "-v", "9", "-r", "100", "-l", "0.1",
        "--duration", "0.005", "--plot", str(png),
    ])
    out = capsys.readouterr().out
    assert exit_code == 0
    assert png.exists() and png.stat().st_size > 0
    assert "charging" in out


def test_rl_decay_command(capsys):
    exit_code = main([
        "rl", "-v", "0", "-r", "100", "-l", "0.1",
        "--i0", "0.5", "--duration", "0.005",
    ])
    out = capsys.readouterr().out
    assert exit_code == 0
    assert "decaying" in out