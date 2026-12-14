"""Tests for file loading, validation, and output writing."""

import json

import pytest

from rl_circuit_simulator.cli import main
from rl_circuit_simulator.files import (
    CircuitFileError,
    load_circuit,
    validate_circuit,
)

RL_DATA = {
    "name": "rl-charging",
    "circuit": {
        "type": "rl",
        "voltage_v": 9.0,
        "resistance_ohm": 100.0,
        "inductance_h": 0.1,
        "initial_current_a": 0.0,
    },
    "simulation": {"duration_s": 0.0005, "step_s": 0.00005},
}

OHM_DATA = {
    "name": "ohm-demo",
    "circuit": {"type": "ohm", "voltage_v": 9.0, "resistance_ohm": 100.0},
}


def write_input(tmp_path, data, filename="circuit.json"):
    path = tmp_path / filename
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


# --- loading + validation -----------------------------------------------------


def test_load_valid_rl():
    spec = validate_circuit(RL_DATA, default_name="fallback")
    assert spec.name == "rl-charging"
    assert spec.kind == "rl"
    assert spec.voltage_v == 9.0
    assert spec.resistance_ohm == 100.0
    assert spec.inductance_h == 0.1
    assert spec.duration_s == 0.0005
    assert spec.step_s == 0.00005


def test_load_valid_ohm():
    spec = validate_circuit(OHM_DATA, default_name="fallback")
    assert spec.kind == "ohm"
    assert spec.voltage_v == 9.0
    assert spec.resistance_ohm == 100.0
    assert spec.current_a is None


def test_name_defaults_to_filename(tmp_path):
    data = {k: v for k, v in RL_DATA.items() if k != "name"}
    path = tmp_path / "my_circuit.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert load_circuit(path).name == "my_circuit"


def test_unknown_top_level_key(tmp_path):
    path = write_input(tmp_path, RL_DATA | {"extra": 1})
    with pytest.raises(CircuitFileError) as excinfo:
        load_circuit(path)
    assert any("unknown key 'extra'" in e for e in excinfo.value.errors)


def test_unknown_circuit_key_typo(tmp_path):
    data = json.loads(json.dumps(RL_DATA))
    data["circuit"]["inductence_h"] = data["circuit"].pop("inductance_h")
    path = write_input(tmp_path, data)
    with pytest.raises(CircuitFileError) as excinfo:
        load_circuit(path)
    assert any("unknown key 'inductence_h'" in e for e in excinfo.value.errors)


def test_missing_required_field(tmp_path):
    data = json.loads(json.dumps(RL_DATA))
    del data["circuit"]["inductance_h"]
    path = write_input(tmp_path, data)
    with pytest.raises(CircuitFileError) as excinfo:
        load_circuit(path)
    assert any("circuit.inductance_h: missing required field" in e
               for e in excinfo.value.errors)


def test_wrong_type_rejected(tmp_path):
    data = json.loads(json.dumps(RL_DATA))
    data["circuit"]["voltage_v"] = "nine volts"
    path = write_input(tmp_path, data)
    with pytest.raises(CircuitFileError) as excinfo:
        load_circuit(path)
    assert any("circuit.voltage_v: must be a number" in e for e in excinfo.value.errors)


def test_bool_rejected_as_number(tmp_path):
    data = json.loads(json.dumps(RL_DATA))
    data["circuit"]["voltage_v"] = True
    path = write_input(tmp_path, data)
    with pytest.raises(CircuitFileError):
        load_circuit(path)


def test_nan_rejected(tmp_path):
    # json.dumps writes NaN literally; the loader must refuse it.
    data = json.loads(json.dumps(RL_DATA))
    data["circuit"]["voltage_v"] = float("nan")
    path = write_input(tmp_path, data)
    with pytest.raises(CircuitFileError) as excinfo:
        load_circuit(path)
    assert any("NaN" in e for e in excinfo.value.errors)


