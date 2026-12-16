# Notestradamus

Notestradamus is a Claude skill that organizes the docs you and your AI agents write while working in a codebase: flow explainers, bug triage notes, feature plans, decisions and status notes. It files them in one predictable place and gives each one aliases, so an agent finds the right doc even when it searches with different words.

It also knows which docs are going stale before you do: each doc lists the code it describes, and Notestradamus flags it when that code changes.

[![CI](https://github.com/sakarpanta/notestradamus/actions/workflows/ci.yml/badge.svg)](https://github.com/sakarpanta/notestradamus/actions/workflows/ci.yml)

## Status

Early. The skill, its command skills, the templates and a zero-dependency tool for the index, search and staleness checks work today. The phase one spec is in [docs/plans/phase-one-spec.md](docs/plans/phase-one-spec.md).

## Skill commands

Plain requests, such as "write up how the retry flow works" or "which docs are stale?", start the main `notestradamus` skill on its own. These commands are for typing:

| Command | What it does |
| --- | --- |
| `/notestradamus:find <question>` | Finds docs by title, alias, glossary synonym or body text. |
| `/notestradamus:new <type> <topic>` | Writes a doc from a template and files it. |
| `/notestradamus:update <doc>` | Re-reads the touched code and refreshes the doc. |
| `/notestradamus:archive <doc>` | Moves a finished plan, investigation or status doc to the archive. |
| `/notestradamus:init` | Planned: sets up the docs folder, templates, index and glossary in a repo. |

Checking and rebuilding the index need no command: the skill runs the bundled tool.

## The tool

The tool ships inside the plugin and the skills run that copy, so there's nothing to install. It needs Python 3.9 or newer and has no dependencies. To have it in your shell or in CI, install it with pip:

```sh
pip install git+https://github.com/sakarpanta/notestradamus
notestradamus find how does the retry flow work  # the docs that best match, and why
notestradamus index          # rebuild docs/INDEX.md from front matter
notestradamus index --check  # exit 1 if the index is out of date (for CI)
notestradamus check          # list docs whose touched code changed, or that are malformed
notestradamus check --json   # the same, as JSON for agents and scripts
```

`nd` works as a short alias for `notestradamus`. `find` takes `--json`, `--limit N` (5 by default) and `--all` to include archived docs. `check` exits 1 when it finds anything, so it can run in CI or a pre-commit hook. In CI, check out the full history (`fetch-depth: 0` on GitHub Actions), since `check` reads it.

A doc is flagged when:

- a path in its `touches` changed in a commit after the doc's own last commit,
- a path in its `touches` no longer exists,
- it has no `touches` and its `last_checked` date is older than `--max-age` days (30 by default),
- its front matter is missing or lacks a title, type, summary or status.

Editing a doc and committing the edit marks it checked. Archived and outdated docs are skipped.

## How it works (phase one)

- All docs live under `docs/`, split by type: explainers, investigations, plans, decisions and status.
- Every doc starts with front matter: a one-line summary, aliases, the files it touches, a status and the date it was last checked.
- `docs/INDEX.md` lists every doc in one line, aliases included, and is rebuilt from the front matter.
- `docs/GLOSSARY.md` maps shared terms to their synonyms, so a search for "membership" also finds "subscription".
- Lines in `CLAUDE.md` and `AGENTS.md` tell agents to read the index before they search the code, and to use the skill when they write a doc.

## Development

```sh
PYTHONPATH=src python -m unittest discover -s tests -t .
```

## Roadmap

- Phase one: folder layout, front matter, index, aliases, glossary and staleness checks.
- Phase two: a knowledge graph built from each doc's `touches` and `related` fields.

## License

MIT
