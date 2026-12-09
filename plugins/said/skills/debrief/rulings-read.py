#!/usr/bin/env python3
"""Read a work's rulings list for debrief. Read-only: it never writes a list or any other file.

  rulings-read.py list <rulings.md>                      every ruling line by status, with its evidence
  rulings-read.py uncarried <rulings.md> <feature spec>  the pending lines whose id no spec line names yet

The list's line grammar lives here and nowhere else; the other readers of a rulings list load it from this file.
A line is `- WR-<10 digits>[-<n>] - <who>, <status>: <text>`, `<status>` one of pending, landed, rejected,
superseded, with an optional final ` [<path>, ...]` evidence bracket and, for `landed` / `superseded`, a
` -> <home or new id>` arrow; an entry-like line (`-`, spaces, `WR` in any case) that breaks the grammar is reported
as malformed. A spec line names an id when the id stands in it as a whole token (a longer id is another one).
Exit: 0 read (or no list: `warn: no rulings list`), 2 an unreadable or invalid list or spec.
"""
import os
import re
import sys

sys.dont_write_bytecode = True  # read-only: no bytecode cache beside the reader

DIGITS = "0123456789"
RULING_STATUSES = ("pending", "landed", "rejected", "superseded")


class ConfigError(Exception):
    pass


def shown(text, cap=80):
    """List-derived text as printed: printable ASCII only, capped (builder-authored input)."""
    return "".join(c if 0x20 <= ord(c) < 0x7f else "?" for c in str(text))[:cap]


def _read(path):
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            return fh.read()
    except OSError as e:
        raise ConfigError(f"cannot read {shown(path)}: {e.strerror or e}")


def ruling_id(tok):
    """True for `WR-<10 ASCII digits>` with an optional `-<digits>` suffix."""
    if not tok.startswith("WR-") or len(tok) < 13 or not all(c in DIGITS for c in tok[3:13]):
        return False
    rest = tok[13:]
    return rest == "" or (rest[:1] == "-" and len(rest) > 1 and all(c in DIGITS for c in rest[1:]))


def _evidence_path(item):
    """The path an evidence item names (backticks, a `:line` suffix and an `#anchor` dropped), else None."""
    item = item.strip()
    if item.startswith("`"):
        k = item.find("`", 1)
        if k <= 1:
            return None
        item = item[1:k]
    elif "`" in item:
        return None
    k = item.rfind(":")
    if k > 0 and all(part and all(c in DIGITS for c in part) for part in item[k + 1:].split("-", 1)):
        item = item[:k]
    item = item.split("#", 1)[0].strip()
    return item if item.strip("./") and not item.startswith("-") else None


def parse_ruling_line(line):
    """A rulings-list line -> dict(id, who, status, text, links, arrow); None for a non-entry line;
    "MALFORMED" for a line that starts like an entry but breaks the grammar (an entry-like line --
    `-`, spaces, then `WR` in any case -- that is not exactly `- WR-...`)."""
    if not line.startswith("- WR-"):
        return "MALFORMED" if line.startswith("-") and line[1:].lstrip(" \t")[:2].upper() == "WR" else None
    body = line[2:].rstrip()
    k = 0
    while k < len(body) and body[k] not in " \t":
        k += 1
    rid, rest = body[:k], body[k:]
    if not ruling_id(rid) or not rest.startswith(" - "):
        return "MALFORMED"
    rest = rest[3:]
    cut = None
    for st in RULING_STATUSES:
        j = rest.find(", " + st + ": ")
        if j > 0 and (cut is None or j < cut[0]):
            cut = (j, st)
    if cut is None:
        return "MALFORMED"
    who, status = rest[:cut[0]].strip(), cut[1]
    text = rest[cut[0] + len(status) + 4:]
    arrow = None
    if status in ("landed", "superseded"):
        j = text.rfind(" -> ")
        if j >= 0:
            arrow, text = text[j + 4:].strip(), text[:j]
        elif "->" in text or "=>" in text or "\u2192" in text:
            return "MALFORMED"
    links, t = [], text.rstrip()
    if t.endswith("]"):
        depth, j = 0, len(t) - 1
        while j >= 0:
            depth += {"]": 1, "[": -1}.get(t[j], 0)
            if depth == 0:
                break
            j -= 1
        inner = t[j + 1:-1] if j >= 0 else None
        if inner is None or "[" in inner or "]" in inner:
            return "MALFORMED"
        for item in inner.replace(";", ",").split(","):
            path = _evidence_path(item)
            if path is None:
                return "MALFORMED"
            links.append(path)
        t = t[:j].rstrip()
    if not who or not t.strip():
        return "MALFORMED"
    return {"id": rid, "who": who, "status": status, "text": t.strip(), "links": links, "arrow": arrow}


