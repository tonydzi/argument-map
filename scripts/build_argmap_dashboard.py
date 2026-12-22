#!/usr/bin/env python3
"""Render an argument map (JSON) as one self-contained HTML page.

What it does: reads a JSON argument map, builds a single HTML document (inline CSS, no scripts, no
external assets) and writes it to the output path.
Why: a map with 10-20 claims, a confidence tier and an audit is hard to read as raw JSON; one static
page can be opened in any browser, mailed, or attached to a ticket.

Usage:
    python scripts/build_argmap_dashboard.py <map.json> <out.html> [--no-timestamp]

Accepted input shapes (see schema/argument-map.schema.md):
    1. the bare map object:   {"hypothesis": ..., "confidence_tier": ..., "for_arguments": [...], ...}
    2. the full run object:   {"hypothesis": ..., "lenses": [...], "map": {...}}

Exit codes:
    0  page written
    2  wrong command line (printed by argparse)
    3  input file missing or unreadable
    4  input is not valid JSON, not UTF-8, or its top level is not a JSON object
    5  output file could not be written

Safety: every value taken from the JSON is HTML-escaped before it reaches the page. Colours and CSS
class names come only from the fixed tables in this file, never from the input.

Does NOT: validate the map against the schema (run scripts/validate_map.py for that), fetch anything
from the network, judge the hypothesis, or need any package outside the Python standard library.
"""
import argparse
import html
import json
import sys
from datetime import datetime

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_INPUT_MISSING = 3
EXIT_INPUT_INVALID = 4
EXIT_OUTPUT_FAILED = 5

# Evidence quality -> badge colour. Unknown values fall back to grey.
QUALITY_COLOR = {
    "strong": "#1a9850", "moderate": "#66bd63", "weak": "#fdae61",
    "theoretical": "#74add1", "none": "#bbbbbb",
}
FALLBACK_COLOR = "#bbbbbb"

# The four tiers that form the left-to-right meter, in order.
TIER_AXIS = ["established", "emerging", "speculative", "fringe"]
# Tier -> (colour, plain-words description). "insufficient" is off the axis: the map abstains.
TIER_INFO = {
    "established": ("#1a9850", "Well replicated"),
    "emerging": ("#66bd63", "Some results, little data"),
    "speculative": ("#fdae61", "A hypothesis with almost no data"),
    "fringe": ("#d73027", "Outside the current consensus"),
    "insufficient": ("#9aa0a6", "Not enough evidence to place it on the scale"),
}
SUPPORT_COLOR = {"supported": "#1a9850", "partial": "#fdae61", "unsupported": "#d73027"}
# Lens point directions that have their own CSS class; anything else is shown as "context".
DIRECTIONS = ("for", "against", "context")

NO_VERDICT = "No verdict - see the confidence tier and the open questions."
EMPTY = '<div class="empty">none</div>'
EMPTY_LI = '<li class="empty">none</li>'

CSS = """
:root{--bg:#0f1115;--card:#191c23;--txt:#e8eaed;--mut:#9aa0a6;--line:#2a2e37;--for:#1a9850;--against:#d73027}
*{box-sizing:border-box}
body{margin:0;font:15px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--txt);padding:24px}
.wrap{max-width:1100px;margin:0 auto}
h1{font-size:21px;margin:0 0 4px} .sub{color:var(--mut);font-size:13px;margin-bottom:18px}
.hyp{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px;margin-bottom:18px}
.hyp .label{color:var(--mut);font-size:12px;text-transform:uppercase;letter-spacing:.5px}
.hyp .h{font-size:18px;margin-top:4px}
.meter{display:flex;gap:6px;margin:14px 0}
.tier{flex:1;text-align:center;padding:8px 4px;border-radius:8px;background:#23262e;color:var(--mut);font-size:13px;border:1px solid var(--line)}
.tier.on{font-weight:700;color:#fff}
.tdesc{color:var(--mut);font-size:13px;margin-top:-4px}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:18px 0}
@media(max-width:760px){.cols{grid-template-columns:1fr}}
.col{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px}
.col h2{font-size:15px;margin:0 0 12px;padding-bottom:8px;border-bottom:2px solid}
.col.for h2{border-color:var(--for);color:#6fd39a} .col.against h2{border-color:var(--against);color:#f08a80}
.arg{display:flex;gap:10px;margin-bottom:10px;align-items:flex-start}
.badge{flex:none;font-size:11px;color:#08130c;padding:2px 7px;border-radius:6px;font-weight:700;margin-top:2px;min-width:64px;text-align:center}
.arg-body .pt{font-size:14px} .lens-tag{color:var(--mut);font-size:11px;margin-top:2px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
@media(max-width:760px){.grid2{grid-template-columns:1fr}}
.box{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;margin-bottom:16px}
.box h2{font-size:15px;margin:0 0 10px}
.calib{border-left:3px solid #b48ead}
.exp{background:linear-gradient(135deg,#13243a,#0f1115);border:1px solid #2d4a6b}
.exp .why{color:var(--mut);font-size:13px;margin-top:6px}
ul{margin:6px 0;padding-left:20px} li{margin:4px 0}
.empty{color:var(--mut)}
.lens{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px;margin-bottom:8px}
.lens summary{cursor:pointer} .ss{color:var(--txt);font-size:13px} .cn{color:var(--mut);font-size:12px}
.pts{font-size:13px} .dir{font-size:11px;padding:1px 5px;border-radius:4px}
.dir-for{background:#143b27;color:#6fd39a} .dir-against{background:#3b1414;color:#f08a80} .dir-context{background:#23262e;color:var(--mut)}
.summary-box{background:var(--card);border-left:3px solid #74add1;border-radius:8px;padding:14px 16px;margin-bottom:18px;font-size:15px}
.foot{color:var(--mut);font-size:12px;text-align:center;margin-top:24px}
.noverd{color:#f0c674;font-size:13px;margin-top:8px}
.abstain{color:#9aa0a6;font-size:13px;margin-top:8px}
"""


