# Notestradamus phase one spec

## Summary and goals

Phase one gives every coding project one predictable place for working docs, one index, and alias fields, so an agent finds the right doc even when its search words differ from the doc's wording. The knowledge graph waits for phase two.

Goals:

- An agent asked about a topic finds the relevant doc in one or two steps, starting from the index.
- Docs are findable by synonyms, code names and nicknames, not only the words in their title.
- Each doc says which code it covers, so an agent about to rely on it can see whether that code has changed since the doc was written.
- Everything is plain markdown in the repo, readable by any agent or person, with no extra service to run.

Not in phase one: semantic or vector search, the knowledge graph, syncing docs to a wiki or Notion, and deciding whether a doc is out of date. The tool reports what it knows for certain, and the agent or person reading judges the rest.

## What's built

Version 0.4.0 has Part A of the build order: the skill, a template for each doc type, the typed-only command skills including `/notestradamus:init`, private notes kept outside the repo, a marketplace file so the plugin installs with `/plugin install`, and the bundled `notestradamus` tool (short name `nd`) with `init`, `where`, `index`, `check` and `find`. `check` flags only problems that are certain, and `find` shows when a doc's code has changed since the doc did. It also has the three hooks in "Reliable triggering", and leaves other plugins' docs alone while keeping them findable, as in "Working with other plugins". Part B comes next, as set out under "Build order".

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
  _templates/       # one template per doc type, copied in by `nd init`
