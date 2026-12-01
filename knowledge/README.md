# Source-pinned NetHack knowledge

This directory separates a complete action-interface extraction from a partial,
auditable inventory of game rules. It does not claim that every rule or interaction
in the engine has been implemented or proved.

## Files and APIs

- `actions.json`, schema `nethacker.actions/v1`, contains all 121 indices in the
  pinned NLE `ACTIONS` tuple, all 118 distinct keycodes, and its 85 `Command`
  members. Every record has `index`, `keycode`, `class`, `name`, `aliases`,
  `same_key_indices`, source line, and a curated parameter taxonomy.
- `extract_actions.py` exposes `extract(source: str, verify_pin=True) -> dict`.
  It reads Python AST nodes and never imports or executes the supplied source.
  The command-line tool requires the exact source blob. Its output is deterministic.
- `rules.json`, schema `nethacker.rules/v1`, records the benchmark contract,
  rule coverage, testable requirements, and a conventional ascension dependency
  graph. Each requirement is a specification. It is not a claim that the bot
  already enforces it.
- `research_report.md` explains scoring, version provenance, the action surface,
  major rule interactions, and practical research priorities.
- `test_extract_actions.py` tests the extractor and catalogue consistency using
  the Python standard library. Run `python -m unittest discover -s knowledge`.
- `ritual_scenario_result.json` records an actual NLE 1.3.0 invocation fixture.
  The opt-in fixture uses wizard mode only to arrange the development scenario.
  Its normal controller receives public observations and produces ordinary
  action keys. This result is not an evaluation score or a full-game win.

## Reproduce the catalogue

Obtain `nle/nethack/actions.py` from the exact NLE commit below, then run:

```bash
python knowledge/extract_actions.py --source /path/to/nle/nethack/actions.py
```

Source repository: <https://github.com/NetHack-LE/nle>

Source tag: `v1.3.0`

Source commit: `70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655`

Source file: <https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/nle/nethack/actions.py>

Source Git blob: `7f3ea5f86dff0797db3fe6a7df564b5d0f215b34`

No upstream game source is vendored here. The JSON is an extracted command
interface with original annotations. Its source hashes make drift visible.

## Version discrepancy

The NetHackers website identifies its game as NetHack 3.6.6. The inspected
NetHackers commit pins `nle==1.3.0`, whose release source defines NetHack 3.6.7.
The current dependency source therefore takes precedence over that description.
Record the actual arena image digest and the game's version output before
comparing results. Do not silently mix old 3.6.6 results with current runs.

NetHackers source commit: `2461075b5b42dcd58da1dc0ebad6f674b50590aa`

## Safe use

An action index is not a keycode. The same key has different meanings in normal
play, an inventory menu, a direction prompt, or free text. `TextCharacters`
members supplement the command keys. They are not 16 additional game verbs.
Three keycodes occur twice because command and text enums share them. Preserve
the tuple indices when checking runtime compatibility.

`UnsafeActions` and `WizardCommand` are documented separately and are absent
from the action tuple. Their presence in source does not authorize or enable
wizard mode. `SHELL` is in the tuple but disabled by the NLE build.

The `parameters` lists are a curated guide to prompt handling. They do not
replace a state machine that checks the actual current prompt. Object- and
spell-specific actions need additional dispatch rules.

Rule data describes legal gameplay and public observations. Exact hidden
variables in the source, such as a prayer timer or alignment record, must be
represented as uncertainty or inferred from permitted observations. They are
not available to the policy simply because their source definitions are known.
