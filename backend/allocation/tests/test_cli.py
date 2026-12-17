import json
from pathlib import Path
import subprocess
import sys

import pytest

BACKEND = Path(__file__).resolve().parents[2]
SAMPLE = BACKEND / "allocation" / "sample"


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "allocation.cli", *args],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        check=False,
    )


def test_sample_prints_reproducible_greedy_output():
    process = run_cli("--input", str(SAMPLE / "input.json"), "--mode", "GREEDY")

    assert process.returncode == 0, process.stderr
    assert process.stdout == (SAMPLE / "output.json").read_text()
    result = json.loads(process.stdout)
    assert result["solver_used"] == "GREEDY"
    assert {line["resource_type"] for line in result["allocations"]} == {
        "BLANKETS", "WINTER_CLOTHES", "FOOD"
    }
    assert len({line["depot_id"] for line in result["allocations"]}) == 3
    assert any(
        line["request_id"] == "REQ-0001" and line["resource_type"] == "BLANKETS"
        for line in result["allocations"]
    )
    assert {"request_id": "REQ-0001", "resource_type": "BLANKETS", "quantity": 10} in result["unmet"]


def test_mode_override_and_output_file(tmp_path):
    source = tmp_path / "input.json"
    target = tmp_path / "output.json"
    payload = json.loads((SAMPLE / "input.json").read_text())
    payload["solver_mode"] = "UNKNOWN"
    source.write_text(json.dumps(payload))

    process = run_cli("--input", str(source), "--mode", "HYBRID", "--output", str(target))

    assert process.returncode == 0, process.stderr
    assert process.stdout == ""
    assert target.read_text() == (SAMPLE / "output.json").read_text()
    assert json.loads(source.read_text())["solver_mode"] == "UNKNOWN"


@pytest.mark.parametrize("contents, message", [
    ("{", "Allocation failed"),
    ('{"solver_mode": "GREEDY"}', "Invalid allocation input"),
])
def test_invalid_input_exits_without_writing_output(tmp_path, contents, message):
    source = tmp_path / "input.json"
    target = tmp_path / "output.json"
    source.write_text(contents)

    process = run_cli("--input", str(source), "--output", str(target))

    assert process.returncode == 1
    assert message in process.stderr
    assert process.stdout == ""
    assert not target.exists()
