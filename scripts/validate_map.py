#!/usr/bin/env python3
"""Validate an argument map JSON file against the documented schema.

What it does: checks the shape described in schema/argument-map.schema.md (required fields, types,
allowed enum values) and prints every problem it finds, one per line, with the JSON path of the field.
Why: the map is written by language models; a missing list or a made-up tier name should be caught
before the page is rendered or the map is passed on.

Usage:
    python scripts/validate_map.py <map.json>

Accepted input shapes: the bare map object, or the full run object {"hypothesis", "lenses", "map"}.

Exit codes:
    0  the map is valid ("OK ..." on stdout)
    1  the map has problems (the list on stdout, a count on stderr)
    2  wrong command line, file missing or unreadable, not valid UTF-8 JSON

Does NOT: check whether the claims are true, whether sources exist, or whether the wording of the
"verdict" field is neutral; it checks structure only. Unknown extra keys are allowed and ignored.
Standard library only.
"""
import argparse
import json
import sys

EXIT_VALID = 0
EXIT_PROBLEMS = 1
EXIT_UNUSABLE = 2

TIERS = ("established", "emerging", "speculative", "fringe", "insufficient")
ARGUMENT_QUALITIES = ("strong", "moderate", "weak", "theoretical")
EVIDENCE_QUALITIES = ("strong", "moderate", "weak", "theoretical", "none")
DIRECTIONS = ("for", "against", "context")
SUPPORT_LEVELS = ("supported", "partial", "unsupported")


def _text(obj, name, path, problems, required=True):
    """Check that obj[name] is a non-empty string. Appends a problem line otherwise.

    With required=False a missing key is fine, but a present key must still be a non-empty string.
    """
    if name not in obj:
        if required:
            problems.append(f"{path}.{name}: missing (required string)")
        return
    value = obj[name]
    if not isinstance(value, str):
        problems.append(f"{path}.{name}: must be a string, got {type(value).__name__}")
    elif not value.strip():
        problems.append(f"{path}.{name}: must not be empty")


def _enum(obj, name, allowed, path, problems, required=True):
    """Check that obj[name] is one of the allowed lower-case strings (exact match)."""
    if name not in obj:
        if required:
            problems.append(f"{path}.{name}: missing (required, one of {', '.join(allowed)})")
        return
    value = obj[name]
    if not isinstance(value, str) or value not in allowed:
        problems.append(f"{path}.{name}: must be one of {', '.join(allowed)}; got {json.dumps(value, ensure_ascii=False)}")


def _list(obj, name, path, problems, required=True):
    """Return obj[name] if it is a list; otherwise record a problem and return None.

    An empty list is valid: a map may honestly have no arguments on one side.
    """
    if name not in obj:
        if required:
            problems.append(f"{path}.{name}: missing (required list)")
        return None
    value = obj[name]
    if not isinstance(value, list):
        problems.append(f"{path}.{name}: must be a list, got {type(value).__name__}")
        return None
    return value


def _string_list(obj, name, path, problems, required=True):
    """Check that obj[name] is a list whose items are all non-empty strings."""
    items = _list(obj, name, path, problems, required)
    for i, item in enumerate(items or []):
        if not isinstance(item, str):
            problems.append(f"{path}.{name}[{i}]: must be a string, got {type(item).__name__}")
        elif not item.strip():
            problems.append(f"{path}.{name}[{i}]: must not be empty")


def _arguments(mp, name, path, problems):
    """Check one side of the map: a list of {point, quality, source_lens} objects."""
    items = _list(mp, name, path, problems)
    for i, item in enumerate(items or []):
        here = f"{path}.{name}[{i}]"
        if not isinstance(item, dict):
            problems.append(f"{here}: must be an object, got {type(item).__name__}")
            continue
        _text(item, "point", here, problems)
        _enum(item, "quality", ARGUMENT_QUALITIES, here, problems)
        _text(item, "source_lens", here, problems)


def _calibration(mp, path, problems):
    """Check the optional verifier block and its agreement with the map's tier.

    When "calibration" is present, the map's confidence_tier must equal calibration.calibrated_tier,
    because the verifier's tier replaces the synthesis tier. When calibration.tier_changed is true,
    the map must keep the earlier tier in "pre_calibration_tier".
    """
    if "pre_calibration_tier" in mp:
        _enum(mp, "pre_calibration_tier", TIERS, path, problems)
    if "calibration" not in mp:
        return
    cal = mp["calibration"]
    here = f"{path}.calibration"
    if not isinstance(cal, dict):
        problems.append(f"{here}: must be an object, got {type(cal).__name__}")
        return
    audits = _list(cal, "claim_audits", here, problems)
    for i, audit in enumerate(audits or []):
        item_path = f"{here}.claim_audits[{i}]"
        if not isinstance(audit, dict):
            problems.append(f"{item_path}: must be an object, got {type(audit).__name__}")
            continue
        _text(audit, "claim", item_path, problems)
        _enum(audit, "support", SUPPORT_LEVELS, item_path, problems)
        _text(audit, "note", item_path, problems)
    _enum(cal, "calibrated_tier", TIERS, here, problems)
    if "tier_changed" not in cal:
        problems.append(f"{here}.tier_changed: missing (required boolean)")
    elif not isinstance(cal["tier_changed"], bool):
        problems.append(f"{here}.tier_changed: must be true or false, got {type(cal['tier_changed']).__name__}")
    _text(cal, "calibration_rationale", here, problems)
    _string_list(cal, "flags", here, problems)

    # Cross-field rules run only on valid tiers, so one bad enum does not produce a second finding.
    calibrated = cal.get("calibrated_tier")
    tier = mp.get("confidence_tier")
    if calibrated in TIERS and tier in TIERS and calibrated != tier:
        problems.append(f"{path}.confidence_tier: is {tier!r} but calibration.calibrated_tier is {calibrated!r}; "
                        "the calibrated tier must be the map's tier")
    if cal.get("tier_changed") is True and "pre_calibration_tier" not in mp:
        problems.append(f"{path}.pre_calibration_tier: missing, but calibration.tier_changed is true")


