# Notestradamus

Notestradamus is a Claude skill that organizes the docs you and your AI agents write while working in a codebase: flow explainers, bug triage notes, feature plans, decisions and status notes. It files them in one predictable place and gives each one aliases, so an agent finds the right doc even when it searches with different words.

It also knows which docs are going stale before you do: each doc lists the code it describes, and Notestradamus flags it when that code changes.

[![CI](https://github.com/sakarpanta/notestradamus/actions/workflows/ci.yml/badge.svg)](https://github.com/sakarpanta/notestradamus/actions/workflows/ci.yml)

## Status

Early. The skill, templates and a zero-dependency command line tool for the index and staleness checks work today. The phase one spec is in [docs/plans/phase-one-spec.md](docs/plans/phase-one-spec.md).

## The command line tool

Python 3.10 or newer, no dependencies.

```sh
pip install git+https://github.com/sakarpanta/notestradamus
notestradamus index          # rebuild docs/INDEX.md from front matter
notestradamus index --check  # exit 1 if the index is out of date (for CI)
notestradamus check          # list docs whose touched code changed, or that are malformed
notestradamus check --json   # the same, as JSON for agents and scripts
```

`nd` works as a short alias for `notestradamus`. `check` exits 1 when it finds anything, so it can run in CI or a pre-commit hook.

A doc is flagged when:

- a path in its `touches` changed in a commit after its `checked_at_commit`,
- a path in its `touches` no longer exists,
- it has no `touches` and its `last_checked` date is older than `--max-age` days (30 by default),
- its front matter is missing or lacks a title, type, summary or status.

Archived and outdated docs are skipped.

## How it works (phase one)

- All docs live under `docs/`, split by type: explainers, investigations, plans, decisions and status.
- Every doc starts with front matter: a one-line summary, aliases, the files it touches, a status and the commit it was last checked against.
- `docs/INDEX.md` lists every doc in one line, aliases included, and is rebuilt from the front matter.
- `docs/GLOSSARY.md` maps shared terms to their synonyms, so a search for "membership" also finds "subscription".
- A pointer in `CLAUDE.md` or `AGENTS.md` tells agents to read the index before they search the code.

## Skill commands (proposed)

| Command | What it does |
| --- | --- |
| `/nd init` | Sets up the docs folder, templates, index and glossary in a repo. |
| `/nd new <type> <topic>` | Writes a doc from a template and files it. |
| `/nd find <question>` | Finds docs by title, alias, glossary synonym or body text. |
| `/nd update <doc>` | Re-reads the touched code and refreshes the doc. |
| `/nd check` | Lists docs whose touched code changed since they were last checked. |
| `/nd archive <doc>` | Moves a finished plan, investigation or status doc to the archive. |
| `/nd index` | Rebuilds the index. |

## Development

```sh
PYTHONPATH=src python -m unittest discover -s tests -t .
```

## Roadmap

- Phase one: folder layout, front matter, index, aliases, glossary and staleness checks.
- Phase two: a knowledge graph built from each doc's `touches` and `related` fields.

## License

MIT
