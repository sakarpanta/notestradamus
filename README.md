# ***Notes***tradamus 🧙‍♂️

A Claude Code plugin that files the docs you and Claude write about a codebase, and gets Claude to read them before it searches the code.

## Why

Claude writes useful docs as it works: how a flow works, what caused a bug, the plan for a feature. Then they get lost:

- They land wherever that session put them, under names like `NOTES.md`.
- The next session doesn't know they exist, so Claude works it all out from the code again, or you explain it again.
- A search for "charged twice" misses the doc titled "duplicate charges".

Notestradamus gives every doc one place, one line in an index, and a list of the other words people search with. Claude gets that index at the start of each session, or a pointer to it once it grows long.

## Example

Before, the notes sit wherever each one was written:

```text
shop-api/
├── NOTES.md
├── retry-flow.md
├── plan_v2_FINAL.md
└── src/
    └── payments/
        └── duplicate-charges-TODO.md
```

`/notestradamus:init` proposes a type and a specific name for each one. Once you approve the list, they're filed by type and listed in one index:

```text
shop-api/
├── docs/
│   ├── INDEX.md
│   ├── GLOSSARY.md
│   ├── explainers/
│   │   └── checkout-payment-retry-flow.md
│   ├── investigations/
│   │   └── PAY-1423-duplicate-charges.md
│   ├── plans/
│   │   └── retry-backoff.md
│   ├── decisions/
│   │   └── 0001-use-idempotency-keys.md
│   └── _templates/
└── src/
    └── payments/
```

Or keep them to yourself. Choose private notes and name a folder, and the same layout goes there, with nothing committed to the repo:

```text
~/notes/shop-api/
├── INDEX.md
├── GLOSSARY.md
├── explainers/
│   └── checkout-payment-retry-flow.md
├── investigations/
│   └── PAY-1423-duplicate-charges.md
├── plans/
│   └── retry-backoff.md
├── decisions/
│   └── 0001-use-idempotency-keys.md
└── _templates/

shop-api/
└── src/
    └── payments/
```

