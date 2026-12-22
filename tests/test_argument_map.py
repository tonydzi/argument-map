"""Behavior tests for the argument-map renderer and validator."""

import codecs
import json
import pathlib
import sys
from html.parser import HTMLParser

import pytest

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
import build_argmap_dashboard as dash
import validate_map as vm


MAP_LISTS = (
    "for_arguments",
    "against_arguments",
    "historical_analogs",
    "open_questions",
)
AXIS_TIERS = ("established", "emerging", "speculative", "fringe")
SCRIPT_PAYLOAD = "<script>alert(1)</script>"


@pytest.fixture
def run():
    """Give each test a fresh full run with every rendered optional section populated."""
    return {
        "hypothesis": "A shorter review queue helps teams ship.",
        "map": {
            "hypothesis": "A shorter review queue helps teams ship.",
            "confidence_tier": "emerging",
            "confidence_rationale": "Only two teams have tried it.",
            "for_arguments": [
                {"point": "Reviews finished faster.", "quality": "strong", "source_lens": "Operations"},
            ],
            "against_arguments": [
                {"point": "Defect rates were noisy.", "quality": "weak", "source_lens": "Skeptic"},
            ],
            "historical_analogs": ["The previous triage pilot"],
            "open_questions": ["Does the effect last?"],
            "decisive_experiment": {
                "description": "Assign teams to two queue policies.",
                "why_decisive": "Assignment reduces selection bias.",
                "rough_cost": "One week of staff time",
            },
            "map_summary": "The pilot merits a follow-up.",
            "verdict": "Proceed with a controlled pilot.",
            "pre_calibration_tier": "established",
            "calibration": {
                "claim_audits": [
                    {"claim": "Turnaround fell.", "support": "partial", "note": "Logs cover one team."},
                ],
                "calibrated_tier": "emerging",
                "tier_changed": True,
                "calibration_rationale": "The pilot was small.",
                "flags": ["Watch for seasonal effects."],
            },
        },
        "lenses": [
            {
                "lens": "Operations",
                "stance_summary": "Worth a small trial.",
                "confidence_note": "The sample is small.",
                "points": [
                    {
                        "claim": "Review waits fell.",
                        "direction": "for",
                        "evidence_quality": "moderate",
                        "reasoning": "Queue logs show shorter waits.",
                    },
                ],
            },
        ],
    }


class Tags(HTMLParser):
    """Collect opening tags and decoded attributes for structural assertions."""

    def __init__(self, page):
        super().__init__()
        self.tags = []
        self.feed(page)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def with_classes(self, *classes):
        """Return tags whose class tokens include all requested classes."""
        return [
            (tag, attrs)
            for tag, attrs in self.tags
            if set(classes).issubset(attrs.get("class", "").split())
        ]


def path_id(path):
    """Format a tuple of object keys and list indices as a JSON path."""
    return "$" + "".join(
        f"[{part}]" if isinstance(part, int) else f".{part}" for part in path
    )


def parent_at(data, path):
    """Find the container for the last key or index in a fixture path."""
    for part in path[:-1]:
        data = data[part]
    return data


def write_json(path, data, encoding="utf-8"):
    """Write a real JSON input file, keeping non-ASCII characters in the input."""
    path.write_text(json.dumps(data, ensure_ascii=False), encoding=encoding)
    return path


ESCAPED_FIELDS = [
    ("map", name)
    for name in (
        "hypothesis",
        "confidence_tier",
        "confidence_rationale",
        "map_summary",
        "verdict",
        "pre_calibration_tier",
    )
] + [
    ("map", side, 0, field)
    for side in ("for_arguments", "against_arguments")
    for field in ("point", "quality", "source_lens")
] + [
    ("map", "historical_analogs", 0),
    ("map", "open_questions", 0),
    ("map", "calibration", "calibration_rationale"),
    ("map", "calibration", "flags", 0),
] + [
    ("map", "decisive_experiment", field)
    for field in ("description", "why_decisive", "rough_cost")
] + [
    ("map", "calibration", "claim_audits", 0, field)
    for field in ("claim", "support", "note")
] + [
    ("lenses", 0, field) for field in ("lens", "stance_summary", "confidence_note")
] + [
    ("lenses", 0, "points", 0, field)
    for field in ("claim", "direction", "evidence_quality", "reasoning")
]