def _map(mp, path, problems):
    """Check the map object itself (the merged result of the synthesis step)."""
    _text(mp, "hypothesis", path, problems)
    _enum(mp, "confidence_tier", TIERS, path, problems)
    _text(mp, "confidence_rationale", path, problems)
    _arguments(mp, "for_arguments", path, problems)
    _arguments(mp, "against_arguments", path, problems)
    _string_list(mp, "historical_analogs", path, problems)
    _string_list(mp, "open_questions", path, problems)
    if "decisive_experiment" not in mp:
        problems.append(f"{path}.decisive_experiment: missing (required object)")
    elif not isinstance(mp["decisive_experiment"], dict):
        problems.append(f"{path}.decisive_experiment: must be an object, got {type(mp['decisive_experiment']).__name__}")
    else:
        # rough_cost is the only optional field of the experiment: a map may not know the cost yet.
        here = f"{path}.decisive_experiment"
        _text(mp["decisive_experiment"], "description", here, problems)
        _text(mp["decisive_experiment"], "why_decisive", here, problems)
        _text(mp["decisive_experiment"], "rough_cost", here, problems, required=False)
    _text(mp, "map_summary", path, problems)
    _text(mp, "verdict", path, problems, required=False)
    _calibration(mp, path, problems)


def _lenses(data, problems):
    """Check the optional raw lens outputs of a full run object."""
    lenses = _list(data, "lenses", "$", problems, required=False)
    for i, lens in enumerate(lenses or []):
        here = f"$.lenses[{i}]"
        if not isinstance(lens, dict):
            # Report the wrong type once and skip its fields: they cannot be read from a non-object.
            problems.append(f"{here}: must be an object, got {type(lens).__name__}")
            continue
        _text(lens, "lens", here, problems)
        _text(lens, "stance_summary", here, problems)
        _text(lens, "confidence_note", here, problems)
        points = _list(lens, "points", here, problems)
        for j, point in enumerate(points or []):
            point_path = f"{here}.points[{j}]"
            if not isinstance(point, dict):
                problems.append(f"{point_path}: must be an object, got {type(point).__name__}")
                continue
            _text(point, "claim", point_path, problems)
            _enum(point, "direction", DIRECTIONS, point_path, problems)
            _enum(point, "evidence_quality", EVIDENCE_QUALITIES, point_path, problems)
            _text(point, "reasoning", point_path, problems)


def validate(data):
    """Validate parsed JSON and return a list of problem strings (empty list = valid).

    Input: any parsed JSON value. A top-level object with a "map" key is treated as a full run object
    (its "map" must be an object; "lenses", if present, is checked too). Any other object is treated
    as a bare map. Each problem starts with a JSON path such as "$.map.for_arguments[0].quality".
    Never raises on malformed data and never changes the input.
    """
    problems = []
    if not isinstance(data, dict):
        return [f"$: the top level must be a JSON object, got {type(data).__name__}"]
    if "map" in data:
        if isinstance(data["map"], dict):
            _map(data["map"], "$.map", problems)
        else:
            problems.append(f"$.map: must be an object, got {type(data['map']).__name__}")
        if "hypothesis" in data:
            _text(data, "hypothesis", "$", problems)
        _lenses(data, problems)
    else:
        _map(data, "$", problems)
        if "lenses" in data:
            _lenses(data, problems)
    return problems


def main(argv=None):
    """Command-line entry point. Returns the process exit code (see the module docstring)."""
    parser = argparse.ArgumentParser(description="Validate an argument map JSON file against the documented schema.")
    parser.add_argument("map_json", help="JSON file: a bare map object or a full run object with 'map' and 'lenses'")
    args = parser.parse_args(argv)
    try:
        with open(args.map_json, "rb") as f:
            raw = f.read()
    except OSError as e:
        print(f"error: cannot read input file {args.map_json}: {e.strerror or e}", file=sys.stderr)
        return EXIT_UNUSABLE
    try:
        data = json.loads(raw.decode("utf-8-sig"))  # utf-8-sig also accepts a file saved with a BOM
        # A lone surrogate ("\\ud800") parses as JSON but cannot be printed or written to a page.
        json.dumps(data, ensure_ascii=False).encode("utf-8")
    except (UnicodeDecodeError, ValueError, RecursionError) as e:
        print(f"error: {args.map_json} is not valid UTF-8 JSON: {e}", file=sys.stderr)
        return EXIT_UNUSABLE
    problems = validate(data)
    if problems:
        for line in problems:
            print(line)
        print(f"INVALID: {len(problems)} problem(s) in {args.map_json}", file=sys.stderr)
        return EXIT_PROBLEMS
    print(f"OK: {args.map_json} is a valid argument map")
    return EXIT_VALID


if __name__ == "__main__":
    sys.exit(main())