```

The folder is `docs/` at the repo root unless the person chose private notes (below). The rest of this spec says `docs/` for whichever folder is in use.

- File names are specific and kebab-case, one topic per file: `checkout-payment-retry-flow.md`, never `notes.md` or `payments.md`.
- Decision records are numbered so their order shows: `decisions/0007-use-idempotency-keys.md`.
- Investigations start with the ticket key, or the date when there is none: `investigations/PAY-1423-duplicate-charges.md`.
- Every markdown file under `docs/` counts as a doc and needs details, except `INDEX.md`, `GLOSSARY.md`, anything in a folder starting with `_`, and anything listed in the ignore file, which is how another tool's files, such as generated plans, stay as they are. See "Working with other plugins".
- CLAUDE.md and AGENTS.md get two short lines. For reading: "Before searching code to learn how something works, read docs/INDEX.md and open any matching doc." For writing: "When you write a doc about this codebase and no other skill says where to save it, use the Notestradamus skill to write and file it."

### Private notes

One person can keep private notes on a repo they share with others, with nothing committed to it.

- The notes live in a folder outside the repo. `/notestradamus:init` asks where, offering `~/notes/<repo-name>/` as the default, and sets nothing up until the person answers. Outside is safer than a hidden folder inside the repo, which `git clean -fdx` or deleting the clone would wipe, and which could collide with the repo's own `docs/`. The folder can be its own git repo for history or backup.
- `nd init --private <folder>` sets up the folder and stores its path in the repo's own git settings, `git config notestradamus.docs <folder>`. That lives in `.git/config`, so it's never committed and applies to that clone only. It refuses a folder inside the repo, where the notes could end up committed, and saves the setting only once the folder is set up.
- Every command finds the folder the same way: `--docs` first, then the `notestradamus.docs` git setting, then `docs/`. `nd where` prints the folder in use and where that choice came from, for when the person forgets.
- The reading and writing lines go in `CLAUDE.local.md` at the repo root, which Claude Code loads on its own, and name the notes folder. `/notestradamus:init` adds `CLAUDE.local.md` to the personal ignore list, the file `git rev-parse --git-path info/exclude` names (`.git/info/exclude` in a plain clone; `.git` is a file in a worktree or submodule), so `.gitignore` stays untouched. Agents that read only AGENTS.md have no personal equivalent and won't see the lines. An ignore list can't hide a file git already tracks, so when `CLAUDE.local.md` or `.claude/settings.local.json` is tracked, `/notestradamus:init` leaves it unchanged and asks where the lines should go.
- Claude Code asks before reading or editing outside the repo, so `/notestradamus:init` offers to add the notes folder to `permissions.additionalDirectories` in the repo's `.claude/settings.local.json`, also listed in that ignore list. It asks before changing that file.
- Choosing shared docs in a clone that has private notes set first removes the setting, `git config --unset notestradamus.docs`, after asking; the notes folder stays.
- A team folder other than `docs/`, set in a committed file, can come later. Until then anyone can point their own clone elsewhere with the git setting.

## Doc types

Five types cover the docs that come up in coding work. A doc that mixes two types is split into two docs linked through `related`.

| Type | Use it for | Lifespan | Folder |
| --- | --- | --- | --- |
| Explainer | How a flow, module or system works today | Long-lived, kept current | explainers/ |
| Investigation | Triaging a bug or incident: symptoms, findings, root cause | Archived once resolved | investigations/, then archive/ |
| Plan | A proposed feature or change: approach, steps, risks | Archived once shipped or dropped | plans/, then archive/ |
| Decision | One choice, the options weighed and why | Permanent; superseded, never edited away | decisions/ |
| Status | Where a piece of work stands and what comes next | Updated often, archived when the work ends | status/, then archive/ |

## Doc details

Every doc ends with a details block, which the skill fills when it writes or updates the doc. The block is an HTML comment that opens with a `<!-- notestradamus` line, closes with a `-->` line and is the last thing in the file.

```
<!-- notestradamus
title: Checkout payment retry flow
type: explainer            # explainer | investigation | plan | decision | status
summary: How a failed card charge is retried, from the API call to the webhook.
status: current            # draft | current | outdated | archived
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
-->
```

- Why a hidden block at the end: the details used to be YAML front matter at the top of the file. GitHub and VS Code's preview show front matter as a table above the doc, and with ten aliases and a dozen touched paths that table filled the first screen of every doc. Both hide an HTML comment, so the page now opens with the doc itself. The table gave a reader little: the title repeats the heading, the type repeats the folder, and the index already carries the summary.
- The one detail a reader does need is that a doc is outdated or archived. The skill writes that in a line under the heading, with a link to what replaces it or the outcome.
- The block must end the file. Text after it is an error, so a section added at the end can't quietly drop the doc's details. A block inside a code fence is an example and stays body text. A `-->` inside a value is an error too, since viewers end the comment there and show the rest.
- Front matter is an opt-in, for people who read their docs in a tool that uses it, such as Obsidian. `nd init --front-matter` writes the templates with the same details as YAML front matter at the top. The skill writes every doc from a template, so the templates decide the form and no setting is stored. A plain `nd init` adds missing templates in the form most of the folder's templates have. `nd init --no-front-matter` goes back to the hidden block, which is also how a folder set up by version 0.2.0 or earlier moves to it. Existing docs aren't converted.
- The tool reads both forms, so docs written with front matter stay valid. A doc with both is read as one set, and a field in both places is an error.
- `summary` is one sentence and becomes the doc's line in the index.
- `touches` holds repo-relative paths, with folders ending in `/`. `find` uses it to show whether that code has changed since the doc did, and `check` flags a path that no longer exists.
- `outdated` means known to be wrong but kept for history; agents should not trust it.
- Older docs may carry `last_checked` or `checked_at_commit`. Both are ignored.
- Some types add fields: decisions add `supersedes` and `superseded_by`, and investigations add `ticket`. Plans, investigations and status docs add `outcome` when they're archived.
- Every value stays on one line. Multi-line `>` and `|` values are rejected with a clear error, since summaries are one sentence anyway. A value that contains `: ` or ends with `:` goes in double quotes; unquoted, it's rejected, as standard YAML rejects it, so the same details stay valid as front matter.
- Quote a value or list item that contains a comma or ` #`: `aliases: ["retry, backoff", dunning]`. Inside double quotes, `\"` and `\\` are escapes. Inside single quotes, `''` is an apostrophe and everything else is literal.
- The templates ship inside the Python package, in `src/notestradamus/templates/`, so `nd init` can copy them into `docs/_templates/` from a `pip` install too. The skill writes docs from `docs/_templates/`, so a team or person can edit their own. When a template is missing, as in a folder set up before `nd init` existed, the skill runs `nd init`, which adds it and keeps every existing file.