@pytest.mark.parametrize("path", ESCAPED_FIELDS, ids=path_id)
def test_renderer_escapes_each_field(run, path):
    """Guard each JSON-to-HTML text field independently against raw markup."""
    parent_at(run, path)[path[-1]] = SCRIPT_PAYLOAD
    page = dash.build(run)
    assert SCRIPT_PAYLOAD not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page
    assert all(tag != "script" for tag, _ in Tags(page).tags)

    if path == ("map", "hypothesis"):
        assert "<title>" in page
        title = page.split("<title>", 1)[1].split("</title>", 1)[0]
        assert "&lt;script&gt;" in title
        assert "&lt;script&gt;" in page.split("<body", 1)[1]


def test_renderer_escapes_outer_hypothesis_fallback(run):
    """Guard title and body escaping when a full run uses its outer hypothesis."""
    del run["map"]["hypothesis"]
    run["hypothesis"] = SCRIPT_PAYLOAD
    page = dash.build(run)

    assert SCRIPT_PAYLOAD not in page
    title, body = page.split("</title>", 1)
    assert "&lt;script&gt;" in title.split("<title>", 1)[1]
    assert "&lt;script&gt;" in body
    assert all(tag != "script" for tag, _ in Tags(page).tags)


def test_renderer_uses_fixed_classes_and_colors(run):
    """Guard attribute boundaries and the fixed fallbacks for unknown enum values."""
    payload = '"><img src=x onerror=alert(1)>'
    argument = run["map"]["for_arguments"][0]
    audit = run["map"]["calibration"]["claim_audits"][0]
    point = run["lenses"][0]["points"][0]
    run["map"]["confidence_tier"] = payload
    argument["quality"] = payload
    audit["support"] = payload
    point["direction"] = point["evidence_quality"] = payload

    page = dash.build(run)
    tags = Tags(page)
    assert payload not in page
    assert "&quot;&gt;&lt;img" in page
    assert all(tag not in {"img", "script"} and "onerror" not in attrs
               for tag, attrs in tags.tags)
    assert all(payload not in value for _, attrs in tags.tags
               for value in attrs.values() if value is not None)
    assert len(tags.with_classes("dir", "dir-context")) == 1
    assert all(attrs["class"].split() == ["dir", "dir-context"]
               for _, attrs in tags.with_classes("dir"))
    assert any(attrs.get("style") == "background:#bbbbbb"
               for _, attrs in tags.with_classes("badge"))
    assert [attrs.get("style") for _, attrs in tags.with_classes("ql")].count("color:#bbbbbb") == 2


def test_renderer_accepts_bare_map_and_full_run(run):
    """Guard the shared content of both shapes and the optional lens cards."""
    bare = dash.build(run["map"])
    without_lenses = dash.build({"hypothesis": run["hypothesis"], "map": run["map"]})
    full = dash.build(run)
    for page in (bare, without_lenses, full):
        for text in (
            run["hypothesis"],
            "Reviews finished faster.",
            "Defect rates were noisy.",
            "The previous triage pilot",
            "Does the effect last?",
            "Assign teams to two queue policies.",
            "Assignment reduces selection bias.",
            "One week of staff time",
            "The pilot merits a follow-up.",
            "Proceed with a controlled pilot.",
        ):
            assert text in page

    assert not Tags(bare).with_classes("lens")
    assert not Tags(without_lenses).with_classes("lens")
    assert [tag for tag, _ in Tags(full).with_classes("lens")] == ["details"]
    assert "Review waits fell." in full
    assert "Queue logs show shorter waits." in full


@pytest.mark.parametrize("mode", ["empty", "missing", "null", "string"])
def test_renderer_uses_placeholders_for_unavailable_lists(run, mode):
    """Guard argument, question, analog, audit, flag and lens placeholders."""
    cal = run["map"]["calibration"]
    list_fields = (
        [(run["map"], key) for key in MAP_LISTS]
        + [(cal, "claim_audits"), (cal, "flags"), (run, "lenses")]
    )
    for container, key in list_fields:
        if mode == "missing":
            del container[key]
        else:
            container[key] = {"empty": [], "null": None, "string": "not a list"}[mode]

    page = dash.build(run)
    assert len(Tags(page).with_classes("empty")) == len(list_fields)
    assert page.count(">none<") == len(list_fields)
    assert not Tags(page).with_classes("lens")
    assert "not a list" not in page


