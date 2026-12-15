---
title: Notestradamus phase one spec
type: plan
summary: What phase one of Notestradamus covers, from folder layout and front matter to aliases, staleness checks and commands.
aliases:
  - spec
  - design doc
  - phase 1
  - mvp scope
touches:
  - src/notestradamus/
  - skills/notestradamus/
related: []
status: draft
last_checked: 2026-12-14
checked_at_commit: 26fcd6a
---

# Notestradamus phase one spec

## Summary and goals

Phase one gives every coding project one predictable place for working docs, one index, and alias fields, so an agent finds the right doc even when its search words differ from the doc's wording. The knowledge graph waits for phase two.

Goals:

- An agent asked about a topic finds the relevant doc in one or two steps, starting from the index.
- Docs are findable by synonyms, code names and nicknames, not only the words in their title.
- Each doc says which code it covers, so the skill can tell when it may be out of date.
- Everything is plain markdown in the repo, readable by any agent or person, with no extra service to run.

Not in phase one: semantic or vector search, the knowledge graph, and syncing docs to a wiki or Notion.

## What's built

Version 0.1.0 has the skill file, a template for each doc type, and the `notestradamus` command line tool (short name `nd`) with `index` and `check`. The templates carry each type's extra fields. The `find`, `new`, `update`, `archive` and `init` skill commands are next.

## Folder layout

All docs live under one folder at the repo root, split by doc type, with one index at the top.

```text
docs/
  INDEX.md          # every doc, one line each, grouped by type
  GLOSSARY.md       # shared terms and their synonyms
  explainers/       # how a piece of code works
  investigations/   # triage of a bug or incident
  plans/            # proposed features or changes
  decisions/        # decision records, numbered
  status/           # where a piece of work stands
  archive/          # finished plans, closed investigations, ended status docs
  _templates/       # one template per doc type, copied from the skill by /nd init
```

- File names are specific and kebab-case, one topic per file: `checkout-payment-retry-flow.md`, never `notes.md` or `payments.md`.
- Decision records are numbered so their order shows: `decisions/0007-use-idempotency-keys.md`.
- Investigations start with the ticket key, or the date when there is none: `investigations/PAY-1423-duplicate-charges.md`.
- Every markdown file under `docs/` counts as a doc and needs front matter, except `INDEX.md`, `GLOSSARY.md` and anything in a folder starting with `_`. Other tools must not drop their own files, such as generated plans, into `docs/` without front matter, or `check` flags them.
- CLAUDE.md and AGENTS.md get two short lines. For reading: "Before searching code to learn how something works, read docs/INDEX.md and open any matching doc." For writing: "When you write a doc about this codebase, use the Notestradamus skill to write and file it."

## Doc types

Five types cover the docs that come up in coding work. A doc that mixes two types is split into two docs linked through `related`.

| Type | Use it for | Lifespan | Folder |
| --- | --- | --- | --- |
| Explainer | How a flow, module or system works today | Long-lived, kept current | explainers/ |
| Investigation | Triaging a bug or incident: symptoms, findings, root cause | Archived once resolved | investigations/, then archive/ |
| Plan | A proposed feature or change: approach, steps, risks | Archived once shipped or dropped | plans/, then archive/ |
| Decision | One choice, the options weighed and why | Permanent; superseded, never edited away | decisions/ |
| Status | Where a piece of work stands and what comes next | Updated often, archived when the work ends | status/, then archive/ |

## Front matter template

Every doc starts with the same YAML front matter, which the skill fills when it writes or updates the doc.

```yaml
---
title: Checkout payment retry flow
type: explainer            # explainer | investigation | plan | decision | status
summary: How a failed card charge is retried, from the API call to the webhook.
aliases:                   # other words someone might search with
  - payment retries
  - charge retry
  - dunning
  - PaymentRetryJob
touches:                   # files, folders or modules this doc describes
  - src/payments/retry/
  - src/webhooks/stripe.ts
related:                   # other docs, by path under docs/
  - decisions/0007-use-idempotency-keys.md
status: current            # draft | current | outdated | archived
last_checked: 2026-12-14
checked_at_commit: a1b2c3d # commit the doc was last verified against
---
```