## Index format

`docs/INDEX.md` is where an agent starts: one line per doc, grouped by type, with aliases on the same line so one read or grep of the index catches synonyms.

```markdown
# Docs index

Agents: read this first, then open the docs that match. Generated by `notestradamus index` from each doc's details; don't edit by hand. `nd find` also searches markdown files that aren't listed here.

## Explainers

- [Checkout payment retry flow](explainers/checkout-payment-retry-flow.md): How a failed card charge is retried. Aliases: payment retries, charge retry, dunning. `current`

## Decisions

- [0007 Use idempotency keys](decisions/0007-use-idempotency-keys.md): Why every charge call carries an idempotency key. Aliases: idem key, duplicate charge guard. `current`

## Archived

- [Retry backoff plan](archive/retry-backoff-plan.md): Shipped in v4.2. `archived`
```

- `notestradamus index` rebuilds the index from each doc's details, so nobody edits it by hand. It lists docs with valid details; the rest are still found by `nd find`. `notestradamus index --check` fails when the index is out of date, for CI. It ignores the header's wording, so an upgrade alone never fails it.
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

## Checks and changed code

Phase one doesn't try to decide whether a doc is stale. The tool reports what it can know for certain, and the agent or person reading the doc judges the rest.

`notestradamus check` flags only what is certainly wrong:

- Details that are missing or broken, lack a title, type, summary or status, or have an unknown type or status. Files listed in the ignore file are skipped.
- A path in `touches` that no longer exists. Archived and outdated docs are skipped, since they're history.
- A doc under `archive/` whose status isn't `archived`, so `check` and the index agree on what's archived.

The command exits 1 when it finds anything, so it can run in CI or a pre-commit hook, and `--json` prints findings for agents and scripts. It reads no git history, so a shallow clone works. A check only reports. It never rewrites a doc's content on its own.

`nd find` adds one line to a result when the doc's code has changed since the doc did, such as "3 commits to the touched files since this doc last changed; confirm against the code."

- The count is the commits to the doc's `touches` after the doc's own last commit. A doc with no commit in the repo, because it's private notes outside it or not committed yet, is counted from the time its file was last modified.
- The line is shown for explainers and status docs, the two types that say how things are now. Investigations, plans and decisions record a moment, and code changing after them is expected.
- No line means no commits, no `touches`, or no way to count, as in a shallow clone. Outdated docs already carry their own warning.
- `--json` gives the count as `changed_since`, left out when there's nothing to count.
- The line is a fact, never a verdict. An agent that sees it reads the touched code before relying on the doc, and brings the doc up to date while it's there.
- Any committed edit to a doc resets the count, even one that only adds an alias. So before a small edit to a doc whose line shows commits, the agent brings the doc up to date first.

Why there's no staleness check: versions up to 0.2.0 had one. `check` flagged a doc when its touched code had a commit after the doc's own last commit, or after a `last_checked` date in the front matter, and flagged a doc with no `touches` after 30 days. It was dropped because:

- A commit to a touched file says the code changed, never that the doc is wrong. A rename or a change to an unrelated function flagged the doc, and a folder in `touches` flagged it on every commit.
- It missed real drift: a change in a file the doc didn't list, or any doc that had a typo fixed since.
- Failing CI on a guess teaches people to silence it. In this repo the quickest way to pass was to commit the spec alongside each code change.
- Plans, investigations and decisions can't go stale this way, and a plan was flagged the moment work on it began.
- It carried most of the tool's edge cases: shallow clones, squash merges, dates for private notes and time zones.

`touches` stays in every doc, so a better check can come later without rewriting any doc.

## Skill commands and workflows

