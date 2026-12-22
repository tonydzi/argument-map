"""Test rejection of unpaired surrogate characters in argument maps."""

import json
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validate_map.py"
DEMO = ROOT / "examples" / "demo-map.json"


@pytest.mark.parametrize("field", ["confidence_tier", "point"])
def test_unpaired_surrogate_is_a_clean_error(tmp_path, field):
    """Reject an unpaired surrogate in either an enum or an argument point."""
    data = json.loads(DEMO.read_text(encoding="utf-8"))
    argument_map = data.get("map", data)
    if field == "confidence_tier":
        argument_map["confidence_tier"] = "\ud800"
    else:
        argument_map["for_arguments"][0]["point"] = "\ud800"
    source = tmp_path / "surrogate.json"
    source.write_text(json.dumps(data, ensure_ascii=True), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(source)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2, result.stdout + result.stderr
    assert "Traceback" not in result.stderr


def test_original_demo_remains_valid():
    """Accept the unmodified example map."""
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(DEMO)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