@pytest.mark.parametrize("points", [[], None, "not a list"])
def test_renderer_handles_unavailable_lens_points(run, points):
    """Guard the empty-points placeholder inside an otherwise usable lens."""
    run["lenses"][0]["points"] = points
    page = dash.build(run)
    assert len(Tags(page).with_classes("lens")) == 1
    assert len(Tags(page).with_classes("empty")) == 1
    assert ">none<" in page


def test_renderer_handles_malformed_nested_items(run):
    """Guard rendering when lists contain scalars and experiment data is malformed."""
    run["map"]["for_arguments"] = [None, "Loose argument"]
    run["map"]["against_arguments"] = [17]
    run["map"]["historical_analogs"] = [None, {"example": 1}]
    run["map"]["decisive_experiment"] = "not an experiment object"
    run["map"]["calibration"]["claim_audits"] = [False, "Loose audit"]
    run["lenses"][0]["points"] = [None, "Loose point"]
    run["lenses"].extend([None, 42])

    page = dash.build(run)
    assert len(Tags(page).with_classes("lens")) == 1
    for text in ("Loose argument", "Loose audit", "Loose point"):
        assert text in page
    assert "Cheapest decisive experiment" in page


@pytest.mark.parametrize("tier", [*AXIS_TIERS, "insufficient", "unknown", None])
def test_renderer_tier_meter(run, tier):
    """Guard the four meter cells, single active tier and abstention behavior."""
    if tier is None:
        del run["map"]["confidence_tier"]
    else:
        run["map"]["confidence_tier"] = tier

    page = dash.build(run)
    tags = Tags(page)
    assert len(tags.with_classes("tier")) == 4
    active = tags.with_classes("tier", "on")
    assert len(active) == int(tier in AXIS_TIERS)
    if active:
        assert f">{tier}</div>" in page.split('class="tier on"', 1)[1].split("</div>", 1)[0] + "</div>"
    assert ("Abstained:" in page) == (tier == "insufficient")


def test_renderer_supplies_missing_verdict(run):
    """Guard the default verdict and preserve an explicitly supplied verdict."""
    assert "Proceed with a controlled pilot." in dash.build(run)
    del run["map"]["verdict"]
    assert "No verdict - see the confidence tier and the open questions." in dash.build(run)


@pytest.mark.parametrize("mode", ["missing", "empty", "null", "string", "populated"])
def test_renderer_calibration_visibility(run, mode):
    """Guard visibility of the optional calibration block."""
    if mode == "missing":
        del run["map"]["calibration"]
    elif mode != "populated":
        run["map"]["calibration"] = {"empty": {}, "null": None, "string": "invalid"}[mode]
    assert ("Verification and calibration" in dash.build(run)) == (mode == "populated")


@pytest.mark.parametrize("changed", [True, False, "true", 1])
@pytest.mark.parametrize("has_previous_tier", [True, False])
def test_renderer_tier_revision_visibility(run, changed, has_previous_tier):
    """Guard the requirement for both a true boolean and a previous tier."""
    run["map"]["calibration"]["tier_changed"] = changed
    if not has_previous_tier:
        del run["map"]["pre_calibration_tier"]
    assert ("Tier revised" in dash.build(run)) == (changed is True and has_previous_tier)


@pytest.mark.parametrize("length", [119, 120, 121, 160])
def test_renderer_lens_teaser_length(run, length):
    """Guard the 120-character cutoff and retain the full stance in the card."""
    stance = "界" * length
    run["lenses"][0]["stance_summary"] = stance
    page = dash.build(run)
    teaser = page.split("<summary>", 1)[1].split("</summary>", 1)[0]
    expected = stance[:120] + ("..." if length > 120 else "")
    assert teaser.endswith(expected)
    assert teaser.count("界") == min(length, 120)
    assert teaser.endswith("...") == (length > 120)
    assert stance in page.split("</summary>", 1)[1]


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_cli_preserves_unicode_and_accepts_bom(run, tmp_path, capsys, encoding):
    """Guard UTF-8 input and output, including input with a byte order mark."""
    text = "Привет 世界 🧪 café"
    run["map"]["hypothesis"] = text
    run["map"]["for_arguments"][0]["point"] = text
    source = write_json(tmp_path / "map.json", run, encoding=encoding)
    output = tmp_path / "map.html"

    assert vm.main([str(source)]) == 0
    assert capsys.readouterr().out.startswith("OK")
    assert dash.main([str(source), str(output), "--no-timestamp"]) == 0
    raw = output.read_bytes()
    assert not raw.startswith(codecs.BOM_UTF8)
    page = raw.decode("utf-8")
    assert ("meta", {"charset": "utf-8"}) in Tags(page).tags
    assert page.count(text) == 3
    captured = capsys.readouterr()
    assert captured.out.strip() == f"OK -> {output} ({len(raw)} bytes)"
    assert captured.err == ""


