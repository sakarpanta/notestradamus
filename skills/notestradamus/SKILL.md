---
name: notestradamus
description: "Use when writing, filing, finding or updating working docs in a codebase: how-it-works explainers, bug investigations and postmortems, feature plans and RFCs, decision records (ADRs), and status notes. Also use before searching code to learn how something works, and when someone asks to write up or document how X works, take notes on the code, triage a bug, record a decision, or find which docs are stale. Files docs under docs/ with front matter and aliases, keeps docs/INDEX.md current, finds docs by any name through aliases and a glossary, and flags docs whose code changed."
---

# Notestradamus

Keeps a codebase's working docs in one place, findable by any name, and flags them when the code they describe changes.

## Running the tool

The tool ships inside this skill. Run it from the repo root as `<this skill's base folder>/scripts/nd <command>`, written `nd` below:

- `nd find <words> [--json] [--limit N] [--all]`: the docs that best match a question, and why each matched. `--all` includes archived docs.
- `nd index`: rebuild `docs/INDEX.md` from front matter. `nd index --check` exits 1 when it's out of date.
- `nd check [--json]`: docs whose touched code changed since the doc's last commit, or whose front matter is broken.

## Before searching code

Run `nd find` with the question, or read `docs/INDEX.md`, and open the matching docs before grepping the code. Docs marked `outdated` are history: use them for background and confirm against the code.

## Finding docs

1. Run `nd find` with the words given.
2. Report each result's path, title and status, and the terms that matched.
3. Open the best match when the question needs its content.

When a search missed and the right doc turned up another way, add the missed search words to that doc's `aliases`, then list what you added in your reply.

## Writing a doc

1. Pick the type: explainer, investigation, plan, decision or status. Split a doc that mixes types into two, linked through `related`.
2. Copy the matching template from `<this skill's base folder>/templates/` into the type's folder under `docs/`.
3. Name the file specifically, in kebab-case, one topic per file. Number decisions (`0007-...`). Start investigations with the ticket key, or the date when there is none.
4. Fill the front matter: `summary` in one sentence, 3 to 10 `aliases` (synonyms, code names, team shorthand, symptoms, abbreviations), `touches` as repo-relative paths with folders ending in `/`, `related` docs, `status` and `last_checked` (today's date). Keep every value on one line.
5. Run `nd index`, and add any new shared terms to `docs/GLOSSARY.md` as `- term = synonym = synonym`.

## Updating a doc

1. Re-read every path in the doc's `touches`, and its recent history with `git log -- <touches>`.
2. Edit the body and `status` to match the code as it is now, and set `last_checked` to today.
3. Run `nd index`. Committing the edit records the doc as checked.

## Checking for stale docs

Run `nd check`. Report each finding and offer to update the doc through "Updating a doc". A check reports only: doc content changes wait for that update.

## Archiving a doc

When a plan ships or is dropped, an investigation is resolved, or status work ends:

1. Move the doc with `git mv` into `docs/archive/`.
2. Set `status: archived` and add `outcome`, one line on how it ended.
3. Run `nd index`.