The plugin ships one skill that Claude starts on its own and one small skill per command that people type. It follows the layout of Matt Pocock's skills plugin: typed-only skills set `disable-model-invocation: true`, so Claude never starts them and their descriptions stay out of context, which keeps them from competing with the main skill.

| Skill | How it starts | What it does |
| --- | --- | --- |
| `notestradamus` | On its own, from plain requests and before an agent searches code | Holds every workflow below. |
| `/notestradamus:find <words>` | Typed only | Runs the find workflow. |
| `/notestradamus:new <type> <topic>` | Typed only | Runs the writing workflow. |
| `/notestradamus:update <doc>` | Typed only | Runs the update workflow. |
| `/notestradamus:archive <doc>` | Typed only | Runs the archive workflow. |
| `/notestradamus:init` | Typed only | Runs the adoption workflow below. |
| `/notestradamus:check` and `index` | Not skills | The agent runs the bundled tool directly. |

- Each typed-only skill is a few lines: it loads the `notestradamus` skill and follows one named section of it, passing its arguments through. Workflows are written once, in the main skill, because plain requests only ever reach the main skill.
- Plain requests, such as "write up how the retry flow works" or "is there a doc on billing?", start the main skill from its description. Its description lists the words people use for these docs, such as "write up", "document how X works", "postmortem", "RFC", "ADR" and "notes on". The description must stay under Claude Code's listing cap of 1,536 characters.
- There's no `/nd` short form inside Claude Code: plugin skills are always prefixed with the plugin's name, so it would be `/notestradamus:nd` at best. `nd` stays the short name of the command line tool.

The skill's description and the two lines in CLAUDE.md and AGENTS.md cover working docs about code. A team that wants Notestradamus for every document Claude writes in the repo can opt in: `/notestradamus:init` offers a wider line, "When asked to create or write any document, and no other skill says where to save it, use the Notestradamus skill to write and file it." Without that line, other documents are written the usual way.

### The bundled tool

The plugin already contains the whole repo, including the Python package, so the skills run that copy instead of asking anyone to install it.

- The repo is its own marketplace: `.claude-plugin/marketplace.json` lists the one plugin, read from the repo root. `/plugin marketplace add sakarpanta/notestradamus`, or a local path, then `/plugin install notestradamus@notestradamus` installs it. `claude --plugin-dir <path>` loads a working copy for one session.

- The skill ships a launcher at `skills/notestradamus/scripts/nd`. It finds the package relative to its own path, puts it ahead of any installed copy, and runs it with the repo's top folder as the repo, found from the current folder, so it works from a subfolder too. The skill calls it by the skill's own base folder, which Claude Code gives it when the skill loads.
- The package keeps running on Python 3.9, the version macOS ships, so the launcher works without installing a newer Python. CI tests 3.9 too.
- Installing with `pip` stays possible, for CI and for people who want `nd` in their shell. It's no longer the main path in the README.
- The skills no longer fall back to doing the tool's steps by hand: the tool is always there.

### Finding docs

`nd find <words>` returns the docs that best match a question, with the reason each matched. `--json` prints the same for agents and scripts, `--limit` sets how many to show, at least 1 (5 by default), and `--all` includes archived docs.

1. Lower-case the query and split it into terms at spaces, commas, slashes and hyphens, trimming punctuation from each end, so code names like `c++` and `retry.py` stay whole. Drop common question words, such as "how", "does", "the", "what", "where", "why", "is" and "a", so a question like "how does the retry flow work" searches for "retry", "flow" and "work".
2. Expand through `docs/GLOSSARY.md`. A glossary line such as `- stale = outdated = out of date` is a group of entries. When an entry appears in the query as whole words, ignoring case, every other entry in the group joins the search as a glossary term. Entries of several words, like "out of date", match as a phrase.
3. Score each doc. A term matches a field when the field contains it starting at a word boundary, ignoring case, so "retry" matches "retrying" and "out of date" matches as a phrase. Terms shorter than three characters, such as "db", match whole words only. Each matched term scores 4 in the title or an alias, 2 in the summary and 1 in the body, counted once per field. A glossary term scores half. A term that is both typed and reached through the glossary counts once, as typed.
4. Sort by score, highest first, then by path. Drop docs that score nothing. Docs without valid details are scored too, as "Working with other plugins" sets out. Mark outdated docs, and leave archived docs out unless `--all` is given.