def test_renderer_cli_timestamp_option(run, tmp_path):
    """Guard reproducible output with the flag and a generated footer by default."""
    source = write_json(tmp_path / "map.json", run)
    first, second, stamped = (tmp_path / name for name in ("first.html", "second.html", "stamped.html"))
    for output in (first, second):
        assert dash.main([str(source), str(output), "--no-timestamp"]) == 0
    assert first.read_bytes() == second.read_bytes()
    assert "Generated" not in first.read_text(encoding="utf-8")
    assert dash.main([str(source), str(stamped)]) == 0
    footer = stamped.read_text(encoding="utf-8").split('class="foot"', 1)[1]
    assert "Generated" in footer.split("</div>", 1)[0]


@pytest.mark.parametrize("main", [dash.main, vm.main], ids=["renderer", "validator"])
def test_cli_usage_error(main, capsys):
    """Guard argparse's usage exit code for both entry points."""
    with pytest.raises(SystemExit) as exc:
        main([])
    assert exc.value.code == 2
    assert "usage:" in capsys.readouterr().err.lower()


@pytest.mark.parametrize("mode", ["missing", "unreadable"])
def test_cli_read_errors(tmp_path, monkeypatch, capsys, mode):
    """Guard unreadable input diagnostics and ensure the renderer creates no output."""
    source = tmp_path / "input.json"
    output = tmp_path / "out.html"
    if mode == "unreadable":
        source.write_text("{}", encoding="utf-8")

        def deny_open(*args, **kwargs):
            """Simulate a read error consistently across platforms and users."""
            raise PermissionError("test input is unreadable")

        monkeypatch.setattr(dash, "open", deny_open, raising=False)
        monkeypatch.setattr(vm, "open", deny_open, raising=False)

    assert dash.main([str(source), str(output)]) == 3
    assert "cannot read" in capsys.readouterr().err.lower()
    assert not output.exists()
    assert vm.main([str(source)]) == 2
    assert "cannot read" in capsys.readouterr().err.lower()


@pytest.mark.parametrize("raw", [b'{"map":', b'{"value":"\xff"}'], ids=["malformed-json", "invalid-utf8"])
def test_cli_decode_errors(tmp_path, capsys, raw):
    """Guard both decoding failures and ensure neither produces a rendered file."""
    source = tmp_path / "input.json"
    output = tmp_path / "out.html"
    source.write_bytes(raw)

    assert dash.main([str(source), str(output)]) == 4
    assert "json" in capsys.readouterr().err.lower()
    assert not output.exists()
    assert vm.main([str(source)]) == 2
    assert "json" in capsys.readouterr().err.lower()


def test_renderer_cli_rejects_non_object(tmp_path, capsys):
    """Guard rejection of valid JSON with an invalid top-level shape."""
    source = write_json(tmp_path / "map.json", [])
    output = tmp_path / "out.html"
    assert dash.main([str(source), str(output)]) == 4
    assert "top level" in capsys.readouterr().err.lower()
    assert not output.exists()


def test_renderer_cli_reports_output_error(run, tmp_path, capsys):
    """Guard the exit code and diagnostic when the output parent is absent."""
    source = write_json(tmp_path / "map.json", run)
    output = tmp_path / "absent" / "out.html"
    assert dash.main([str(source), str(output)]) == 5
    captured = capsys.readouterr()
    assert "cannot write" in captured.err.lower()
    assert captured.out == ""
    assert not output.exists()


def test_validator_accepts_complete_and_minimal_maps(run):
    """Guard both shapes, optional keys, empty lists and ignored extra keys."""
    mp = run["map"]
    mp["extra"] = {"anything": True}
    run["lenses"][0]["points"][0]["extra"] = True
    run["extra"] = None
    assert vm.validate(run) == []
    assert vm.validate(mp) == []

    for field in ("verdict", "pre_calibration_tier", "calibration"):
        del mp[field]
    del mp["decisive_experiment"]["rough_cost"]
    for field in MAP_LISTS:
        mp[field] = []
    assert vm.validate(mp) == []
    assert vm.validate({"map": mp}) == []
    assert vm.validate({"map": mp, "lenses": []}) == []


