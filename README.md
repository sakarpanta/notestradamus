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

## How Claude finds a doc

You ask the way you'd ask a teammate:

```text
You:     Why did a customer get charged twice?
Claude:  (sees a match in the index, opens PAY-1423-duplicate-charges.md)
         A webhook timed out and the retry made a second charge...
```

Nobody typed "PAY-1423" or "duplicate". Three things make that work:

**1. Claude starts every session with the index.** It has one entry per doc, so Claude knows what's already written before it opens any code:

```text
PAY-1423 duplicate charges
  Why some customers were billed twice after a webhook timeout.
  Aliases: charged twice, double billing, card declined twice
```

**2. Aliases catch the words you actually use.** Each doc lists the other names for its topic: symptoms, nicknames, ticket keys. That's how "charged twice" lands on "duplicate charges".

**3. Search covers the rest.** `nd find` looks through titles, aliases, the glossary's synonyms and the text of every doc, and shows why each one matched:

```console
$ nd find why was the customer charged twice
docs/investigations/PAY-1423-duplicate-charges.md: ...
  summary "customer"; alias "charged"; alias "twice"; summary "twice"
```

You don't run any of this yourself. Claude does it when you ask a question.

## What if a doc is out of date?

No tool can tell you whether a doc is still true, and Notestradamus doesn't pretend to. It tells Claude when to stop trusting one:

- **The code changed.** Each doc lists the files it's about. When those files have newer commits than an explainer or status doc, the search result says so: "3 commits to the touched files since this doc last changed; confirm against the code". Claude then reads the code before it relies on the doc.
- **The code is gone.** `nd check` fails when a doc points at a file that no longer exists. Run it in CI and that can't go unnoticed.
- **The work is finished.** Shipped plans and closed investigations move to the archive and drop out of search. A doc that's been replaced is marked `outdated`, and Claude treats it as history.

To bring a doc up to date, run `/notestradamus:update`. Claude re-reads the files the doc is about and rewrites what no longer matches.

## Install

In Claude Code:

```text
/plugin marketplace add sakarpanta/notestradamus
/plugin install notestradamus@notestradamus
```

Then run `/notestradamus:init` in a repo to set it up.

- On Claude Code 2.1.275 or later, `/plugin install notestradamus --marketplace sakarpanta/notestradamus` does both steps at once.
- To try a local copy for one session, run `claude --plugin-dir <path to this repo>`.

## Using it

Just ask. "Write up how the retry flow works" or "is there a doc on billing?" starts the skill on its own.

If you'd rather type a command:

| Command | What it does |
| --- | --- |
| `/notestradamus:find <question>` | Finds docs by title, alias, glossary synonym or body text. |
| `/notestradamus:new <type> <topic>` | Writes a doc from a template and files it. |
| `/notestradamus:update <doc>` | Re-reads the touched code and refreshes the doc. |
| `/notestradamus:archive <doc>` | Moves a finished plan, investigation or status doc to the archive. |
| `/notestradamus:init` | Sets up the docs folder, as shared docs or private notes, and brings in existing notes. |

## Private notes

For your own notes on a repo you share, with nothing committed to it.

- **Set up:** run `/notestradamus:init` and choose private notes, or run `nd init --private ~/notes/<repo-name>`.
- **Where:** any folder outside the repo. `~/notes/<repo-name>` is just the default. Use one folder per repo, since each has its own index.
- **What stays out of git:** everything. The folder's path is saved in your clone's git settings, and Claude's instructions go in `CLAUDE.local.md`, which is kept out of git.
- **Forgot the path?** `nd where` prints it.
- **Going back to shared docs:** run `git config --unset notestradamus.docs`. Your notes folder is left as it is.

## Using it with other plugins

Other plugins and skills save docs in `docs/` too, in their own folders and their own layout. Notestradamus never edits or moves those files.