def load_rulings(paths):
    """([(list_path, line_no, entry)], {list_path: [malformed line numbers]}) for every list.
    A list is a file named `rulings.md` whose first bullet line is an entry."""
    if not paths:
        raise ConfigError("no rulings list given")
    entries, broken = [], {}
    for p in paths:
        if not os.path.isfile(p):
            raise ConfigError(f"rulings list not found: {shown(p)}")
        if os.path.basename(p) != "rulings.md":
            raise ConfigError(f"not a rulings list (the file is named rulings.md): {shown(p)}")
        first_bullet = True
        for n, raw in enumerate(_read(p).split("\n"), 1):
            line = raw[:-1] if raw.endswith("\r") else raw
            e = parse_ruling_line(line)
            if first_bullet and line.startswith("-"):
                if e is None:
                    raise ConfigError(f"not a rulings list (its first bullet is not a ruling line): {shown(p)}")
                first_bullet = False
            if e == "MALFORMED":
                broken.setdefault(p, []).append(n)
            elif e is not None:
                entries.append((p, n, e))
    return entries, broken


def _load(path):
    """(entries, malformed line numbers) for one list, or None when no list exists at the path."""
    try:
        os.lstat(path)
    except FileNotFoundError:
        return None
    except OSError as e:
        raise ConfigError(f"cannot read {shown(path, 200)}: {e.strerror or e}")
    if not os.path.isfile(path):
        raise ConfigError(f"not a file: {shown(path, 200)}")
    if not os.access(path, os.R_OK):
        raise ConfigError(f"cannot read {shown(path, 200)}")
    entries, broken = load_rulings([path])
    return [(n, e) for _, n, e in entries], broken.get(path, [])


def _row(n, e, word=None):
    row = f"{word or e['status']} {e['id']} line {n}: {shown(e['text'])}"
    if e["links"]:
        row += " | evidence: " + ", ".join(shown(p) for p in e["links"])
    if e["arrow"]:
        row += " | -> " + shown(e["arrow"])
    return row


def cmd_list(path):
    got = _load(path)
    if got is None:
        print(f"warn: no rulings list at {shown(path, 200)}")
        return 0
    entries, broken = got
    counts = {st: sum(1 for _, e in entries if e["status"] == st) for st in RULING_STATUSES}
    total = len(entries) + len(broken)
    print(f"rulings: {shown(path, 200)}, {total} lines: "
          + ", ".join(f"{counts[st]} {st}" for st in RULING_STATUSES) + f", {len(broken)} malformed")
    for n, e in entries:
        print(_row(n, e))
    for n in broken:
        print(f"malformed line {n}")
    return 0


def named_at(spec_lines, rid):
    """The 1-based number of the first spec line holding rid as a whole token, else None."""
    pat = re.compile(r"(?<![A-Za-z0-9_-])" + re.escape(rid) + r"(?![A-Za-z0-9_-])")
    return next((k for k, ln in enumerate(spec_lines, 1) if pat.search(ln)), None)


def cmd_uncarried(path, spec):
    if not os.path.isfile(spec):
        raise ConfigError(f"no feature spec at {shown(spec, 200)}")
    got = _load(path)
    if got is None:
        print(f"warn: no rulings list at {shown(path, 200)}")
        return 0
    entries, broken = got
    lines = _read(spec).split("\n")
    pending = [(n, e) for n, e in entries if e["status"] == "pending"]
    marks = [(n, e, named_at(lines, e["id"])) for n, e in pending]
    left = sum(1 for _, _, at in marks if at is None)
    print(f"uncarried: {left} of {len(pending)} pending lines, spec {shown(spec, 200)}")
    for n, e, at in marks:
        print(f"carried {e['id']} line {n}: spec line {at}" if at else _row(n, e, "uncarried"))
    for n in broken:
        print(f"malformed line {n}")
    return 0


def main(argv):
    if len(argv) == 2 and argv[0] == "list":
        form = lambda: cmd_list(argv[1])
    elif len(argv) == 3 and argv[0] == "uncarried":
        form = lambda: cmd_uncarried(argv[1], argv[2])
    else:
        print("usage: rulings-read.py list <rulings.md> | uncarried <rulings.md> <feature spec>")
        return 2
    try:
        return form()
    except ConfigError as e:
        print(f"error: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
