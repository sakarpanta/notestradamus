# Notestradamus

Notestradamus is a Claude skill that organizes the docs you and your AI agents write while working in a codebase: flow explainers, bug triage notes, feature plans, decisions and status notes. It files them in one predictable place and gives each one aliases, so an agent finds the right doc even when it searches with different words.

It also knows which docs are going stale before you do: each doc lists the code it describes, and Notestradamus flags it when that code changes.

## Status

Early design. The phase one spec is in [docs/plans/phase-one-spec.md](docs/plans/phase-one-spec.md).

## How it works (phase one)

- All docs live under `docs/`, split by type: explainers, investigations, plans, decisions and status.
- Every doc starts with front matter: a one-line summary, aliases, the files it touches, a status and the commit it was last checked against.
- `docs/INDEX.md` lists every doc in one line, aliases included, and is rebuilt from the front matter.
- `docs/GLOSSARY.md` maps shared terms to their synonyms, so a search for "membership" also finds "subscription".
- A pointer in `CLAUDE.md` or `AGENTS.md` tells agents to read the index before they search the code.

## Commands (proposed)

| Command | What it does |
| --- | --- |
| `/nd init` | Sets up the docs folder, templates, index and glossary in a repo. |
| `/nd new <type> <topic>` | Writes a doc from a template and files it. |
| `/nd find <question>` | Finds docs by title, alias, glossary synonym or body text. |
| `/nd update <doc>` | Re-reads the touched code and refreshes the doc. |
| `/nd check` | Lists docs whose touched code changed since they were last checked. |
| `/nd archive <doc>` | Moves a finished plan, investigation or status doc to the archive. |
| `/nd index` | Rebuilds the index. |

## Roadmap

- Phase one: folder layout, front matter, index, aliases, glossary and staleness checks.
- Phase two: a knowledge graph built from each doc's `touches` and `related` fields.

## License

MIT
