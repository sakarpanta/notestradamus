---
name: notestradamus
description: Use when writing, filing, finding or updating working docs in a codebase (how-it-works explainers, bug investigations, feature plans, decision records, status notes), or before searching code to learn how something works. Files docs under docs/ with front matter and aliases, keeps docs/INDEX.md current, and flags docs whose code changed.
---

# Notestradamus

Keeps a codebase's working docs in one place, findable by any name, and flags them when the code they describe changes.

## Before searching code

Read `docs/INDEX.md` first. Match the question against titles, summaries and aliases, and expand terms through `docs/GLOSSARY.md`. Open matching docs before grepping the code. Treat docs marked `outdated` as history, not truth.

## Writing a doc

1. Pick the type: explainer, investigation, plan, decision or status. Split a doc that mixes types.
2. Copy the matching template from `templates/` into the type's folder under `docs/`.
3. Name the file specifically, in kebab-case, one topic per file. Number decisions (`0007-...`). Start investigations with the ticket key or date.
4. Fill the front matter: `summary` in one sentence, 3 to 10 `aliases` (synonyms, code names, team shorthand, symptoms, abbreviations), `touches` as repo-relative paths, `related` docs, `status` and `last_checked` (today's date).
5. Rebuild the index with `notestradamus index` (or add the doc's line to `docs/INDEX.md` by hand if the tool isn't installed), and add any new shared terms to `docs/GLOSSARY.md`.

## Checking for stale docs

Run `notestradamus check`. Without the tool, for each doc find its last commit with `git log -1 --format=%h -- <doc>` and run `git log --oneline <that commit>..HEAD -- <touches>`. List any doc whose touched paths changed or no longer exist as needing review. Report and propose edits; never rewrite a doc's content during a check.

## Archiving

When a plan ships or is dropped, an investigation is resolved, or status work ends, move the doc to `docs/archive/`, set `status: archived`, add `outcome`, and move its index line to the Archived section.