def esc(x):
    """HTML-escape any JSON value for use in text or a quoted attribute.

    None becomes an empty string; numbers, booleans, lists and dicts are converted with str() first.
    Escapes & < > " and ' so the result is safe both between tags and inside quoted attributes.
    """
    return html.escape(str(x if x is not None else ""), quote=True)


def as_list(x):
    """Return x if it is a list, otherwise an empty list.

    Why: the page must still render when a field that should be a list is missing, null or of the
    wrong type. The validator is the place that reports such problems; the renderer only survives them.
    """
    return x if isinstance(x, list) else []


def as_dict(x):
    """Return x if it is a dict (JSON object), otherwise an empty dict. Same reason as as_list."""
    return x if isinstance(x, dict) else {}


def key(x):
    """Normalise a value used as a lookup key (tier, quality, direction): lower-case, trimmed string.

    A non-string value gives an empty key, so it can never match a table entry.
    """
    return x.strip().lower() if isinstance(x, str) else ""


def arg_rows(items):
    """Render a list of for/against arguments as badge + text rows.

    Input: list of objects {point, quality, source_lens}. A list item that is not an object is shown
    as plain escaped text with a grey badge. Output: an HTML string, or the "none" placeholder for an
    empty or missing list.
    """
    out = []
    for it in as_list(items):
        if not isinstance(it, dict):
            it = {"point": it}
        quality = it.get("quality")
        color = QUALITY_COLOR.get(key(quality), FALLBACK_COLOR)  # colour only from the fixed table
        out.append(
            f'<div class="arg"><div class="badge" style="background:{color}">{esc(quality or "none")}</div>'
            f'<div class="arg-body"><div class="pt">{esc(it.get("point"))}</div>'
            f'<div class="lens-tag">{esc(it.get("source_lens"))}</div></div></div>'
        )
    return "\n".join(out) or EMPTY


def li(items):
    """Render a list of plain values as <li> elements, or the "none" placeholder when it is empty."""
    return "\n".join(f"<li>{esc(x)}</li>" for x in as_list(items)) or EMPTY_LI


def lens_cards(lenses):
    """Render the raw per-lens outputs as collapsible cards (HTML <details>, no script needed).

    Input: list of {lens, stance_summary, points: [{claim, direction, evidence_quality, reasoning}],
    confidence_note}. Items that are not objects are skipped. Output: HTML string or the placeholder.
    """
    cards = []
    for lens in as_list(lenses):
        if not isinstance(lens, dict):
            continue
        points = []
        for p in as_list(lens.get("points")):
            if not isinstance(p, dict):
                p = {"claim": p}
            direction = key(p.get("direction"))
            css_dir = direction if direction in DIRECTIONS else "context"  # class name from whitelist
            color = QUALITY_COLOR.get(key(p.get("evidence_quality")), FALLBACK_COLOR)
            reasoning = p.get("reasoning")
            why = f' <span class="cn">{esc(reasoning)}</span>' if reasoning else ""
            points.append(
                f'<li><span class="dir dir-{css_dir}">{esc(p.get("direction") or "context")}</span> '
                f'<span class="ql" style="color:{color}">[{esc(p.get("evidence_quality") or "none")}]</span> '
                f'{esc(p.get("claim"))}{why}</li>'
            )
        stance = lens.get("stance_summary")
        stance = stance if isinstance(stance, str) else ("" if stance is None else str(stance))
        short = stance[:120] + ("..." if len(stance) > 120 else "")  # one-line teaser in the summary
        cards.append(
            f'<details class="lens"><summary><b>{esc(lens.get("lens"))}</b> - {esc(short)}</summary>'
            f'<p class="ss">{esc(stance)}</p><ul class="pts">{"".join(points) or EMPTY_LI}</ul>'
            f'<p class="cn">Lens confidence: {esc(lens.get("confidence_note"))}</p></details>'
        )
    return "\n".join(cards) or EMPTY


