#!/usr/bin/env python3
"""earned-rules — count a lane's `## Earned rules` section (SAID contract).

Usage:
  earned-rules.py count <CLAUDE.md>
      Prints the rule count, then the citable ids, then any uncitable lines, then a `link-advisory:` line for each
      rule whose linked record is missing, malformed or absent (the grammar is parse_link's).
      Exit 0; exit 3 when the file has no `## Earned rules` heading; exit 2 on a config error.

Section definition (the contract):
  * the section starts at a line matching ^## Earned rules (leading-words match) and ends at the
    next ^## heading or EOF;
  * a rule is a line matching ^- (an indented sub-bullet does not count);
  * a rule's id is the first token matching R-[A-Z]+-[A-Z0-9-]+ on its line; a rule without one
    is counted but cannot be cited.
Example id shapes: R-PROJ-01, R-PROJ-FE-07.
"""
import argparse
import os
import re
import sys

HEADING = re.compile(r"^## Earned rules")
NEXT_HEADING = re.compile(r"^## ")
RULE_LINE = re.compile(r"^- ")
ID_TOKEN = re.compile(r"(?<![A-Za-z])R-[A-Z]+-[A-Z0-9-]+")  # a whole token: `ADR-...` never yields an id
# A rule line's linked record (the earned-rules contract): the record is the line's FINAL
# `->` / Unicode-right-arrow segment = exactly ONE path token, bare or backticked, lane-root-relative, an
# optional `#anchor` allowed and stripped, with NOTHING after it. This is a strict grammar, not a
# heuristic: a tail that does not match (trailing prose, a second arrow after the path, a pathless id,
# stray punctuation, a `?query`) is MALFORMED -- never silently "no link". The arrow is built with chr()
# so the source stays plain-ASCII (no glyph in the file) while matching the real glyph in a rule line.
_ARROW = chr(0x2192)
# The whole tail after the final arrow: a lone path token (optionally backticked), an optional #anchor, nothing else.
_TAIL_RE = re.compile(r"^`?(?P<path>[\w./@~-]+?)(?:#[\w./@~-]+)?`?$")


def parse_link(line):
    """Classify a rule line's linked record per the strict grammar. Returns (kind, token):
      'conforming' -- the tail is a lone path token; token is that path (lane-root-relative, #anchor stripped);
      'malformed'  -- an arrow is present but its final segment is not a lone path token (trailing prose, a
                      second arrow after the path, a pathless id, a ?query, stray punctuation);
      'no-link'    -- the line carries no arrow at all.
    Resolution is the caller's job; a pathless token (no `/` and no `.`) is not a path and reads MALFORMED."""
    a_ascii, a_glyph = line.rfind("->"), line.rfind(_ARROW)
    if a_ascii < 0 and a_glyph < 0:
        return ("no-link", None)
    tail = (line[a_glyph + len(_ARROW):] if a_glyph > a_ascii else line[a_ascii + 2:]).strip()
    m = _TAIL_RE.match(tail)
    if not m:
        return ("malformed", None)
    tok = m.group("path")
    if "/" not in tok and "." not in tok:  # a bare record id (no path separator, no extension) is not a path token
        return ("malformed", None)
    return ("conforming", tok)


def read_section(path):
    """Return (count, citable_ids, uncitable_lines) or None when the heading is absent."""
    try:
        lines = open(path, encoding="utf-8").read().splitlines()
    except OSError as e:
        print(f"config error: cannot read {path}: {e}", file=sys.stderr)
        sys.exit(2)
    start = next((i for i, l in enumerate(lines) if HEADING.match(l)), None)
    if start is None:
        return None
    body = []
    for l in lines[start + 1:]:
        if NEXT_HEADING.match(l):
            break
        body.append(l)
    rules = [l for l in body if RULE_LINE.match(l)]
    ids, uncitable = [], []
    for l in rules:
        m = ID_TOKEN.search(l)
        (ids if m else uncitable).append(m.group(0) if m else l.strip())
    return len(rules), ids, uncitable


def rule_links(path):
    """id -> (kind, token) per parse_link, for each CITABLE rule line only. Uncitable rule lines (no id)
    are never cited, so they are skipped. Resolution is the caller's job (relative to the --claude-md's
    directory, symlink-following)."""
    try:
        lines = open(path, encoding="utf-8").read().splitlines()
    except OSError:
        return {}
    start = next((i for i, l in enumerate(lines) if HEADING.match(l)), None)
    if start is None:
        return {}
    out = {}
    for l in lines[start + 1:]:
        if NEXT_HEADING.match(l):
            break
        if not RULE_LINE.match(l):
            continue
        m = ID_TOKEN.search(l)
        if not m:
            continue
        out[m.group(0)] = parse_link(l)
    return out


def link_resolves(base_dir, link):
    """A cited link 'resolves' when it opens as a regular FILE from the lane root (relative to the
    --claude-md's directory) by ANY path form -- a `..` cross-lane link and a symlinked dir alike, both
    following symlinks. Resolution is by REACHABILITY, not spelling: cross-lane `..` record links are the
    established pattern across the workspace's lanes, and the accepted gitignored docs/ -> sibling symlink
    is equally non-portable, so singling out `..` was a false distinction. Rejections: an absolute link
    (os.path.join would discard the base, and a lane record is lane-relative); a directory (isfile, not
    exists -- a directory is not a record)."""
    if not link or os.path.isabs(link):
        return False
    return os.path.isfile(os.path.join(base_dir, link))


def cmd_count(args):
    sec = read_section(args.claude_md)
    if sec is None:
        print(f"no `## Earned rules` section in {args.claude_md} — add one (a `- ` line per rule, an R-* id, a link to its ADR), then re-run")
        return 3
    n, ids, unc = sec
    print(n)
    print("ids: " + (" ".join(ids) if ids else "(none)"))
    for u in unc:
        print(f"uncitable: {u}")
    # Advisory whole-block link-health -- non-gating (count is an echo, never a verdict). This is where an
    # UNCITED dangling/no-link rule surfaces, without blocking any close.
    links = rule_links(args.claude_md)
    base = os.path.dirname(os.path.abspath(args.claude_md))
    for rid, (kind, tok) in links.items():
        if kind == "conforming" and not link_resolves(base, tok):
            print(f"link-advisory: {rid} -> {tok} (missing)")
        elif kind == "malformed":
            print(f"link-advisory: {rid} (malformed link: the final arrow segment is not a lone path token)")
        elif kind == "no-link":
            print(f"link-advisory: {rid} (no linked record)")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="earned-rules.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("count"); c.add_argument("claude_md"); c.set_defaults(fn=cmd_count)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