@pytest.mark.parametrize("value", [None, [], "", 5, True])
def test_validator_non_object_has_one_root_problem(value):
    """Guard one root-level problem for any non-object JSON input."""
    problems = vm.validate(value)
    assert len(problems) == 1
    assert problems[0].startswith("$:")


@pytest.mark.parametrize("value", [None, [], "map", 5])
def test_validator_requires_object_in_full_run(run, value):
    """Guard the wrapper's map type and its diagnostic path."""
    run["map"] = value
    problems = vm.validate(run)
    assert len(problems) == 1
    assert problems[0].startswith("$.map:")


REQUIRED_FIELDS = [
    ("map", field)
    for field in (
        "hypothesis", "confidence_tier", "confidence_rationale", *MAP_LISTS,
        "decisive_experiment", "map_summary",
    )
] + [
    ("map", side, 0, field)
    for side in ("for_arguments", "against_arguments")
    for field in ("point", "quality", "source_lens")
] + [
    ("map", "decisive_experiment", field)
    for field in ("description", "why_decisive")
] + [
    ("map", "calibration", field)
    for field in ("claim_audits", "calibrated_tier", "tier_changed", "calibration_rationale", "flags")
] + [
    ("map", "calibration", "claim_audits", 0, field)
    for field in ("claim", "support", "note")
] + [
    ("lenses", 0, field)
    for field in ("lens", "stance_summary", "confidence_note", "points")
] + [
    ("lenses", 0, "points", 0, field)
    for field in ("claim", "direction", "evidence_quality", "reasoning")
]


@pytest.mark.parametrize("path", REQUIRED_FIELDS, ids=path_id)
def test_validator_reports_each_missing_required_field(run, path):
    """Guard each required field and the location of its missing-field problem."""
    del parent_at(run, path)[path[-1]]
    problems = vm.validate(run)
    assert len(problems) == 1
    assert problems[0].startswith(path_id(path) + ":")


@pytest.mark.parametrize("value", ["", " \t\n", None, 7])
@pytest.mark.parametrize(
    "path",
    [
        ("map", "hypothesis"),
        ("map", "confidence_rationale"),
        ("map", "map_summary"),
        ("map", "for_arguments", 0, "point"),
        ("map", "against_arguments", 0, "source_lens"),
        ("map", "historical_analogs", 0),
        ("map", "open_questions", 0),
        ("map", "decisive_experiment", "description"),
        ("map", "decisive_experiment", "why_decisive"),
        ("map", "calibration", "calibration_rationale"),
        ("map", "calibration", "claim_audits", 0, "claim"),
        ("map", "calibration", "claim_audits", 0, "note"),
        ("lenses", 0, "lens"),
        ("lenses", 0, "stance_summary"),
        ("lenses", 0, "confidence_note"),
        ("lenses", 0, "points", 0, "claim"),
        ("lenses", 0, "points", 0, "reasoning"),
    ],
    ids=path_id,
)
def test_validator_rejects_blank_and_non_string_text(run, path, value):
    """Guard non-empty strings, including indexed entries in text lists."""
    parent_at(run, path)[path[-1]] = value
    problems = vm.validate(run)
    assert len(problems) == 1
    assert problems[0].startswith(path_id(path) + ":")


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("map", "for_arguments"), {}),
        (("map", "against_arguments"), None),
        (("map", "historical_analogs"), "history"),
        (("map", "open_questions"), {}),
        (("map", "decisive_experiment"), []),
        (("map", "decisive_experiment", "rough_cost"), {}),
        (("map", "verdict"), 10),
        (("map", "for_arguments", 0), False),
        (("map", "against_arguments", 0), []),
        (("map", "calibration"), []),
        (("map", "calibration", "claim_audits"), "audit"),
        (("map", "calibration", "claim_audits", 0), None),
        (("map", "calibration", "flags"), {}),
        (("map", "calibration", "flags", 0), 1),
        (("map", "calibration", "tier_changed"), 1),
        (("map", "calibration", "tier_changed"), "true"),
        (("lenses",), {}),
        (("lenses", 0), "lens"),
        (("lenses", 0, "points"), {}),
        (("lenses", 0, "points", 0), 3),
    ],
)
def test_validator_reports_bad_nested_types(run, path, value):
    """Guard type errors at the container, field or item that caused them."""
    parent_at(run, path)[path[-1]] = value
    problems = vm.validate(run)
    assert len(problems) == 1
    assert problems[0].startswith(path_id(path) + ":")


