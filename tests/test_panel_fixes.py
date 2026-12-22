"""Exercise UTF-8 output and preservation of existing dashboard files."""

import json
import pathlib
import sys

import pytest

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
import build_argmap_dashboard as dash


@pytest.mark.parametrize("existing", [False, True])
def test_lone_surrogate_leaves_output_untouched(tmp_path, capsys, existing):
    """Guard the input-error verdict and prevent creating or truncating a dashboard."""
    source = tmp_path / "map.json"
    output = tmp_path / "dashboard.html"
    source.write_text(json.dumps({"hypothesis": "Review \ud800 queue"}), encoding="utf-8")
    previous = b"<html>Previous dashboard</html>"
    if existing:
        output.write_bytes(previous)

    assert dash.main(["--no-timestamp", str(source), str(output)]) == dash.EXIT_INPUT_INVALID

    captured = capsys.readouterr()
    assert captured.out == ""
    assert str(source) in captured.err
    assert "not valid Unicode" in captured.err
    if existing:
        assert output.read_bytes() == previous
    else:
        assert not output.exists()


def test_valid_unicode_dashboard_reports_utf8_byte_count(tmp_path, capsys):
    """Guard rendering of valid Unicode and the reported size of the written page."""
    source = tmp_path / "map.json"
    output = tmp_path / "dashboard.html"
    hypothesis = "Revisão em São Paulo"
    source.write_text(json.dumps({"hypothesis": hypothesis}), encoding="utf-8")

    assert dash.main(["--no-timestamp", str(source), str(output)]) == dash.EXIT_OK

    payload = output.read_bytes()
    assert hypothesis in payload.decode("utf-8")
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.strip() == f"OK -> {output} ({len(payload)} bytes)"