def calib_box(mp):
    """Render the verifier block (claim audit, calibration rationale, flags) if the map has one.

    Input: the map object. Returns an empty string when there is no "calibration" object, because the
    verifier step is optional. Shows a "tier revised" line only when calibration.tier_changed is true
    and the map keeps the earlier tier in "pre_calibration_tier".
    """
    cal = mp.get("calibration")
    if not isinstance(cal, dict) or not cal:
        return ""
    audits = []
    for a in as_list(cal.get("claim_audits")):
        if not isinstance(a, dict):
            # A bare string audit is shown as a claim with no support level instead of crashing the page.
            a = {"claim": a}
        color = SUPPORT_COLOR.get(key(a.get("support")), FALLBACK_COLOR)
        audits.append(
            f'<li><span class="ql" style="color:{color}">[{esc(a.get("support"))}]</span> '
            f'{esc(a.get("claim"))} - <span class="cn">{esc(a.get("note"))}</span></li>'
        )
    flags = "".join(f"<li>{esc(f)}</li>" for f in as_list(cal.get("flags"))) or EMPTY_LI
    changed = ""
    pre = mp.get("pre_calibration_tier")
    if cal.get("tier_changed") is True and pre:
        changed = (f'<div class="noverd">Tier revised after the evidence audit: <b>{esc(pre)}</b> to '
                   f'<b>{esc(mp.get("confidence_tier"))}</b></div>')
    return (
        '<div class="box calib"><h2>Verification and calibration</h2>'
        f'{changed}'
        f'<div class="cn" style="margin:6px 0 10px">{esc(cal.get("calibration_rationale"))}</div>'
        f'<b style="font-size:13px">Audit of the strongest claims:</b><ul class="pts">{"".join(audits) or EMPTY_LI}</ul>'
        f'<b style="font-size:13px">Flags:</b><ul class="pts">{flags}</ul>'
        '</div>'
    )


def split_input(data):
    """Split parsed JSON into (map object, lens list, hypothesis text) for both accepted shapes.

    Full run object: the map is data["map"], lenses are data["lenses"], and the hypothesis is taken
    from the map first, then from the top level. Bare map object: the map is data itself and there are
    no lens cards unless the map happens to carry a "lenses" list.
    Input that is not a dict gives an empty map (build() then renders an empty page; main() rejects it).
    """
    data = as_dict(data)
    inner = data.get("map")
    mp = inner if isinstance(inner, dict) else data
    lenses = as_list(data.get("lenses"))
    hyp = mp.get("hypothesis") or data.get("hypothesis") or ""
    return mp, lenses, hyp


def build(data, generated=None):
    """Build the whole HTML page as a string.

    Inputs: data - the parsed JSON (either accepted shape); generated - optional footer text such as a
    timestamp, omitted from the page when None or empty.
    Output: a complete HTML5 document with inline CSS and no <script> element of its own.
    Does not read or write files and does not validate the map.
    """
    mp, lenses, hyp = split_input(data)
    tier_raw = mp.get("confidence_tier")
    tier = key(tier_raw)
    if tier in TIER_INFO:
        tier_color, tier_desc = TIER_INFO[tier]
        tier_label = tier
    else:  # missing or unknown tier: show what was given, highlight nothing
        tier_color = FALLBACK_COLOR
        tier_desc = "Tier not given or not recognised"
        tier_label = tier_raw if tier_raw not in (None, "") else "not given"

    # The meter highlights at most one of the four axis tiers; "insufficient" highlights none.
    meter = "".join(
        f'<div class="tier on" style="background:{TIER_INFO[name][0]}">{name}</div>' if name == tier
        else f'<div class="tier">{name}</div>'
        for name in TIER_AXIS
    )
    abstain = (
        '<div class="abstain">Abstained: there is not enough evidence to place this idea on the '
        'established-to-fringe scale.</div>' if tier == "insufficient" else ""
    )
    experiment = as_dict(mp.get("decisive_experiment"))
    cost = experiment.get("rough_cost")
    cost_html = f" Rough cost: {esc(cost)}" if cost else ""
    hyp_text = hyp if isinstance(hyp, str) else str(hyp)
    footer = f"Generated {esc(generated)} - " if generated else ""

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Argument map - {esc(hyp_text[:60])}</title>
<style>{CSS}</style></head><body><div class="wrap">
<h1>Argument map</h1>
<div class="sub">Several independent lenses, one merged map. An investigation, not a verdict.</div>

