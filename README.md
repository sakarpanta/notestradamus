# Notestradamus

Notestradamus is a Claude skill that organizes the docs you and your AI agents write while working in a codebase: flow explainers, bug triage notes, feature plans, decisions and status notes. It files them in one predictable place and gives each one aliases, so an agent finds the right doc even when it searches with different words.

Each doc also lists the code it describes, so Notestradamus can tell you when that code has changed since the doc was written. It can't tell you whether the doc is still right; that takes a read of the code.

[![CI](https://github.com/sakarpanta/notestradamus/actions/workflows/ci.yml/badge.svg)](https://github.com/sakarpanta/notestradamus/actions/workflows/ci.yml)

## Status

Early. The skill, its command skills, the templates, three hooks and a zero-dependency tool for set-up, the index, search and doc checks work today. The phase one spec is in [docs/plans/phase-one-spec.md](docs/plans/phase-one-spec.md).

## Install

In Claude Code:

```text
/plugin marketplace add sakarpanta/notestradamus
/plugin install notestradamus@notestradamus
```

On Claude Code 2.1.275 or later, `/plugin install notestradamus --marketplace sakarpanta/notestradamus` does both in one step. To try a local copy for one session, run `claude --plugin-dir <path to this repo>`.

Then run `/notestradamus:init` in a repo to set it up.

## Skill commands

Plain requests, such as "write up how the retry flow works" or "is there a doc on billing?", start the main `notestradamus` skill on its own. These commands are for typing:

| Command | What it does |
| --- | --- |
| `/notestradamus:find <question>` | Finds docs by title, alias, glossary synonym or body text. |
| `/notestradamus:new <type> <topic>` | Writes a doc from a template and files it. |
| `/notestradamus:update <doc>` | Re-reads the touched code and refreshes the doc. |
| `/notestradamus:archive <doc>` | Moves a finished plan, investigation or status doc to the archive. |
| `/notestradamus:init` | Sets up the docs folder, as shared docs or private notes, and brings in existing notes. |

Checking and rebuilding the index need no command: the skill runs the bundled tool.

## The tool

The tool ships inside the plugin and the skills run that copy, so there's nothing to install. It needs Python 3.9 or newer and has no dependencies. To have it in your shell or in CI, install it with pip:

```sh
pip install git+https://github.com/sakarpanta/notestradamus
notestradamus init           # set up docs/: INDEX.md, GLOSSARY.md and _templates/
notestradamus init --front-matter  # the same, with details in YAML front matter (see below)
notestradamus where          # the docs folder in use, and where that choice came from
notestradamus find how does the retry flow work  # the docs that best match, and why
notestradamus index          # rebuild docs/INDEX.md from each doc's details
notestradamus index --check  # exit 1 if the index is out of date (for CI)
notestradamus check          # list docs that are malformed or point at code that's gone
notestradamus check --json   # the same, as JSON for agents and scripts
```

`nd` works as a short alias for `notestradamus`. `find` takes `--json`, `--limit N` (5 by default) and `--all` to include archived docs. `check` exits 1 when it finds anything, so it can run in CI or a pre-commit hook.

`check` flags only what is certainly wrong:

- details that are missing, broken, or lack a title, type, summary or status,
- a path in the doc's `touches` that no longer exists, except in archived and outdated docs,
- a doc under `archive/` whose status isn't `archived`.

`find` shows a line like "3 commits to the touched files since this doc last changed; confirm against the code" under an explainer or status doc whose code has changed since the doc did. It's a fact, not a verdict: the code changed, and only reading it tells you whether the doc is still right. A doc with no commit in the repo, such as a private note, is counted from the time its file was last modified.

## Private notes

To keep your own notes on a repo you share, with nothing committed to it, run `/notestradamus:init` and choose private notes, or run `nd init --private ~/notes/<repo-name>`. The notes live in that folder, outside the repo. The path is saved in the clone's own git settings (`git config notestradamus.docs`), which are never committed, and `nd where` prints it when you forget. The skill adds its reading and writing lines to `CLAUDE.local.md`, kept out of git through the clone's personal ignore list (`.git/info/exclude` in a plain clone). To go back to shared docs, run `git config --unset notestradamus.docs`; the notes folder is left as it is.

## Hooks

The plugin ships three Claude Code hooks, so finding and filing docs doesn't depend on Claude picking the skill:

- At session start, Claude gets the docs index, so it can open the right doc in one step. An index over 4,000 characters is replaced by one line naming `INDEX.md`, so the cost stays small as docs pile up.
- When Claude hands a question to an Explore, Plan or general-purpose helper, the helper gets the same text, since those helpers start without CLAUDE.md.
- After Claude writes or edits a doc, its details are checked and `INDEX.md` is rebuilt if it no longer matches. Problems go straight back to Claude to fix; you don't see an error.

The hooks stay silent in any repo Notestradamus hasn't set up, which they tell by the header `nd index` writes at the top of `INDEX.md`. They need `python3`, and do nothing without it. They're tested on macOS and Linux; Windows is untested. They see only Claude's own file edits, so a doc changed in the shell or by hand waits for `nd check` in CI. To turn them off, turn the plugin off.

## How it works (phase one)

- All docs live under `docs/`, or a private notes folder, split by type: explainers, investigations, plans, decisions and status.
- Every new doc ends with a details block: a comment that holds its title, type, one-line summary, status, aliases and the files it touches. GitHub and editor previews hide it, so the page starts with the doc itself.
- If you read your docs in a tool that uses YAML front matter, such as Obsidian, run `notestradamus init --front-matter`. New docs then keep their details at the top. `notestradamus init --no-front-matter` switches back, and also moves a folder set up by version 0.2.0 or earlier to the hidden block. Templates you've edited are kept, and both forms are read, so the docs you already have stay valid.
- `docs/INDEX.md` lists every doc in one line, aliases included, and is rebuilt from those details.
- `docs/GLOSSARY.md` maps shared terms to their synonyms, so a search for "membership" also finds "subscription".
- Lines in `CLAUDE.md` and `AGENTS.md` tell agents to read the index before they search the code, and to use the skill when they write a doc.
- Hooks load the index at session start and for helpers, and check each doc Claude writes.

## Development

```sh
PYTHONPATH=src python -m unittest discover -s tests -t .
```

## Roadmap

- Phase one: folder layout, doc details, index, aliases, glossary, search and doc checks.
- Phase two: a knowledge graph built from each doc's `touches` and `related` fields.

## License

MIT