Any folder outside the repo works; see [Private notes](#private-notes).

For each doc, `docs/INDEX.md` records its title, a one-line summary and its aliases, the other words someone might search with:

```text
PAY-1423 duplicate charges
  Why some customers were billed twice after a webhook timeout.
  Aliases: charged twice, double billing, card declined twice
```

The aliases are why a question finds the doc when it shares no words with the title:

```console
$ nd find why was the customer charged twice
docs/investigations/PAY-1423-duplicate-charges.md: ...
  summary "customer"; alias "charged"; alias "twice"; summary "twice"
```

## Install

In Claude Code:

```text
/plugin marketplace add sakarpanta/notestradamus
/plugin install notestradamus@notestradamus
```

On Claude Code 2.1.275 or later, `/plugin install notestradamus --marketplace sakarpanta/notestradamus` does both in one step. To try a local copy for one session, run `claude --plugin-dir <path to this repo>`.

Then run `/notestradamus:init` in a repo to set it up.

## Status

Early. The skill, its command skills, the templates, three hooks and a zero-dependency tool for set-up, the index, search and doc checks work today. The phase one spec is in [docs/plans/phase-one-spec.md](docs/plans/phase-one-spec.md).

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

`nd` works as a short alias for `notestradamus`. `find` searches every markdown file in the docs folder, and takes `--json`, `--limit N` (5 by default) and `--all` to include archived docs. `check` exits 1 when it finds anything, so it can run in CI or a pre-commit hook.

`check` flags only what is certainly wrong:

- details that are missing, broken, or lack a title, type, summary or status, unless the ignore file lists the doc,
- a path in the doc's `touches` that no longer exists, except in archived and outdated docs,
- a doc under `archive/` whose status isn't `archived`.

`find` shows a line like "3 commits to the touched files since this doc last changed; confirm against the code" under an explainer or status doc whose code has changed since the doc did. It's a fact, not a verdict: the code changed, and only reading it tells you whether the doc is still right. A doc with no commit in the repo, such as a private note, is counted from the time its file was last modified.

## Private notes

To keep your own notes on a repo you share, with nothing committed to it, run `/notestradamus:init` and choose private notes, or run `nd init --private ~/notes/<repo-name>`. Any folder outside the repo works; `~/notes/<repo-name>` is just the default. Use a separate folder for each repo, since each has its own index. The path is saved in the clone's own git settings (`git config notestradamus.docs`), which are never committed, and `nd where` prints it when you forget. The skill adds its reading and writing lines to `CLAUDE.local.md`, kept out of git through the clone's personal ignore list (`.git/info/exclude` in a plain clone). To go back to shared docs, run `git config --unset notestradamus.docs`; the notes folder is left as it is.

## Using it with other plugins

Other plugins save their own docs in `docs/` too: Superpowers under `docs/superpowers/`, Matt Pocock's skills under `docs/adr/` and `docs/agents/`. Notestradamus leaves those files as they are and where they are.

- `nd find` searches them like any other doc, by heading, file name and text. A result marked `no valid details` is one nobody has given a summary or status.
- The first time Claude writes one, a hook tells it to list the folder in `docs/.notestradamus-ignore` instead of adding details, and Claude tells you it did. You can write the file yourself, one folder per line:

  ```text
  superpowers/
  adr/
  ```

- An ignored folder is skipped by `nd check`, the index and the hook. It's still searched. To keep a folder out of search too, start its name with `_`.
- A folder you don't ignore is treated as yours: `nd check` fails on any doc in it without details.
- With private notes, only the notes folder is searched, so other plugins' docs in the repo aren't found.
- "Write a plan" can start either plugin's skill; Claude picks. The line `/notestradamus:init` adds to `CLAUDE.md` says to use Notestradamus when "no other skill says where to save it". If your repo was set up before 0.4.0, add those words to that line in `CLAUDE.md` and `AGENTS.md`, or Claude may file another plugin's plan where that plugin won't look.
- Upgrading from 0.3.0: if `nd index --check` fails, run `nd index` once. The index no longer lists docs whose details are incomplete.

## Hooks

The plugin ships three Claude Code hooks, so finding and filing docs doesn't depend on Claude picking the skill:

- At session start, Claude gets the docs index, so it can open the right doc in one step. An index over 4,000 characters is replaced by one line naming `INDEX.md`, so the cost stays small as docs pile up. When the index lists nothing but the folder has other markdown files, Claude gets one line pointing to `nd find`.
- When Claude hands a question to an Explore, Plan or general-purpose helper, the helper gets the same text, since those helpers start without CLAUDE.md.
- After Claude writes or edits a doc, its details are checked and `INDEX.md` is rebuilt if it no longer matches. Problems go straight back to Claude to fix; you don't see an error. Files the ignore file lists are left alone.

The hooks stay silent in any repo Notestradamus hasn't set up, which they tell by the header `nd index` writes at the top of `INDEX.md`. They need `python3`, and do nothing without it. They're tested on macOS and Linux; Windows is untested. They see only Claude's own file edits, so a doc changed in the shell or by hand waits for `nd check` in CI. To turn them off, turn the plugin off.

## How it works (phase one)

- All docs live under `docs/`, or a private notes folder, split by type: explainers, investigations, plans, decisions and status.
- Every new doc ends with a details block: a comment that holds its title, type, one-line summary, status, aliases and the files it touches. GitHub and editor previews hide it, so the page starts with the doc itself.
- If you read your docs in a tool that uses YAML front matter, such as Obsidian, run `notestradamus init --front-matter`. New docs then keep their details at the top. `notestradamus init --no-front-matter` switches back, and also moves a folder set up by version 0.2.0 or earlier to the hidden block. Templates you've edited are kept, and both forms are read, so the docs you already have stay valid.
- `docs/INDEX.md` lists every doc with valid details in one line, aliases included, and is rebuilt from those details.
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