<div class="hyp"><div class="label">Hypothesis</div><div class="h">{esc(hyp_text)}</div>
<div class="meter">{meter}</div>
<div class="tdesc">Confidence tier: <b style="color:{tier_color}">{esc(tier_label)}</b> - {esc(tier_desc)}. {esc(mp.get("confidence_rationale"))}</div>
{abstain}
</div>

<div class="summary-box">{esc(mp.get("map_summary"))}
<div class="noverd">{esc(mp.get("verdict") or NO_VERDICT)}</div></div>

{calib_box(mp)}

<div class="cols">
<div class="col for"><h2>Arguments for</h2>{arg_rows(mp.get("for_arguments"))}</div>
<div class="col against"><h2>Arguments against</h2>{arg_rows(mp.get("against_arguments"))}</div>
</div>

<div class="box exp"><h2>Cheapest decisive experiment</h2>
<div>{esc(experiment.get("description"))}</div>
<div class="why">Why it is decisive: {esc(experiment.get("why_decisive"))}{cost_html}</div></div>

<div class="grid2">
<div class="box"><h2>Historical analogs</h2><ul>{li(mp.get("historical_analogs"))}</ul></div>
<div class="box"><h2>Open questions</h2><ul>{li(mp.get("open_questions"))}</ul></div>
</div>

<div class="box"><h2>Lens details</h2>{lens_cards(lenses)}</div>

<div class="foot">{footer}argument-map</div>
</div></body></html>
"""


def main(argv=None):
    """Command-line entry point. Returns the process exit code (see the module docstring).

    Reads the input JSON, renders it and writes the page. Error messages go to stderr; the single
    success line "OK -> <path> (<n> bytes)" goes to stdout.
    """
    parser = argparse.ArgumentParser(
        description="Render an argument map JSON file as one self-contained HTML page.")
    parser.add_argument("map_json", help="input JSON: a bare map object or a full run object with 'map' and 'lenses'")
    parser.add_argument("out_html", help="path of the HTML file to write (overwritten if it exists)")
    parser.add_argument("--no-timestamp", action="store_true",
                        help="leave the generation time out of the footer, so the same input gives the same bytes")
    args = parser.parse_args(argv)

    try:
        with open(args.map_json, "rb") as f:
            raw = f.read()
    except OSError as e:
        print(f"error: cannot read input file {args.map_json}: {e.strerror or e}", file=sys.stderr)
        return EXIT_INPUT_MISSING
    try:
        data = json.loads(raw.decode("utf-8-sig"))  # utf-8-sig also accepts a file saved with a BOM
    except (UnicodeDecodeError, ValueError, RecursionError) as e:
        print(f"error: {args.map_json} is not valid UTF-8 JSON: {e}", file=sys.stderr)
        return EXIT_INPUT_INVALID
    if not isinstance(data, dict):
        print(f"error: {args.map_json}: the top level must be a JSON object, got {type(data).__name__}",
              file=sys.stderr)
        return EXIT_INPUT_INVALID

    generated = None if args.no_timestamp else datetime.now().strftime("%Y-%m-%d %H:%M")
    page = build(data, generated=generated)
    # Encode before the file is opened: JSON may carry a lone surrogate (\ud800), which cannot be
    # written as UTF-8. Failing here leaves no half-written page behind. updated: 2026-12-22
    try:
        payload = page.encode("utf-8")
    except UnicodeEncodeError as e:
        print(f"error: {args.map_json} holds text that is not valid Unicode: {e.reason}", file=sys.stderr)
        return EXIT_INPUT_INVALID
    try:
        with open(args.out_html, "wb") as f:
            f.write(payload)
    except OSError as e:
        print(f"error: cannot write output file {args.out_html}: {e.strerror or e}", file=sys.stderr)
        return EXIT_OUTPUT_FAILED
    print(f"OK -> {args.out_html} ({len(payload)} bytes)")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