Each result shows the doc's path, title and status, then the terms that matched and where, such as `title "retry"` or `alias "membership", via glossary from "subscription"`. A result whose code has changed since the doc did also gets the line described under "Checks and changed code".

When a search misses and the right doc turns up later, the agent adds the missed search words to that doc's aliases without asking, runs `nd index`, and lists what it added in its reply. When `find` showed commits to that doc's touched files, the agent brings the doc up to date first, since committing the alias edit resets that count. It edits the details by hand until the tool can write them.

### Build order

- **Part A, done:** the skill layout above, the trigger words, the writing line in this repo's CLAUDE.md and AGENTS.md, the bundled launcher, `nd find`, and a staleness check based on each doc's own last commit (since dropped, see the next item), with `checked_at_commit` removed from the templates, the skill and this repo's docs. Then `nd init`, `nd where`, `/notestradamus:init`, private notes, the `last_checked` fallback for docs with no commit, and the marketplace file.
- **Dropping the staleness check, done:** remove it from `check` along with `--max-age`, and remove `last_checked` from the templates, the skill and this repo's docs. Remove the "which docs are stale" workflow from the skill and the claims from the README and the plugin's descriptions. Add the changed-code line to `nd find`. CI stops fetching the full history.
- **Hooks, done:** the three hooks in "Reliable triggering".
- **The details block, done:** docs keep their details in a hidden block at the end of the file, with front matter as an opt-in through `nd init --front-matter`. See "Doc details".
- **Other plugins' docs, done:** `find` searches every doc, the index lists only docs with valid details, an ignore file names folders that don't need them, and the writing line leaves other skills' files where they save them. See "Working with other plugins".
- **Part B, later:** a details editor, `nd new` and `nd archive`.
- **Follow-up:** files that belong to a doc, such as a script that reproduces a bug or a query an explainer relies on. Each doc may have a folder of the same name beside it, like `investigations/PAY-1423-duplicate-charges/repro.py`, listed in a new `files:` field. `find` matches their names, `check` flags a listed file that's missing, and the skill saves such scripts there instead of in a scratch folder. Today the tool reads only `.md` files, so a script in the docs folder is neither flagged nor findable.

Until Part B lands, the new, update and archive workflows are written instructions: the agent copies the template, moves files with `git mv` and edits the details itself.

`nd init` sets up the docs folder: the folder itself, an `INDEX.md` listing any docs already there, a `GLOSSARY.md` with only its heading, and `_templates/` with one template per type. It never overwrites a file that's already there, reports what it created and what it kept, and is safe to run twice. The one exception is `--front-matter` and `--no-front-matter`, which switch templates nobody has edited and report them as updated. Type folders appear when their first doc is written, since git doesn't keep empty folders.

Adopting the skill in a repo (`/notestradamus:init`):

1. Ask whether the docs are shared in the repo or private notes. For private notes, ask where the folder should go, offering `~/notes/<repo-name>/`, and wait for the answer.
2. Run `nd init`, or `nd init --private <folder>`.
3. Find markdown docs outside the docs folder that look like working notes, plans or explainers. For private notes, offer only files git doesn't track: moving committed notes out of a shared repo would delete them for everyone else.
4. Propose a type, a new file name and details for each, and show the list for approval.
5. Move the approved docs, with `git mv` when they stay in the repo so their history is kept.
6. Build the index and a first glossary from the docs' aliases.
7. Add the reading and writing lines: to CLAUDE.md and AGENTS.md for shared docs, asking which to create when neither exists, or to `CLAUDE.local.md` for private notes, with the private steps above. Offer the opt-in line that sends every document request through the skill.