- **They're still found.** `nd find` searches them by heading, file name and text. A result marked `no valid details` just has no summary or status.
- **They're not checked.** List the other plugin's folder in `docs/.notestradamus-ignore`, one per line, and `nd check`, the index and the hooks skip it:

  ```text
  specs/
  adr/
  ```

  Claude adds the line itself the first time it writes there, and tells you.
- **Folders you don't list are yours.** `nd check` fails on a doc there that has no details.
- **To hide a folder from search as well,** start its name with `_`.
- **Who writes the plan?** "Write a plan" can start either plugin's skill; Claude picks. Notestradamus only steps in when "no other skill says where to save it".
- **With private notes,** only the notes folder is searched, so other plugins' docs in the repo aren't found.

## Hooks

Three hooks do the work, so nothing depends on Claude remembering the skill:

- **At session start,** Claude gets the docs index. A long index (over 4,000 characters) is swapped for one line naming `INDEX.md`, so the cost stays small.
- **When Claude hands a question to an Explore, Plan or general-purpose helper,** the helper gets the same text. Those helpers start without `CLAUDE.md`.
- **After Claude writes a doc,** its details are checked and `INDEX.md` is rebuilt. Problems go straight back to Claude to fix.

Good to know:

- They stay silent in a repo Notestradamus hasn't set up.
- They need `python3`, and do nothing without it.
- They're tested on macOS and Linux. Windows is untested.
- They only see Claude's own edits. A doc you change by hand waits for `nd check`.
- To turn them off, turn the plugin off.

## The command-line tool

The tool ships inside the plugin, so there's nothing to install. It needs Python 3.9 or newer and has no dependencies.

To use it in your shell or in CI:

```sh
pip install git+https://github.com/sakarpanta/notestradamus
notestradamus init           # set up docs/: INDEX.md, GLOSSARY.md and _templates/
notestradamus where          # the docs folder in use, and where that choice came from
notestradamus find how does the retry flow work  # the docs that best match, and why
notestradamus index          # rebuild docs/INDEX.md from each doc's details
notestradamus index --check  # exit 1 if the index is out of date (for CI)
notestradamus check          # list docs that are malformed or point at code that's gone
```

`nd` is a short alias for `notestradamus`.

- **`find`** takes `--limit N` (5 by default), `--all` to include archived docs, and `--json`.
- **`check`** exits 1 when it finds a problem, so it works in CI or a pre-commit hook. It also takes `--json`.

`check` flags only what is certainly wrong:

- details that are missing, broken, or lack a title, type, summary or status,
- a path in the doc's `touches` that no longer exists (archived and outdated docs are exempt),
- a doc under `archive/` whose status isn't `archived`.

## What's in a doc

- **A place.** Docs live under `docs/`, or your private notes folder, split by type: explainers, investigations, plans, decisions and status.
- **A details block.** Each doc ends with a comment holding its title, type, summary, status, aliases and the files it touches. GitHub and editor previews hide it.
- **A line in the index.** `docs/INDEX.md` is rebuilt from those details, never written by hand.
- **Shared words.** `docs/GLOSSARY.md` maps terms to synonyms, so a search for "membership" also finds "subscription".
- **Two lines for agents.** `CLAUDE.md` and `AGENTS.md` tell agents to read the index before searching the code, and to use the skill when they write a doc.

Use Obsidian, or another tool that reads YAML front matter? Run `notestradamus init --front-matter` and new docs keep their details at the top. `--no-front-matter` switches back. Both forms are always read, so existing docs stay valid.

## Status

Early, and working today: the skill and its commands, the templates, three hooks, and the tool for set-up, the index, search and checks. The phase one spec is in [docs/plans/phase-one-spec.md](docs/plans/phase-one-spec.md).

Next: a knowledge graph built from each doc's `touches` and `related` fields.

## Development

```sh
PYTHONPATH=src python -m unittest discover -s tests -t .
```

## License

MIT
