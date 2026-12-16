#!/usr/bin/env python3
"""said_todo.py - said's own rules over the todo_md package (stdlib, no regular expressions).

The todo_md package beside this file reads the format; this module holds what said adds to it and the package does
not: the middle-dot checks of a backlog and of a todo file, a middle-dot bullet of a todo file read as a note, the
former frontmatter keys and format value, the section kind `lane` (a registry lane token) and said's wording of two
messages, the entry fields `feature_path`, `stage` and `trail`, the `todo-<lane token>:<hash>` key of a todo line,
the `**Priority:**` head helpers and a few word tests.

`read_backlog(lines, ctx)` and `read_lane(lines, ctx)` read one file through `todo_md.read` and return what said's
callers read: (targets, format value, its line, sections, entries) and (format value, its line, sections, entries).
The context gives `add(line, code, message, severity)` where findings go, `lanes` (the registry tokens, a backlog's
known sections) and `token` (a todo file's lane); `exists(target)` (does a relative link target exist) and
`path(target)` (its full path) when it has them. A read never raises on text.
"""
import todo_md
from todo_md import FORMAT, PRIORITY_LETTERS, PRIORITY_WORDS, box_of, clean, is_id, stable_key
from todo_md import reader as _reader

FORMER_FORMATS = ("said-backlog/2",)  # a rejected version key: never read beside the current one
FORMER_KEYS = ("owner", "owners")  # frontmatter keys the grammar rejects: the top level is a section
MIDDOT = "\u00b7"
END_CODES = ("format-missing", "format-unknown", "format-former", "frontmatter-unclosed", "fence-unclosed", "comment-unclosed")
INF = float("inf")


# ---------------------------------------------------------------- word tests and the `**Priority:**` head

def feature_search(text):
    """The first `PREFIX-NN` as a whole word in `text`, else ''."""
    i = 0
    while i < len(text):
        if "A" <= text[i] <= "Z" and (i == 0 or not _reader._word_char(text[i - 1])):
            j = i
            while j < len(text) and "A" <= text[j] <= "Z":
                j += 1
            if text[j:j + 1] == "-":
                k = j + 1
                while k < len(text) and text[k].isdecimal():
                    k += 1
                if k > j + 1 and (k == len(text) or not _reader._word_char(text[k])):
                    return text[i:k]
            i = j
        else:
            i += 1
    return ""


def is_slug(s):
    parts = s.split("-")
    return all(p and all(c.isascii() and (c.islower() or c.isdigit()) for c in p) for p in parts)


def is_day(s):
    return (len(s) == 10 and s[:2] == "20" and s[4] == "-" and s[7] == "-"
            and all(c in "0123456789" for c in s[:4] + s[5:7] + s[8:]))


def bold_line(s, label):
    """The text after a leading `**<label>:**` of the stripped line `s`, left-stripped, else None."""
    head = "**%s:**" % label
    return s[len(head):].lstrip() if s.startswith(head) else None


def priority_head_parts(s):
    """(the priority word, the trailing id or '') of a `**Priority:**` head line `s`, else None. The word is a bare
    letter A, B or C, High, Medium or Low (any case), or the inside of `[#X]` (any word, so a wrong letter can be
    reported); '' for a bare label. An optional last word `@<13 digits>` is the id."""
    rest = bold_line(s, "Priority")
    if rest is None:
        return None
    words = rest.split()
    ident = words.pop() if words and is_id(words[-1]) else ""
    if not words:
        return "", ident
    if len(words) > 1:
        return None
    w = words[0]
    if _reader.token_end(w, 0) == len(w):
        return w[2:-1], ident
    return (w, ident) if w.upper() in PRIORITY_LETTERS or w.lower() in PRIORITY_WORDS else None


def priority_head(s):
    """None when `s` is no `**Priority:**` line; else its priority word ('' for a bare label)."""
    parts = priority_head_parts(s)
    return None if parts is None else parts[0]


# ---------------------------------------------------------------- the read

class _Blocks(object):
    """The lines no line check looks at (front matter, fences, comments of a todo file) and the front matter block;
    the package's own block parser, run only for a file that holds a middle dot or a former key."""

    def __init__(self, lines, todo):
        self.skip, self.front, self.para_of = set(), None, {}
        for b, _ in _reader._events(todo_md.blocks.parse([_reader._strip_tabs(ln) for ln in lines]).children):
            if b.kind == "front":
                self.front = b
                self.skip.update(n for n, _r in b.lines)
            elif b.kind == "fence":
                self.skip.update(n for n, _r in b.lines)
                self.skip.add(b.open[0])
            elif todo and b.kind == "html" and b.end == "-->":
                self.skip.update(n for n, _r in b.lines)
            if b.kind in ("para", "setext", "code", "html") and b.lines:
                self.para_of.update((n, b.lines[0][0]) for n, _r in b.lines)