ARGUMENT_QUALITIES = ("strong", "moderate", "weak", "theoretical")
ENUM_FIELDS = [
    (("map", "confidence_tier"), (*AXIS_TIERS, "insufficient")),
    (("map", "pre_calibration_tier"), (*AXIS_TIERS, "insufficient")),
    (("map", "calibration", "calibrated_tier"), (*AXIS_TIERS, "insufficient")),
    (("map", "for_arguments", 0, "quality"), ARGUMENT_QUALITIES),
    (("map", "against_arguments", 0, "quality"), ARGUMENT_QUALITIES),
    (("map", "calibration", "claim_audits", 0, "support"), ("supported", "partial", "unsupported")),
    (("lenses", 0, "points", 0, "direction"), ("for", "against", "context")),
    (("lenses", 0, "points", 0, "evidence_quality"), (*ARGUMENT_QUALITIES, "none")),
]


@pytest.mark.parametrize("path,allowed", ENUM_FIELDS, ids=[path_id(path) for path, _ in ENUM_FIELDS])
def test_validator_matches_enums_exactly(run, path, allowed):
    """Guard all allowed enum values, their exact spelling and field-specific choices."""
    container = parent_at(run, path)
    for value in allowed:
        container[path[-1]] = value
        if path[-1] in {"confidence_tier", "calibrated_tier"}:
            run["map"]["confidence_tier"] = value
            run["map"]["calibration"]["calibrated_tier"] = value
        assert vm.validate(run) == [], (path, value)

    bad_values = [allowed[0].upper(), f" {allowed[0]} ", "invented", None, []]
    if path[-1] == "quality":
        bad_values.append("none")
    for value in bad_values:
        container[path[-1]] = value
        problems = vm.validate(run)
        assert len(problems) == 1
        assert problems[0].startswith(path_id(path) + ":"), (path, value)


def test_validator_reports_both_calibration_cross_checks(run):
    """Guard mismatch and missing prior tier, then accept the corrected empty audit."""
    mp = run["map"]
    cal = mp["calibration"]
    cal["calibrated_tier"] = "fringe"
    del mp["pre_calibration_tier"]
    problems = vm.validate(mp)
    assert len(problems) == 2
    assert any(problem.startswith("$.confidence_tier:") for problem in problems)
    assert any(problem.startswith("$.pre_calibration_tier:") for problem in problems)

    cal["tier_changed"] = False
    cal["calibrated_tier"] = mp["confidence_tier"]
    cal["claim_audits"] = []
    cal["flags"] = []
    run["lenses"][0]["points"] = []
    assert vm.validate(run) == []


def test_validator_cli_reports_all_problems_on_separate_lines(run, tmp_path, capsys):
    """Guard status 1, one stdout line per problem and an accurate stderr count."""
    run["map"]["confidence_rationale"] = " "
    run["map"]["for_arguments"][0]["quality"] = "Strong"
    source = write_json(tmp_path / "invalid.json", run)

    assert vm.main([str(source)]) == 1
    captured = capsys.readouterr()
    lines = captured.out.splitlines()
    assert len(lines) == 2
    assert {line.split(":", 1)[0] for line in lines} == {
        "$.map.confidence_rationale",
        "$.map.for_arguments[0].quality",
    }
    assert "2 problem" in captured.err.lower()


def test_demo_validates_and_renders(tmp_path, capsys):
    """Guard interoperability of both command entry points on the shipped example."""
    demo = SCRIPTS.parent / "examples" / "demo-map.json"
    data = json.loads(demo.read_text(encoding="utf-8-sig"))
    assert vm.validate(data) == []
    assert vm.main([str(demo)]) == 0
    captured = capsys.readouterr()
    assert captured.out.startswith("OK")
    assert captured.err == ""

    output = tmp_path / "demo.html"
    assert dash.main([str(demo), str(output), "--no-timestamp"]) == 0
    tags = Tags(output.read_text(encoding="utf-8"))
    assert tags.with_classes("lens")
    assert any(tag == "title" for tag, _ in tags.tags)
    assert all(tag != "script" for tag, _ in tags.tags)