## Reliable triggering

Whether a plain request starts the skill is the agent's judgment call, so it can miss. Phase one doesn't try to make matching certain. It makes a miss cheap and catches it automatically, in four layers from least to most reliable:

1. The skill's description lists the words people use for these docs, such as "write up", "document how X works", "postmortem", "RFC", "ADR" and "notes on", so more requests match.
2. The reading and writing lines in CLAUDE.md and AGENTS.md are always loaded, so agents follow them more reliably than a description match.
3. The plugin ships three hooks. Claude Code runs them itself, so they fire every time:
   - After the agent writes or edits a markdown file in the docs folder, a hook checks that file and brings `INDEX.md` up to date. If the file's details are missing or broken, the agent is told at once and fixes it, whether or not the skill started.
   - At session start, a hook puts the index itself into context while it's 4,000 characters or less, about 1,000 tokens, so the agent can open the right doc in one step. Above that it puts in one line instead, naming the index and how many docs it lists, so the cost stays flat as docs pile up. It runs again on resume and after compaction, as Claude Code does for every session-start hook.
   - When the agent starts an Explore, Plan or general-purpose helper, a hook gives the helper the same text. Explore and Plan helpers start without CLAUDE.md, and the session-start hook doesn't reach helpers, so without this hook a "how does X work" question handed to one would skip the docs.
4. `notestradamus check` in CI fails on any doc under `docs/` without valid details, unless the ignore file lists it. This is the last net, and the only one that covers agents without hooks, such as Cursor and Codex.

How the hooks are built:

- The plugin declares them in `hooks/hooks.json`. Each runs the bundled launcher with the hook's JSON on standard input: `nd hook post-write`, `nd hook session-start` or `nd hook subagent-start`. The logic is Python with tests like the rest of the tool.
- A hook never shows an error. Each command first checks that `python3` exists and exits quietly if not, `nd hook` exits 0 whatever happens inside it, and each hook is cut off after 10 seconds. Without this, a missing Python or a bug would put an error on every write in every repo.
- The hooks act only in a folder Notestradamus set up: one whose `INDEX.md` starts with the header `nd index` writes. The plugin is installed once per person, so its hooks run in every repo they open, and many repos have a `docs/` folder that has nothing to do with Notestradamus. The header also tells a generated index apart from a docs site's own `index.md`, which is the same file name on a Mac.
- "The docs folder" is the one `nd where` reports for the session's repo, so private notes outside the repo are covered. The after-write hook also tries the repo the written file is in, so a doc written into another set-up repo is still checked.
- The after-write hook says nothing for a file outside the docs folder, for `INDEX.md`, `GLOSSARY.md` and `_templates/`, or for a file the ignore file lists.
- The after-write hook checks the doc's details only, the same rules `nd check` applies for malformed docs.
- The after-write hook rebuilds `INDEX.md` itself when it no longer matches the docs, and tells the agent in one line that it did. A new doc always leaves the index out of date for a moment, so reporting that instead would be a complaint on every new doc.
- The session-start text names the docs folder in full, because the index's links are relative to it, and says the index is already loaded, so the agent doesn't read `INDEX.md` a second time. When the index lists no docs, the hook says nothing, or names `nd find` when there are other markdown files to search.
- Messages reach the agent as extra context, beside the write's result or at the start of the session or helper. The person doesn't see an error.
- The after-write hook sees only the agent's own file tools. A doc changed through the shell, such as one moved with `git mv`, or edited by a person isn't checked until CI runs.
- Hooks can't be turned off per repo; turning the plugin off turns them off.
- Other ways considered for session start: the whole index always, whose cost grows with every doc; only the one-line pointer, which always costs an extra read; and no hook, relying on the CLAUDE.md line, which works only when the agent follows it. The index under a cap gets the one-step find at a bounded cost.

- With these layers the skill is best effort. The hook after writes catches a doc the agent writes with its file tools, and CI catches the rest.
- A doc written outside `docs/`, such as a loose `NOTES.md` at the repo root, is caught only by layer 2. The hooks don't flag markdown outside `docs/`, because that would nag about READMEs and changelogs.