def _needs_blocks(lines):
    return any(MIDDOT in ln or ln.partition(":")[0].strip().lower() in FORMER_KEYS for ln in lines)


def _order(f, front_close, third):
    """(trigger line, phase, line) of a package finding: the place a top-to-bottom read meets it."""
    if f["code"] == "sub-bullets-over-two" and f["line"] in third:
        return third[f["line"]], 1, f["line"]
    if f["code"] in END_CODES:
        return INF, 2, f["line"]
    if f["code"] == "target-kind-unknown":
        return front_close, 1, f["line"]
    return f["line"], 0 if f["code"] == "tab-indent" else 1, f["line"]


def _third_plain(entries):
    """Entry line -> the line of its third plain depth-0 sub-bullet, where the read meets `sub-bullets-over-two`."""
    out = {}
    for e in entries:
        plain = [b["line"] for b in e.get("sub_bullets", ()) if b.get("depth") == 0 and _reader.plain_count([b["text"]])]
        if len(plain) > 2:
            out[e["line"]] = plain[2]
    return out


def _merge(found, extra, front_close, third):
    """The package's findings with said's own (each with its (trigger, phase, line)) placed where said's read meets them."""
    out, extra = [], sorted(extra, key=lambda x: x[0])
    i = 0
    for f in found:
        key = _order(f, front_close, third)
        while i < len(extra) and extra[i][0] <= key:
            out.append(extra[i][1])
            i += 1
        out.append(f)
    out.extend(x[1] for x in extra[i:])
    return out


def _front_extra(blk):
    """The former-key findings of a closed front matter block, met at its closing line."""
    if blk is None or blk.front is None or not blk.front.closed:
        return [], 0
    close = blk.front.lines[-1][0]
    out = []
    for n, raw in blk.front.lines[1:-1]:
        if not raw.strip() or raw.lstrip().startswith("#") or raw.startswith((" ", "\t")):
            continue
        if raw.partition(":")[0].strip().lower() in FORMER_KEYS:
            out.append(((close, 1, n), {"line": n, "code": "former-key", "severity": "error",
                                        "message": "this key names the top level by a former word; the top level is a section: a lane token or a name under `targets:`"}))
    return out, close


def _said_findings(res, extra, close, sections):
    """Said's wording: a former format value, a registry lane token, the backlog's done tick."""
    titles = {s["line"]: s["title"] for s in sections}
    for f in res["findings"]:
        if f["code"] == "format-unknown" and res["format"] in FORMER_FORMATS:
            f["code"] = "format-former"
            f["message"] = clean("the format `%s` is a former version; write `format: %s`" % (clean(res["format"], 40), FORMAT), 200)
        elif f["code"] == "section-undeclared" and f["line"] in titles:
            f["message"] = clean("the section `%s` is neither a registry lane token nor declared under `targets:`" % titles[f["line"]], 200)
        elif f["code"] == "state-lowercase" and res["profile"] == "backlog":
            f["message"] = "the done state is `[X]`; lowercase `[x]` read as done (write `[X]`, or tick it with `/said:backlog done`)"
    return _merge(res["findings"], extra, close, _third_plain(res["entries"]))


def _links(entries, ctx):
    """Each link gets its full path, as said's callers read it; a backlog entry the path of its feature link."""
    path = getattr(ctx, "path", None)
    for e in entries:
        for lk in e["links"]:
            if path is not None and lk["href"] and not todo_md.starts_with_scheme(lk["href"]) and lk["href"].split("#", 1)[0]:
                lk["path"] = path(lk["href"].split("#", 1)[0])


def _flush(findings, ctx):
    for f in findings:
        ctx.add(f["line"], f["code"], f["message"], f["severity"])