def test_step_must_not_exceed_duration(tmp_path):
    data = json.loads(json.dumps(RL_DATA))
    data["simulation"]["step_s"] = 0.01
    path = write_input(tmp_path, data)
    with pytest.raises(CircuitFileError) as excinfo:
        load_circuit(path)
    assert any("must be <= duration_s" in e for e in excinfo.value.errors)


def test_simulation_forbidden_for_ohm(tmp_path):
    data = OHM_DATA | {"simulation": {"duration_s": 1.0, "step_s": 0.1}}
    path = write_input(tmp_path, data)
    with pytest.raises(CircuitFileError) as excinfo:
        load_circuit(path)
    assert any("not used by 'ohm'" in e for e in excinfo.value.errors)


def test_ohm_needs_exactly_two_values(tmp_path):
    data = {"circuit": {"type": "ohm", "voltage_v": 9.0}}
    path = write_input(tmp_path, data)
    with pytest.raises(CircuitFileError) as excinfo:
        load_circuit(path)
    assert any("exactly two of" in e for e in excinfo.value.errors)


def test_all_errors_collected_at_once(tmp_path):
    data = json.loads(json.dumps(RL_DATA))
    del data["circuit"]["inductance_h"]
    data["simulation"]["duration_s"] = "long"
    path = write_input(tmp_path, data)
    with pytest.raises(CircuitFileError) as excinfo:
        load_circuit(path)
    assert len(excinfo.value.errors) == 2


def test_invalid_json_syntax(tmp_path):
    path = tmp_path / "broken.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(CircuitFileError) as excinfo:
        load_circuit(path)
    assert any("invalid JSON" in e for e in excinfo.value.errors)


def test_missing_file(tmp_path):
    with pytest.raises(CircuitFileError) as excinfo:
        load_circuit(tmp_path / "nope.json")
    assert any("cannot read file" in e for e in excinfo.value.errors)


# --- end-to-end `run` command ---------------------------------------------------


def test_run_rl_writes_four_files(tmp_path, capsys):
    input_path = write_input(tmp_path, RL_DATA)
    out_dir = tmp_path / "out"
    exit_code = main(["run", str(input_path), "--out-dir", str(out_dir)])
    out = capsys.readouterr().out

    assert exit_code == 0
    assert "charging" in out

    result_json = json.loads((out_dir / "rl-charging.json").read_text())
    assert result_json["name"] == "rl-charging"
    assert result_json["derived"]["time_constant_s"] == pytest.approx(0.001)
    assert len(result_json["series"]["times_s"]) == 11  # 0.0005/0.00005 + 1

    csv_lines = (out_dir / "rl-charging.csv").read_text().splitlines()
    assert csv_lines[0] == "t_s,I_a"
    assert len(csv_lines) == 12

    assert (out_dir / "rl-charging.png").stat().st_size > 0

    report = (out_dir / "rl-charging.md").read_text()
    assert "rl-charging" in report
    assert "time_constant_s" in report


def test_run_ohm_writes_json_and_report_only(tmp_path, capsys):
    input_path = write_input(tmp_path, OHM_DATA)
    out_dir = tmp_path / "out"
    exit_code = main(["run", str(input_path), "--out-dir", str(out_dir)])

    assert exit_code == 0
    assert (out_dir / "ohm-demo.json").exists()
    assert (out_dir / "ohm-demo.md").exists()
    assert not (out_dir / "ohm-demo.csv").exists()
    assert not (out_dir / "ohm-demo.png").exists()


def test_run_reports_validation_errors(tmp_path, capsys):
    input_path = write_input(tmp_path, {"circuit": {"type": "rl"}})
    exit_code = main(["run", str(input_path), "--out-dir", str(tmp_path / "out")])
    err = capsys.readouterr().err

    assert exit_code == 2
    assert err.count("error:") >= 3  # several missing fields reported together


def test_run_no_plot_flag(tmp_path):
    input_path = write_input(tmp_path, RL_DATA)
    out_dir = tmp_path / "out"
    main(["run", str(input_path), "--out-dir", str(out_dir), "--no-plot"])
    assert (out_dir / "rl-charging.json").exists()
    assert not (out_dir / "rl-charging.png").exists()