- `summary` is one sentence and becomes the doc's line in the index.
- `touches` holds repo-relative paths, with folders ending in `/`. It drives the staleness check.
- `outdated` means known to be wrong but kept for history; agents should not trust it.
- Some types add fields: decisions add `supersedes` and `superseded_by`, and investigations add `ticket`. Plans, investigations and status docs add `outcome` when they're archived.
- Every value stays on one line. Multi-line `>` and `|` values are rejected with a clear error, since summaries are one sentence anyway.
- Quote a value or list item that contains a comma or ` #`: `aliases: ["retry, backoff", dunning]`. Inside double quotes, `\"` and `\\` are escapes. Inside single quotes, `''` is an apostrophe and everything else is literal.
- The templates ship inside the skill, in `skills/notestradamus/templates/`, and `/nd init` copies them into `docs/_templates/`.

## Index format

`docs/INDEX.md` is where an agent starts: one line per doc, grouped by type, with aliases on the same line so one read or grep of the index catches synonyms.

```markdown
# Docs index

Agents: read this first, then open the docs that match. Generated by `notestradamus index` from each doc's front matter; don't edit by hand.

## Explainers

- [Checkout payment retry flow](explainers/checkout-payment-retry-flow.md): How a failed card charge is retried. Aliases: payment retries, charge retry, dunning. `current`

## Decisions

- [0007 Use idempotency keys](decisions/0007-use-idempotency-keys.md): Why every charge call carries an idempotency key. Aliases: idem key, duplicate charge guard. `current`

## Archived

- [Retry backoff plan](archive/retry-backoff-plan.md): Shipped in v4.2. `archived`
```

- `notestradamus index` rebuilds the index from front matter, so nobody edits it by hand. `notestradamus index --check` fails when the index is out of date, for CI.
- Outdated docs stay listed with their `outdated` tag, so agents know not to rely on them.
- Archived docs sit in a short section at the bottom, kept for history but out of the way.

## Alias conventions

Aliases close the gap between the words in a doc and the words someone searches with. The skill proposes them whenever it writes or updates a doc.

Each doc's aliases should cover:

1. Synonyms: retry, re-attempt, recovery.
2. Code names: classes, functions, tables and services, such as `PaymentRetryJob` or `retry_queue`.
3. Team shorthand: product names, ticket keys and nicknames, such as "the dunning job".
4. Symptoms: how a user report or a log line would describe the problem, such as "card declined twice".
5. Abbreviations both ways: "idempotency key" and "idem key".

Rules:

- Use 3 to 10 aliases per doc, in lower case except code names, and skip words already in the title.
- `docs/GLOSSARY.md` maps shared terms to their synonyms, such as "subscription = plan = membership". The skill expands a search through the glossary before it greps.
- When a search misses and the right doc turns up later, the skill adds the missed search words to that doc's aliases.

## Staleness checks

`notestradamus check` flags a doc for review when code it `touches` has changed since the commit it was last checked against.

1. Read each doc's `touches` and `checked_at_commit`.
2. Run `git log <checked_at_commit>..HEAD -- <touches>` to see whether any touched path changed.
3. Flag the doc if a touched path changed, a touched path no longer exists, or `checked_at_commit` is unknown.
4. When an agent or person re-verifies the doc, update `last_checked`, `checked_at_commit` and, if needed, `status`. A doc can't record the commit that changes it, so `checked_at_commit` names the commit before the edit, and that edit must not also change any touched path.

- Docs with no `touches`, such as most status docs, fall back to age: they're flagged once `last_checked` is older than `--max-age` days, 30 by default.
- Docs with missing or broken front matter, or no title, type, summary or status, are flagged too. Archived and outdated docs are skipped.
- A `last_checked` date more than one day in the future is flagged. One day of slack lets a writer ahead of UTC pass a CI runner on UTC.
- A doc under `archive/` whose status isn't `archived` is flagged, and docs under `archive/` are never checked for staleness, so `check` and the index agree on what's archived.
- The command exits 1 when it finds anything, so it can run in CI or a pre-commit hook, and `--json` prints findings for agents and scripts.
- A check only reports. It never rewrites a doc's content on its own.

## Skill commands and workflows

The skill offers seven commands, and it also runs on its own whenever an agent is about to write a doc or answer how some code works. `/nd check` and `/nd index` call the command line tool. The other command names are proposals.

People can start the skill three ways:

- By its full name, `/notestradamus:notestradamus`, which always works.
- With `/nd` as a short form for the commands below. The full name keeps working alongside it.
- With plain requests, such as "write up how the retry flow works" or "which docs are stale?". Claude matches these against the skill's description.

The skill's description and the two lines in CLAUDE.md and AGENTS.md cover working docs about code. A team that wants Notestradamus for every document Claude writes in the repo can opt in: `/nd init` offers a wider line, "When asked to create or write any document, use the Notestradamus skill to write and file it." Without that line, other documents are written the usual way.