def read_backlog(lines, ctx):
    """(targets, format value, its line, sections, entries) of a backlog file's lines; findings go to `ctx.add`."""
    lines = [ln.rstrip("\r") for ln in lines]
    res = todo_md.read(lines, "backlog", sections=getattr(ctx, "lanes", ()), exists=getattr(ctx, "exists", None))
    blk = _Blocks(lines, False) if _needs_blocks(lines) else None
    extra, close = _front_extra(blk)
    for i, ln in enumerate(lines, 1):
        if blk is not None and MIDDOT in ln and i not in blk.skip:
            extra.append(((i, 0, i), {"line": i, "code": "middle-dot", "severity": "error",
                                      "message": "the middle-dot separator is banned; use `, `, ` / ` or ` - `"}))
    for s in res["sections"]:
        if s["kind"] == "known":
            s["kind"] = "lane"
    _links(res["entries"], ctx)
    entries = []
    for e in res["entries"]:
        out = {}
        for k, v in e.items():
            if k in ("raw", "item_id") and "stage" not in out:
                out["stage"], out["trail"] = "", []
            out[k] = v
            if k == "feature":
                fl = [lk for lk in e["links"] if lk["kind"] == "feature" and lk["id"]]
                out["feature_path"] = fl[-1].get("path", "") if fl else ""
        if "stage" not in out:
            out["stage"], out["trail"] = "", []
        entries.append(out)
    by_key = {id(e): n for e, n in zip(res["entries"], entries)}
    for s in res["sections"]:
        for box in [s] + s["topics"] + [st for t in s["topics"] for st in t["subtopics"]]:
            box["entries"] = [by_key.get(id(e), e) for e in box["entries"]]
    _flush(_said_findings(res, extra, close, res["sections"]), ctx)
    return res["targets"], res["format"], res["format_line"], res["sections"], entries


def _todo_events(res, said_notes):
    """(line, kind, payload) in line order: the headings, the boxes, the notes of a todo file."""
    ev = []
    for s in res["sections"]:
        ev.append((s["line"], "head", None))
        ev.extend((ss["line"], "head", None) for ss in s["subsections"])
    for e in res["entries"]:
        ev.append((e["line"], "box", e))
        ev.extend((b["line"], "note", b) for b in e["sub_bullets"] if b["line"] not in said_notes)
    return sorted(ev, key=lambda x: x[0])


def _host_at(res, n, said_notes):
    """The box said's walk holds open at line `n` (its stack top), or None."""
    stack = []
    for line, kind, item in _todo_events(res, said_notes):
        if line >= n:
            break
        if kind == "head":
            stack = []
        elif kind == "box":
            while stack and stack[-1][0] >= item["indent"]:
                stack.pop()
            stack.append((item["indent"], item))
        else:
            ind = _reader.lead_len(_reader._strip_tabs(item["raw"]))
            while len(stack) > 1 and stack[-1][0] >= ind:
                stack.pop()
    return stack[-1][1] if stack else None


def read_lane(lines, ctx):
    """(format value, its line, sections, entries) of a todo file's lines; findings go to `ctx.add`."""
    lines = [ln.rstrip("\r") for ln in lines]
    res = todo_md.read(lines, "todo", exists=getattr(ctx, "exists", None))
    blk = _Blocks(lines, True) if _needs_blocks(lines) else None
    extra, close = _front_extra(blk)
    notes = set()
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if blk is not None and i not in blk.skip and MIDDOT in ln and s.startswith(MIDDOT):
            extra.append(((i, 0, i), {"line": i, "code": "middle-dot-bullet", "severity": "error",
                                      "message": "a sub-bullet drawn with a middle dot; use `- `"}))
            host = _host_at(res, i, notes)
            if host is not None:
                notes.add(i)
                sb = {"line": i, "kind": "note", "text": clean(s[1:].strip()), "links": [], "raw": ln}
                at = len([b for b in host["sub_bullets"] if b["line"] < i])
                host["sub_bullets"].insert(at, sb)
    found = []
    for f in res["findings"]:
        if f["code"] == "stray-line" and f["line"] in notes:
            para = blk.para_of.get(f["line"], f["line"])  # said's walk reports the paragraph at its next line that is no note
            nxt = f["line"] + 1
            while nxt in notes and blk.para_of.get(nxt) == para:
                nxt += 1
            if blk.para_of.get(nxt) == para and nxt not in notes:
                found.append(dict(f, line=nxt))
            continue
        found.append(f)
    res["findings"] = found
    token = getattr(ctx, "token", "lane")
    keys = {}
    for e in res["entries"]:
        new = stable_key("todo-" + token, box_of(e["raw"])[2])
        keys[e["key"]] = new
        e["key"] = new
    for e in res["entries"]:
        if e["parent"]:
            e["parent"] = keys.get(e["parent"], e["parent"])
    _links(res["entries"], ctx)
    _flush(_said_findings(res, extra, close, res["sections"]), ctx)
    return res["format"], res["format_line"], res["sections"], res["entries"]
