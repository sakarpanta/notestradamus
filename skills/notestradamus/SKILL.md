---
name: notestradamus
description: "Use when writing, filing, finding or updating working docs in a codebase: how-it-works explainers, bug investigations and postmortems, feature plans and RFCs, decision records (ADRs), and status notes. Also use before searching code to learn how something works, and when someone asks to write up or document how X works, take notes on the code, triage a bug, or record a decision. Files docs under docs/ with a summary, status and aliases, keeps docs/INDEX.md current, finds docs by any name through aliases and a glossary, and shows when a doc's code has changed since the doc was written."
---

# Notestradamus

Keeps a codebase's working docs in one place, findable by any name, and shows when the code a doc describes has changed.

## Running the tool

The tool ships inside this skill. Run it from the repo root as `<this skill's base folder>/scripts/nd <command>`, written `nd` below. Every command works on the docs folder that `nd where` prints: `docs/` in the repo, or a private notes folder outside it. `docs/` below means that folder.

- `nd where`: the docs folder in use and where that choice came from. Exits 1 when the folder is missing.
- `nd init [--private <folder>] [--front-matter | --no-front-matter]`: set up the docs folder, keeping any file already there. `--private` keeps the notes in a folder outside the repo and saves that choice in this clone's git settings. `--front-matter` is for a person who reads their docs in a tool that uses YAML front matter, such as Obsidian: the templates then hold their details at the top. `--no-front-matter` switches them back to the hidden block. Neither changes edited templates or existing docs.
- `nd find <words> [--json] [--limit N] [--all]`: the docs that best match a question, and why each matched. A result may add how many commits its touched files have had since the doc last changed. `--all` includes archived docs. It searches every markdown file in the docs folder; a result marked `no valid details` is a file nobody has given a status, often written by another skill.
- `nd index`: rebuild `docs/INDEX.md` from each doc's details. It lists the docs whose details are valid. `nd index --check` exits 1 when it's out of date.
- `nd check [--json]`: docs with broken details, a touched path that no longer exists, or the wrong status for `archive/`. It skips what `docs/.notestradamus-ignore` lists.

## Before searching code

Run `nd find` with the question, or read `docs/INDEX.md`, and open the matching docs before grepping the code. Only `nd find` reaches docs the index doesn't list. Docs marked `outdated` are history: use them for background and confirm against the code. When `nd find` says a doc's touched files have had commits since the doc last changed, read that code before relying on the doc, and bring the doc up to date through "Updating a doc" while you're there.

## Finding docs

1. Run `nd find` with the words given.
2. Report each result's path, title and status, and the terms that matched.
3. Open the best match when the question needs its content.

When a search missed and the right doc turned up another way, add the missed search words to that doc's `aliases`, run `nd index`, then list what you added in your reply. When `nd find` showed commits to that doc's touched files, follow "Updating a doc" first: committing the alias edit resets that count.

## Writing a doc

1. Pick the type: explainer, investigation, plan, decision or status. Split a doc that mixes types into two, linked through `related`.
2. Copy the matching template from `docs/_templates/` into the type's folder under `docs/`. When `nd where` reports the folder missing, follow "Setting up a repo" first. When only the template is missing, run `nd init`, which adds it and keeps every existing file.
3. Name the file specifically, in kebab-case, one topic per file. Number decisions (`0007-...`). Start investigations with the ticket key, or the date when there is none.
4. Fill the details block, the `<!-- notestradamus` comment that stays the last thing in the file: `title`, `summary` in one sentence, `status`, 3 to 10 `aliases` (synonyms, code names, team shorthand, symptoms, abbreviations), `touches` as repo-relative paths with folders ending in `/`, and `related` docs. Keep every value on one line, and wrap it in double quotes when it contains `: ` or ends with `:`, which YAML would read as a nested key. A template that starts with `---` holds its details there; fill them in place.
5. Run `nd index`, and add any new shared terms to `docs/GLOSSARY.md` as `- term = synonym = synonym`.

## Other skills' docs

When another skill's instructions say where to save its file, such as a plan under `docs/superpowers/plans/`, save it there and leave it without details: that skill reads it back from that path. When the folder holds only that skill's files, list it once in `docs/.notestradamus-ignore`, one folder per line ending in `/`, relative to the docs folder. When it also holds this repo's own docs, such as `docs/plans/`, list only that file, so the other docs there stay checked and indexed. Tell the person what you added. `nd check`, the index and the after-write hook then skip it, and `nd find` still searches it.

## Updating a doc

1. Re-read every path in the doc's `touches`, and its recent history with `git log -- <touches>`.
2. Edit the body, `touches` and `status` to match the code as it is now. When you set `status: outdated`, say so in a line under the heading, with a link to what replaces it: viewers hide the details block.
3. Run `nd index`.

## Checking docs

Run `nd check`. Report each finding and offer to fix it: a doc's details by editing the doc, and a touched path that no longer exists by finding where that code went, through "Updating a doc". A check reports only.

## Archiving a doc

When a plan ships or is dropped, an investigation is resolved, or status work ends:

1. Move the doc into `docs/archive/`, with `git mv` when the docs are in the repo.
2. Set `status: archived` and add `outcome`, one line on how it ended. Repeat that line under the heading, where readers see it.
3. Run `nd index`.

## Setting up a repo

1. Ask whether the docs are shared in the repo or private notes that only this person sees. For private notes, also ask where the folder should go, offering `~/notes/<repo-name>/` as the default, and wait for the answer before step 2. A folder given with the request is that answer.
2. Run `nd where`. When it names `git config notestradamus.docs` and the person chose shared docs, ask before removing that setting with `git config --unset notestradamus.docs`; the notes folder itself stays. Then run `nd init`, or `nd init --private <folder>`, and report what it created and kept. Add `--front-matter` when the person says they read their docs in a tool that uses it, such as Obsidian.
3. Find markdown files outside the docs folder that look like working notes, plans or explainers. For private notes, offer only files git doesn't track (`git ls-files --others --exclude-standard`): moving committed notes out of a shared repo deletes them for everyone else.
4. Propose a type, a new file name and details for each, and show the list for approval.
5. Move the approved files, with `git mv` when they stay in the repo so their history is kept.
6. Run `nd index`, and start `docs/GLOSSARY.md` from the shared terms in the docs' aliases.
7. Add the reading and writing lines, naming the docs folder as `nd where` prints it: "Before searching code to learn how something works, read <folder>/INDEX.md and open any matching doc." and "When you write a doc about this codebase and no other skill says where to save it, use the Notestradamus skill to write and file it."
   - Shared docs: add them to CLAUDE.md and AGENTS.md. When neither exists, ask which to create.
   - Private notes: first check that git doesn't track `CLAUDE.local.md` or `.claude/settings.local.json` (`git ls-files --error-unmatch <file>` fails for an untracked file). The ignore list can't hide a tracked file, so when one is tracked, leave it unchanged, say so, and ask the person where the lines should go instead. Otherwise add them to `CLAUDE.local.md` at the repo root, and add `CLAUDE.local.md` to the personal ignore list, the file `git rev-parse --git-path info/exclude` prints (in a worktree or submodule `.git` is a file, not a folder), so it stays out of git without touching `.gitignore`. Then ask before adding the notes folder to `permissions.additionalDirectories` in `.claude/settings.local.json`, so reading and editing it doesn't prompt each time; list that file in the ignore list too.
8. Offer the wider line, "When asked to create or write any document, and no other skill says where to save it, use the Notestradamus skill to write and file it.", for every document request to go through the skill.