| Command | What it does |
| --- | --- |
| `/nd init` | Sets up the folder, templates, index, glossary and the CLAUDE.md or AGENTS.md pointer, then offers to file existing loose docs. |
| `/nd new <type> <topic>` | Writes a doc from that type's template, fills summary, aliases, touches and related, files it and updates the index. |
| `/nd find <question>` | Searches the index and aliases, expanded through the glossary, then doc bodies, and returns the best few docs with why each matched. |
| `/nd update <doc>` | Re-reads the touched code, revises the doc, refreshes aliases and the checked fields. |
| `/nd check` | Lists docs that need review, `touches` paths that no longer exist, and docs missing front matter. |
| `/nd archive <doc>` | Moves a finished plan, investigation or status doc to archive/ with its outcome and updates the index. |
| `/nd index` | Rebuilds INDEX.md and checks GLOSSARY.md against current aliases. |

Adopting the skill in an existing repo (`/nd init`):

1. Find markdown docs outside `docs/` that look like working notes, plans or explainers.
2. Propose a type, a new file name and front matter for each, and show the list for approval.
3. Move the approved docs with `git mv` so their history is kept.
4. Build the index and a first glossary from the docs' aliases.
5. Add the reading and writing lines to CLAUDE.md and AGENTS.md, and offer the opt-in line that sends every document request through the skill.

## Reliable triggering

Whether a plain request starts the skill is the agent's judgment call, so it can miss. Phase one doesn't try to make matching certain. It makes a miss cheap and catches it automatically, in four layers from least to most reliable:

1. The skill's description lists the words people use for these docs, such as "write up", "document how X works", "postmortem", "RFC", "ADR" and "notes on", so more requests match.
2. The reading and writing lines in CLAUDE.md and AGENTS.md are always loaded, so agents follow them more reliably than a description match.
3. The plugin ships two hooks. Claude Code runs them itself, so they fire every time:
   - After any markdown file is written under `docs/`, a hook runs the check on that file. If its front matter is missing or broken, the agent is told at once and fixes it, whether or not the skill started.
   - At session start, a hook puts a pointer to `docs/INDEX.md` into context, or the index itself when it's small, so finding docs doesn't depend on the skill starting.
4. `notestradamus check` in CI fails on any doc under `docs/` without valid front matter. This is the last net, and the only one that covers agents without hooks, such as Cursor and Codex.

- With these layers the skill is best effort and the hook after writes is the guarantee.
- A doc written outside `docs/`, such as a loose `NOTES.md` at the repo root, is caught only by layer 2. The hooks don't flag markdown outside `docs/`, because that would nag about READMEs and changelogs.

## Phase two: knowledge graph

Phase two builds a graph from fields phase one already collects, so no doc needs rewriting.

- `touches` gives doc-to-code links, so an agent editing a file can pull up every doc about it, and a pull request can list the docs it may make stale.
- `related`, `supersedes` and `superseded_by` give doc-to-doc links.
- Aliases and the glossary become shared concepts that connect docs using the same terms.
- Semantic search over doc bodies can sit beside the alias search.

To keep that path open, phase one keeps `touches` repo-relative and `related` as paths under `docs/`, so both parse cleanly later.

## Open questions

- [x] Root folder: `docs/`, `docs/dev/`, or a hidden folder like `.agent-docs/`? Many repos already use `docs/` for user-facing docs. Resolved: `docs/`, with `--docs` to point the tool elsewhere.
- [x] Should teams commit these docs to the shared repo, or keep them local and gitignored? Resolved: committed, since staleness checks run in CI.
- [ ] Are the five doc types right, or are runbooks, meeting notes or others missing?
- [x] Should the skill be run by `/nd` commands, by plain requests, or both? Resolved: all of them. The full name always works, `/nd` is a short form, plain requests trigger the skill, and `/nd init` offers an opt-in line so every document request uses it.
- [ ] Should `/nd init` also offer a pre-commit hook for `notestradamus check`? Is 30 days the right default for docs with no `touches`?
- [ ] Should proposed aliases be added quietly, or shown for approval each time?
- [x] Which other agents need to read these docs (Cursor, Copilot, Codex)? That decides whether the pointer goes in CLAUDE.md, AGENTS.md or both. Resolved: both.
- [x] One skill installed per person across all repos, or a copy checked into each repo? Resolved: one install per person, as a Claude Code plugin.
