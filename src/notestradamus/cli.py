"""Command line entry point: ``notestradamus init``, ``where``, ``index``, ``check`` and ``find``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .changed import changed_since, line
from .check import check
from .docs import load
from .find import describe, find, load_glossary
from .hooks import run
from .index import is_current, listed, rebuild, render
from .location import resolve, show, toplevel
from .scaffold import private_folder, scaffold, set_private


def _args(argv):
    parser = argparse.ArgumentParser(prog="notestradamus", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--repo", type=Path, default=Path("."), help="repo root (default: current folder)")
    parser.add_argument("--docs", default=None,
                        help="docs folder, relative to the repo root (default: the notestradamus.docs git setting, else docs)")
    sub = parser.add_subparsers(dest="command", required=True)
    ini = sub.add_parser("init", help="set up the docs folder: INDEX.md, GLOSSARY.md and _templates/")
    ini.add_argument("--private", metavar="FOLDER",
                     help="keep private notes in FOLDER, outside the repo, saved in this clone's git settings")
    ini.add_argument("--front-matter", action=argparse.BooleanOptionalAction,
                     help="write templates with YAML front matter at the top, for tools that read it, such as Obsidian;"
                          " --no-front-matter goes back to the hidden block at the end")
    sub.add_parser("where", help="print the docs folder in use and where that choice came from")
    idx = sub.add_parser("index", help="rebuild docs/INDEX.md from each doc's details")
    idx.add_argument("--check", action="store_true", help="exit 1 if INDEX.md is out of date, without writing")
    chk = sub.add_parser("check", help="list docs that are malformed or point at code that's gone")
    chk.add_argument("--json", action="store_true", help="print findings as JSON")
    fnd = sub.add_parser("find", help="list the docs that best match a question")
    fnd.add_argument("words", nargs="+", help="the question or search words")
    fnd.add_argument("--json", action="store_true", help="print results as JSON")
    fnd.add_argument("--limit", type=_positive, default=5, help="how many docs to show (default: 5)")
    fnd.add_argument("--all", action="store_true", help="include archived docs")
    return parser.parse_args(argv)



def _positive(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{value!r} is not a whole number") from None
    if number < 1:
        raise argparse.ArgumentTypeError(f"{number} is too small; it must be at least 1")
    return number


def _find(args, docs, docs_dir, repo) -> int:
    query = " ".join(args.words)
    results = find(docs, query, load_glossary(docs_dir / "GLOSSARY.md"), include_archived=args.all)[: args.limit]
    counts = [changed_since(repo, r.doc, docs_dir) for r in results]
    if args.json:
        print(json.dumps([{
            "doc": show(docs_dir / r.doc.path, repo),
            "title": r.doc.title,
            "valid": r.doc.valid,
            "status": r.doc.meta.get("status") if r.doc.valid else None,
            "score": r.score,
            "matches": [{"term": h.term.text, "field": h.field, "via": h.term.via} for h in r.hits],
            **({} if count is None else {"changed_since": count}),
        } for r, count in zip(results, counts)], indent=2))
    elif not results:
        print(f"no docs match '{query}'", file=sys.stderr)
    for r, count in [] if args.json else zip(results, counts):
        status = r.doc.meta.get("status") if r.doc.valid else "no valid details"
        warning = " — outdated, don't rely on it" if status == "outdated" else ""
        print(f"{show(docs_dir / r.doc.path, repo)}: {r.doc.title} ({status}, score {r.score:g}){warning}")
        print("  " + "; ".join(describe(h) for h in r.hits))
        if line(count):
            print("  " + line(count))
    return 0 if results else 1


def _init(args, repo) -> int:
    if args.private and args.docs:
        print("use --docs or --private, not both", file=sys.stderr)
        return 2
    try:
        if args.private:
            folder = private_folder(repo, args.private)
            entries = scaffold(folder, args.front_matter)
            set_private(repo, str(folder))  # saved only once the folder is set up
        else:
            entries = scaffold(resolve(repo, args.docs).path, args.front_matter)
    except (ValueError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 2
    for path, state in entries:
        print(f"{state} {show(path, repo)}")
    return 0


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["hook"]:  # run by Claude Code's hooks: always exit 0, print only the reply
        # Read bytes, so the payload is decoded as UTF-8 whatever the locale, as on Windows.
        reply = run(argv[1] if len(argv) > 1 else "", getattr(sys.stdin, "buffer", sys.stdin))
        if reply:
            print(reply)
        return 0
    args = _args(argv)
    repo = toplevel(args.repo.resolve())
    if args.command == "init":
        return _init(args, repo)
    location = resolve(repo, args.docs)
    docs_dir = location.path
    origin = "default" if location.source == "default" else f"from {location.source}"
    if args.command == "where":
        missing = "" if docs_dir.is_dir() else " — missing: run nd init"
        print(f"{show(docs_dir, repo)} ({origin}){missing}")
        return 0 if docs_dir.is_dir() else 1
    if not docs_dir.is_dir():
        print(f"no docs folder at {show(docs_dir, repo)} ({origin}); run nd init", file=sys.stderr)
        return 2
    docs = load(docs_dir)

    if args.command == "index":
        index_path = docs_dir / "INDEX.md"
        if args.check:
            old = index_path.read_text(encoding="utf-8") if index_path.exists() else ""
            if not is_current(old, render(docs)):
                print("INDEX.md is out of date; run `notestradamus index`", file=sys.stderr)
                return 1
            print("INDEX.md is up to date")
            return 0
        _, docs = rebuild(docs_dir, docs)
        print(f"wrote {show(index_path, repo)} with {len(listed(docs))} docs")
        return 0

    if args.command == "find":
        return _find(args, docs, docs_dir, repo)

    findings = check(repo, docs)
    if args.json:
        print(json.dumps([{"doc": show(docs_dir / f.doc, repo), "reason": f.reason} for f in findings], indent=2))
    elif findings:
        for f in findings:
            print(f"{show(docs_dir / f.doc, repo)}: {f.reason}")
    else:
        print(f"all {sum(1 for d in docs if not d.ignored)} docs are valid")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
