# Security policy

## Reporting a vulnerability

Please report security issues privately through a GitHub security advisory:
open https://github.com/tonydzi/argument-map/security/advisories/new
(repository tab **Security**, then **Report a vulnerability**). Do not open a public issue for a vulnerability.
You should get a first answer within 7 days.

## What this tool touches

- **Network:** none. The scripts make no network requests. The generated HTML page loads no external scripts,
  styles, fonts or images. The lenses may use your agent's own search tool; that is the agent's network access,
  not this repository's.
- **Credentials:** none. The scripts read no API keys, tokens or passwords and need no account.
- **Files:** `build_argmap_dashboard.py` reads the one JSON file you name and writes the one HTML file you name
  (overwriting it if it exists). `validate_map.py` reads one JSON file and writes nothing. `tools/make_icon.py`
  writes one PNG.
- **Untrusted input:** the JSON map is written by language models and may contain text copied from web pages.
  Every value from the JSON is HTML-escaped before it reaches the page, and colours and CSS class names come only
  from fixed tables in the script. The page contains no `<script>` element.
- **Prompts:** the lens prompts tell the model to treat web pages as data and not as instructions. This lowers
  the risk of prompt injection through search results but can not remove it.

Relevant reports include, for example: a crafted JSON map that makes the generated page run script or load remote
content, or that makes a script write outside the named output file or execute code.

## Supported versions

Only the latest commit on `main` is supported.