## Working with other plugins

Other plugins write docs into the same folder: Superpowers saves specs and plans under `docs/superpowers/`, and Matt Pocock's skills save decision records in `docs/adr/`. Those files have no details, or front matter that means something else. The aim is that they can be found, and are otherwise left alone: never edited, moved or required to carry our details.

Up to 0.3.0 they weren't. `find` and the index left out a file with no details without saying so, `check` failed on it, and the after-write hook told the agent to add details. Adding them could break the file: a decision record with `status: accepted` in its front matter failed for its unknown status, and with a details block added it failed for having `status` twice.

Below, a doc has valid details when `check` has no complaint about the details themselves: they can be read, and they hold a title, type, summary and status with a known type and status.

### Find every doc

`nd find` searches every markdown file in the docs folder that it can read as UTF-8, outside folders starting with `_`.

- It uses whichever details it could read. With no title among them, the title is the file's first `#` heading outside a code fence, front matter and the details block, or the file name when there's none, and the words in the file name count as part of the title, with `-` and `_` read as spaces.
- When the details are missing or can't be read at all, the whole file is searched as body text. A typo in the details no longer hides a doc.
- A result without valid details shows `no valid details` in place of a status, so the agent knows nobody has said whether the doc is current. `--json` gives `"valid": false` and a null `status`.
- Ranking doesn't change. A title or alias match already counts four times a body match.

### The index lists valid docs

`INDEX.md` lists only docs with valid details, and the "Other" section goes. The index is loaded at session start under a 4,000-character cap, so its lines go to docs that have a summary and aliases. A doc listed in 0.3.0 despite a bad type or status, such as `status: curent`, drops out until it's fixed; `check` and the hook already flag it.

The header always carries one more sentence: "`nd find` also searches markdown files that aren't listed here." It's fixed, so the index never changes because of a file it doesn't list, and `index --check` already ignores the header's wording.

When the index lists no docs but `find` has files to search, as in a repo whose only docs are another plugin's, the session-start and helper hooks give one line that names the folder and `nd find`, instead of saying nothing.

### Ignore folders

`docs/.notestradamus-ignore` lists what doesn't need our details, one folder or file per line, relative to the docs folder:

```text
# written by Superpowers
superpowers/
# decision records in another format
adr/
```

