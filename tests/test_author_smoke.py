"""Author smoke tests for the packaging: manifests, skill frontmatter, prompt files and the shipped demo page.

These are extra checks written by the code author. The behaviour tests of the renderer and the validator
live in the other test module and were written by a different model vendor.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_argmap_dashboard as dash  # noqa: E402
import validate_map as vm  # noqa: E402

NAME = "argument-map"


def test_manifests_agree_on_name_and_version():
    """Guards that every plugin manifest is valid JSON and carries the same name and version 0.1.0."""
    for rel in (".claude-plugin/plugin.json", ".codex-plugin/plugin.json", "gemini-extension.json"):
        data = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        assert data["name"] == NAME, rel
        assert data["version"] == "0.1.0", rel
    market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
    assert market["plugins"][0]["name"] == NAME


def test_skill_frontmatter_and_sections():
    """Guards the skill contract: name equals the repo name, description is 30..400 chars, four sections exist."""
    text = (ROOT / "skills" / NAME / "SKILL.md").read_text(encoding="utf-8")
    front = text.split("---")[1]
    assert re.search(r"^name: argument-map$", front, re.M)
    description = re.search(r'^description: "(.*)"$', front, re.M).group(1)
    assert 30 <= len(description) <= 400
    for section in ("## When to use", "## Steps", "## Checks before you say done", "## Failure modes"):
        assert section in text


def test_every_prompt_file_named_in_skill_exists():
    """Guards against a SKILL.md that points at a lens or step prompt which was not shipped."""
    skill_dir = ROOT / "skills" / NAME
    text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    for rel in ("lenses/_shared-rules.md", "lenses/consensus.md", "lenses/skeptic.md", "lenses/frontier.md",
                "lenses/historian.md", "lenses/experimental-design.md", "synthesis.md", "verifier.md"):
        assert (skill_dir / rel).is_file(), rel
        assert rel.split("/")[-1] in text, rel


def test_shipped_demo_page_matches_the_renderer():
    """Guards that examples/demo.html is exactly what the current renderer produces from examples/demo-map.json."""
    data = json.loads((ROOT / "examples" / "demo-map.json").read_text(encoding="utf-8"))
    assert vm.validate(data) == []
    shipped = (ROOT / "examples" / "demo.html").read_text(encoding="utf-8")
    assert shipped == dash.build(data, generated=None)


def test_icon_is_a_512_png():
    """Guards that assets/icon.png is a PNG whose header declares 512 x 512 pixels."""
    raw = (ROOT / "assets" / "icon.png").read_bytes()
    assert raw[:8] == b"\x89PNG\r\n\x1a\n"
    assert int.from_bytes(raw[16:20], "big") == 512 and int.from_bytes(raw[20:24], "big") == 512
