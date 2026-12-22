# argument-map

Ask a language model "is this idea true?" and you get a confident verdict in one voice. You do not see the best case
for the idea, the best case against it, or how thin the evidence is on each side.

This agent skill returns a map and no verdict. Five independent lenses study the hypothesis, a synthesis
step merges them into one JSON map, a verifier checks the strongest claims and may lower the confidence tier, and a
small Python script renders the map as one HTML page that opens in any browser.

- The map holds arguments for and against with evidence ratings, a confidence tier, historical analogs, open
  questions and the cheapest experiment that would settle the question.
- "Not enough evidence to say" (`insufficient`) is a valid result.
- The scripts need Python 3.9+ and the standard library only. They use no network and no API keys.
- Works in Claude Code (parallel subagents), Codex, Gemini CLI, or step by step in any agent.

## Quickstart

Render and validate the bundled example:

```sh
git clone https://github.com/tonydzi/argument-map
cd argument-map
python scripts/validate_map.py examples/demo-map.json
python scripts/build_argmap_dashboard.py examples/demo-map.json demo.html
```

Output:

```
OK: examples/demo-map.json is a valid argument map
OK -> demo.html (15213 bytes)
```

Open `demo.html` in a browser. A rendered copy is in [`examples/demo.html`](examples/demo.html). The demo map
("Remote work lowers team productivity") was written by hand to show the format. It is not a research result.

To map your own hypothesis, install the skill (below) and ask your agent:
"Build an argument map for the hypothesis: <your hypothesis>."

## Scripts and options

| Command | What it does | Exit codes |
|---|---|---|
| `python scripts/build_argmap_dashboard.py <map.json> <out.html>` | Writes the HTML page | 0 written, 2 usage, 3 input missing or unreadable, 4 invalid JSON or top level is not an object, 5 output not writable |
| `... --no-timestamp` | Leaves the generation time out of the footer, so the same input gives the same bytes | same |
| `python scripts/validate_map.py <map.json>` | Checks the JSON against the schema and lists every problem with its JSON path | 0 valid, 1 problems found, 2 usage, file missing or invalid JSON |
| `python tools/make_icon.py` | Redraws `assets/icon.png` | 0 |

Both scripts accept two input shapes: the bare map object, or the full run object
`{"hypothesis", "lenses", "map"}`. The full shape adds collapsible lens cards to the page.
The shape is documented in [`schema/argument-map.schema.md`](schema/argument-map.schema.md).

## How it works

1. **Lenses.** Five prompts in [`skills/argument-map/lenses/`](skills/argument-map/lenses), each run on its own:

   | Lens | Question it answers |
   |---|---|
   | Consensus | What does the established view hold, and on what evidence? |
   | Skeptic | What are the strongest arguments against? What would falsify it? |
   | Frontier | What are the strongest arguments for? What is the most defensible version? |
   | Historian | Which precedents were dismissed and later confirmed, or celebrated and later refuted? |
   | Experimental design | What is the cheapest test that both sides would accept? |

   Each lens returns claims with a direction (`for`, `against`, `context`) and an evidence rating
   (`strong`, `moderate`, `weak`, `theoretical`, `none`).
2. **Synthesis** ([`synthesis.md`](skills/argument-map/synthesis.md)) merges the lens outputs into one map and
   picks a tier: `established`, `emerging`, `speculative`, `fringe` or `insufficient`.
3. **Verifier** ([`verifier.md`](skills/argument-map/verifier.md)) audits the strongest claims as `supported`,
   `partial` or `unsupported`, lowers a tier that rests on thin evidence, and lists flags.
4. **Validate and render** with the two scripts above.

In Claude Code the lenses run as parallel subagents. In Codex, Gemini CLI or any other agent they run one after
another, each written from its own prompt and saved before the next starts. The workflow is in
[`skills/argument-map/SKILL.md`](skills/argument-map/SKILL.md).

## Limits

- The quality of the map is the quality of the model and its search tool. The scripts do not check facts:
  `validate_map.py` checks structure only, so a well-formed map can still hold a false claim or an invented source.
- This repository has no orchestration code. The fan-out is described in `SKILL.md` and carried out by your agent.
  The internal version of this skill used a private workflow engine, which is not shipped.
- Lens independence is real only with separate subagents or separate runs. One context that writes five lenses in
  a row tends to converge.
- Evidence ratings and tiers are judgments of a model. They are labels and not probabilities.
- The HTML page is static: no search, no filters, English labels only. Text from your map is shown as given, in any language.
- The validator does not check that the `verdict` text is neutral.
- The end-to-end skill run (lenses, synthesis, verifier) was not re-run for this release in Codex or Gemini CLI.
  The scripts and tests were.

## Install as an agent plugin or skill

The skill lives in [`skills/argument-map/SKILL.md`](skills/argument-map/SKILL.md) in the open Agent Skills
format (YAML frontmatter `name` + `description`). It covers when to use the skill, the steps, the checks to run
before saying done, and the known failure modes.
The skill calls the scripts in `scripts/`, so the agent needs the repository (a plugin install brings it along).

- **Any agent, one command** ([skills CLI](https://github.com/vercel-labs/skills)):
  `npx skills add tonydzi/argument-map`
- **Claude Code plugin** (manifest `.claude-plugin/plugin.json`, marketplace `.claude-plugin/marketplace.json`):
  `/plugin install argument-map --marketplace tonydzi/argument-map`
  (older Claude Code: `/plugin marketplace add tonydzi/argument-map`, then `/plugin install argument-map@argument-map`).
- **Codex plugin** (manifest `.codex-plugin/plugin.json`, icon `assets/icon.png`): add this repository as a plugin
  source in Codex and install `argument-map`, or copy `skills/argument-map` into `~/.agents/skills/`.
- **Gemini CLI extension** (manifest `gemini-extension.json`):
  `gemini extensions install https://github.com/tonydzi/argument-map`
- **Manual:** copy `skills/argument-map` to `~/.claude/skills/` (Claude Code) or to the skills folder your agent reads,
  or point the agent at `SKILL.md` ("follow skills/argument-map/SKILL.md").

## Security

See [SECURITY.md](SECURITY.md): report through a private GitHub security advisory. The scripts read one JSON file,
write one HTML file, use no network and no credentials. Every value from the JSON is HTML-escaped before it reaches the page.

## Tests

```sh
python -m pytest -q
```

The tests run without network. They cover escaping of `<script>` in every field, both input shapes, empty lists,
unicode, the exit codes of both scripts and the validator rules.

## Who made this

Anton Dziatkovskii, engineer at Palo Alto AI Research Lab - https://github.com/tonydzi

## License

MIT, see [LICENSE.md](LICENSE.md). Copyright 2026 Anton Dziatkovskii ([github.com/tonydzi](https://github.com/tonydzi)),
Palo Alto AI Research Lab.