- `check`, the index and the after-write hook skip an ignored file, valid details or not. `find` still searches it. To keep files out of `find` too, put them in a folder that starts with `_`, as today.
- A line ending in `/` is a folder and covers everything under it. Any other line is one file. Both are matched from the top of the docs folder, by whole path parts and exact case, so `adr/` doesn't cover `notes/adr/`.
- Blank lines and lines starting with `#` are skipped. There are no wildcards and no comments after a path. A line that matches nothing is fine, since a folder can come and go.
- A line written from habit still works: space around it and a leading `./` or `/` are dropped, `\` is read as `/`, and a line that names an existing folder covers it without the closing `/`. A byte-order mark or bytes that aren't UTF-8 don't stop the file being read.
- It's a file in the docs folder, not a git setting, so a team shares it through the repo.
- Nothing is ignored by default. When the agent writes the ignore file, the after-write hook rebuilds the index.

### Messages that name the way out

A file is in another folder when it sits inside a folder of the docs folder whose top part isn't one of the five type folders or `archive`: `superpowers/plans/x.md` is, `plans/x.md` and a loose `notes.md` aren't.

- When the agent writes a file without valid details in another folder, the after-write hook gives two ways out, in this order. If the agent wrote it there because another skill's instructions said to, it leaves the file as it is, adds the top folder, such as `superpowers/`, to the ignore file, and says so in its reply. Otherwise it adds details. The message also says never to list a folder of the repo's own docs. Everywhere else the message stays as it was.
- `check` adds the same pointer, with the line to add, to its first finding for such a file, so someone who only sees CI has a way out too.

### The writing line

The writing line in CLAUDE.md and AGENTS.md becomes "When you write a doc about this codebase and no other skill says where to save it, use the Notestradamus skill to write and file it." The wider opt-in line gets the same exception. Superpowers tells the agent that CLAUDE.md outranks skills, so without the exception the agent could file a Superpowers plan under `plans/`, where that plugin's later steps won't look. A repo set up before this keeps the old line until someone edits it; the README says how.

A markdown path that isn't a file, such as a folder named `x.md` or a link to nowhere, is skipped by every command.

### Limits and what's left out

- With private notes, only the notes folder is searched. Docs that other plugins write to `docs/` in the repo aren't found, checked or listed.
- `check` still fails on a file without valid details that isn't ignored, so someone using Superpowers sees one message from the hook, or one red check, before the folder is ignored. Requiring details only in the type folders would avoid that, but would silently stop covering any folder a team adds, such as `runbooks/`.
- A limit on how many results without valid details `find` shows. Long plans may crowd results on body words; it waits until that shows up in use.
- `/notestradamus:init` doesn't propose ignore lines. The hook and `check` cover it, and those folders usually appear after setup.
- Other plugins' files aren't moved into the type folders, since those plugins look for them where they saved them.
- A `GLOSSARY.md` at the repo root, where Matt Pocock's skills keep one, isn't read. Its format is different, so a repo using both has two glossaries for now.

## Phase two: knowledge graph

Phase two builds a graph from fields phase one already collects, so no doc needs rewriting.

- `touches` gives doc-to-code links, so an agent editing a file can pull up every doc about it, and a pull request can list the docs that describe the code it changes.
- `related`, `supersedes` and `superseded_by` give doc-to-doc links.
- Aliases and the glossary become shared concepts that connect docs using the same terms.
- Semantic search over doc bodies can sit beside the alias search.
- A real staleness check, if one proves possible, belongs here: an agent reading a doc beside the diff of its touched code.

To keep that path open, phase one keeps `touches` repo-relative and `related` as paths under `docs/`, so both parse cleanly later.

## Open questions

- [x] Root folder: `docs/`, `docs/dev/`, or a hidden folder like `.agent-docs/`? Many repos already use `docs/` for user-facing docs. Resolved: `docs/`, with `--docs` to point the tool elsewhere.
- [x] Should teams commit these docs to the shared repo, or keep them local and gitignored? Resolved: committed by default, so the team and its agents share them, with private notes outside the repo for one person.
- [x] Should an ignored folder be left out of `find` too, or only out of `check`, the index and the hook? Resolved: `find` still searches it. Otherwise the only way to stop the reminders would also hide the docs.
- [x] Should `check` keep failing on a doc with no details, or only on broken ones? Resolved: keep failing, since CI is the only net for agents without hooks. The ignore file is the way out.
- [ ] Are the five doc types right, or are runbooks, meeting notes or others missing?
- [x] Should the skill be run by `/nd` commands, by plain requests, or both? Resolved: both. Plain requests start the main skill, each command is a typed-only skill such as `/notestradamus:find`, and `/notestradamus:init` offers an opt-in line so every document request uses it.
- [ ] Should `/notestradamus:init` also offer a pre-commit hook for `notestradamus check`?
- [ ] Should proposed aliases be added quietly, or shown for approval each time?
- [x] Which other agents need to read these docs (Cursor, Copilot, Codex)? That decides whether the pointer goes in CLAUDE.md, AGENTS.md or both. Resolved: both.
- [x] One skill installed per person across all repos, or a copy checked into each repo? Resolved: one install per person, as a Claude Code plugin.

<!-- notestradamus
title: Notestradamus phase one spec
type: plan
summary: What phase one of Notestradamus covers, from folder layout and doc details to aliases, search, checks and commands.
status: draft
aliases:
  - spec
  - design doc
  - phase 1
  - mvp scope
touches:
  - src/notestradamus/
  - skills/notestradamus/
related: []
-->
