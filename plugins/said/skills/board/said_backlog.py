#!/usr/bin/env python3
"""said_backlog.py - the backlog and todo reader beside the analyzer (stdlib only).

Reads two things by their own grammars and reports them as text or `--json`:

* the backlog, one fixed file `<docs-root>backlog.md` at the given root, plus its record folders
  `<docs-root>backlog/<YYMMDD>-<kind>-<slug>/idea.md`;
* each registry lane's todo list, `<lane root>/<docs-root>todo.md` (no argument names either file).

The backlog grammar (stated in the file's own frontmatter): the top level is a section, an H1
`# <title>` over an `=` rule, named by a registry lane token or by a target the frontmatter declares under
`targets:`; below it two topic levels, `##` then `###`; an entry is one line `- [<state>] [YYYY-MM-DD] <text>`
at column 0, state ` ` open, `+` in progress, `X` done; a priority token `[#A]`, `[#B]` or `[#C]` (or
`[#High]`, `[#Medium]`, `[#Low]`, the same values) follows the stamp; `#word` tokens in the text are tags;
sub-items are `- ` lines two spaces deeper, nested further by indent, at most two at the first depth (`after:`, `wait:`
and `done:` notes not counted), one of them the record link `[<slug>](backlog/<slug>/idea.md)` or, once promoted, the feature link
`[<FEAT-NN>](<path to the feature spec>)`. The entry stages are Entry, Record, Promoted.

The todo grammar (stated in the file's header comment): `# <section>` over an `=` rule, an optional
`## <sub-section>` over a `-` rule, checkbox entries at column 0 with nested boxes under them, and
sub-bullets `- in ...`, `- adr: ...`, `- ref: ...`.

A line that breaks its grammar is a finding (file, line, code, message), never a crash; every text
field is stripped of control characters and capped, so the page, `--cli` and `--json` carry the same
bounded plain text. Roots are made absolute before anything derives from them.
"""
import argparse
from collections import Counter
import contextlib
import datetime
import errno
import functools
import glob
import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata

try:
    import fcntl
except ImportError:  # no flock here: one process at a time only
    fcntl = None

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import said_status  # noqa: E402  the registry and lane-block readers live in the analyzer
import todo_md  # noqa: E402  the format's reader (the package copy); every read and every edited span comes from it
import said_todo  # noqa: E402  said's own rules over the package
from todo_md import (  # noqa: E402,F401
    FORMAT, PRIORITY_LETTERS, STATES, bracket_words, clean, norm_priority, stable_key, stamp_date, take_tags)
from todo_md.blocks import fence_closes, fence_open, is_thematic, parse_atx, scan_list_marker  # noqa: E402
from todo_md.reader import BIDI, FORMER_STAGES, TEXT_CAP, bracket_spans  # noqa: E402,F401
from said_todo import FORMER_FORMATS, FORMER_KEYS, MIDDOT  # noqa: E402,F401

PRIORITY_WORDS = said_status.PRIORITY_WORDS
STAGES = ("Entry", "Record", "Promoted")
NAMES_FEATURE = LISTED, MOVED_OUT = ("listed in [", "moved out of [")  # how the note of an open entry opens that names a feature
RECORD_KINDS = ("idea", "handover", "bugfix")  # the kinds a reader knows
NEW_KINDS = ("idea", "bugfix")  # the kinds a write may make
HTML_TAGS = ("br", "hr", "b", "i", "u", "em", "strong", "code", "kbd", "sub", "sup", "details", "summary", "p", "div", "span", "img", "a",
             "table", "thead", "tbody", "tr", "td", "th", "ul", "ol", "li")
DOC_PARTS = ("need", "findings", "proposal", "sources")  # what the caller gives of an idea document
TEMPLATE = """# <title>

**Date:** <day>
**Status:** <state>
**Trigger:** <who raised it>
**Scope of this doc:** <what it covers>
**Backlog entry:** <entry>

---

## 1. The item

## 2. What and why

## 3. Proposal

## 4. Feature

## 5. References

## Resolution
""".split("\n")  # for a workspace with no backlog/template-idea.md


class Refused(Exception):
    """A write that must not happen; the message says why. Nothing was written."""


class Stands(Exception):
    """A write that failed and could not be taken back whole; the message names what is still on disk."""


# ---------------------------------------------------------------- one step on the disk
#
# A writer runs inside a step. What it writes, makes or moves is held in memory, and the reads below see it there; the
# disk is touched only once every check has passed. Each file is then compared with what was read, and a part that
# fails takes back the parts before it.

DIR = object()  # a folder held by a step
LOCK_WAIT = 10  # seconds a write waits for the one before it
_LOCAL = threading.local()
_THREADS = threading.Lock()


def _step():
    return getattr(_LOCAL, "step", None)


def _own_place(path):
    """The physical path of `path` itself: its folder resolved, a link in the last place left as it is."""
    head, name = os.path.split(os.path.abspath(path))
    return os.path.join(os.path.realpath(head), name)


def _under(path, top):
    return path == top or path.startswith(top.rstrip(os.sep) + os.sep)


def _on_disk(path):
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except FileNotFoundError:
        return None


def _put(path, data, new, mode=None):
    """Write `data` at `path` through a temp file beside it: a new file is never put over another, an old one keeps its mode."""
    if not new:
        mode = os.stat(path).st_mode & 0o7777
    tmp = os.path.join(os.path.dirname(path), ".writing-%d-%d" % (os.getpid(), time.time_ns()))
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        if mode is not None:
            os.chmod(tmp, mode)
        if new and os.path.lexists(path):
            raise Refused("%s was made by someone else meanwhile" % os.path.basename(path))
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


class _Step(object):
    def __init__(self):
        self.read = {}   # physical path -> its bytes when first read
        self.held = {}   # path -> bytes, DIR, or None for one taken away
        self.moves = []  # (from, to), in order
        self.todo = []   # what to do on disk: ["write", path, bytes, bytes before or None], ["mkdir", path], ["move", from, to]

    def look(self, path):
        """What stands at `path` for this step: (what it holds, None), or (None, the path on disk to ask)."""
        path = os.path.realpath(path)
        if path in self.held:
            return self.held[path], None
        for src, dst in reversed(self.moves):
            if _under(path, dst):
                path = src + path[len(dst):]
            elif _under(path, src):
                return None, None
        return None, path

    def bytes(self, path):
        held, disk = self.look(path)
        if disk is not None:
            if disk not in self.read:
                with open(disk, "rb") as fh:
                    self.read[disk] = fh.read()
            return self.read[disk]
        if held is None or held is DIR:
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), path)
        return held

    def write(self, path, data):
        path = os.path.realpath(path)
        held, disk = self.look(path)
        if disk is not None and os.path.lexists(disk):
            if not os.access(disk, os.W_OK):
                raise Refused("%s is read-only; a write never replaces a file it may not write" % os.path.basename(path))
            before = self.bytes(path)
        else:
            before = held
        for i in range(len(self.todo) - 1, -1, -1):  # a second write of a file replaces the first, unless a move stands between
            t = self.todo[i]
            if t[0] == "move" and (_under(path, t[1]) or _under(path, t[2])):
                break
            if t[0] == "write" and t[1] == path:
                before = t[3]
                del self.todo[i]
                break
        self.held[path] = data
        self.todo.append(["write", path, data, before])

    def makedirs(self, path):
        new, probe = [], os.path.realpath(path)
        while not _lexists(probe):
            new.append(probe)
            probe = os.path.dirname(probe)
        for d in reversed(new):
            self.held[d] = DIR
            self.todo.append(["mkdir", d])

    def remove(self, path):
        path = os.path.realpath(path)
        self.todo.append(["remove", path, self.bytes(path)])
        self.held[path] = None

    def rmdir(self, path):
        path = os.path.realpath(path)
        self.todo.append(["rmdir", path])
        self.held[path] = None

    def move(self, src, dst):
        src, dst = _own_place(src), _own_place(dst)
        self.held = {(dst + p[len(src):] if _under(p, src) else p): v for p, v in self.held.items()}
        self.moves.append((src, dst))
        self.todo.append(["move", src, dst])

    def commit(self, root):
        """Do it all on disk, or nothing: a part that fails takes back the parts before it."""
        for t in self.todo:
            if t[0] == "write" and t[3] is not None and os.path.exists(t[1]):
                self._same(t[1], t[3], root)
        back = []
        try:
            for t in self.todo:
                self._do(t, back, root)
        except BaseException as e:
            left = []
            for what, undo in reversed(back):
                try:
                    undo()
                except (OSError, Refused):
                    left.append(what)
            if left:
                raise Stands("the write failed (%s) and could not be taken back whole; still on disk: %s"
                             % (clean(str(e) or type(e).__name__, 120), ", ".join(left)))
            raise

    @staticmethod
    def _same(path, data, root):
        if _on_disk(path) != data:
            raise Refused("stale: %s changed since it was read; nothing was written" % rel(path, root))

    def _do(self, t, back, root):
        name = rel(t[-1] if t[0] == "move" else t[1], root)
        if t[0] == "mkdir":
            os.mkdir(t[1])
            back.append(("the folder " + name, lambda: os.rmdir(t[1])))
        elif t[0] == "move":
            if os.path.lexists(t[2]):
                raise Refused("the destination %s exists" % name)
            os.rename(t[1], t[2])
            back.append(("%s (from %s)" % (name, rel(t[1], root)), lambda: os.rename(t[2], t[1])))
        elif t[0] == "remove":
            self._same(t[1], t[2], root)
            mode = os.stat(t[1]).st_mode & 0o7777
            os.unlink(t[1])
            back.append(("%s, removed" % name, lambda: _put(t[1], t[2], True, mode)))
        elif t[0] == "rmdir":
            mode = os.stat(t[1]).st_mode & 0o7777
            os.rmdir(t[1])

            def again():
                os.mkdir(t[1])
                os.chmod(t[1], mode)
            back.append(("the folder %s, removed" % name, again))
        else:
            _, path, data, before = t
            self._same(path, before, root)
            _put(path, data, before is None)

            def undo():
                self._same(path, data, root)  # a change made on top of ours is not lost
                if before is None:
                    os.unlink(path)
                else:
                    _put(path, before, False)
            back.append((name, undo))


def _bytes(path):
    step = _step()
    if step:
        return step.bytes(path)
    with open(path, "rb") as fh:
        return fh.read()


def _asks(on_disk):
    def ask(path):
        step = _step()
        if step:
            if on_disk is os.path.lexists and os.path.islink(path) and _own_place(path) not in step.held:
                return True  # a link stands there, wherever it points
            held, path = step.look(path)
            if path is None:
                return held is DIR if on_disk is os.path.isdir else held is not None and (on_disk is not os.path.isfile or held is not DIR)
        return on_disk(path)
    return ask


_isfile, _isdir, _exists, _lexists = (_asks(f) for f in (os.path.isfile, os.path.isdir, os.path.exists, os.path.lexists))


def _listdir(path):
    step = _step()
    if not step:
        return os.listdir(path)
    top = os.path.realpath(path)
    held, disk = step.look(top)
    if disk is None and held is not DIR:
        raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), path)
    names = set(os.listdir(disk)) if disk else set()
    names |= {os.path.basename(p) for p in list(step.held) + [dst for _, dst in step.moves] if os.path.dirname(p) == top}
    return [n for n in names if _lexists(os.path.join(top, n))]


@contextlib.contextmanager
def _lock(folder):
    """One write at a time on a workspace, over every process: its folder itself is locked, so no file is left
    behind, and the system frees it when the process ends in any way."""
    if fcntl is None:
        with _THREADS:
            yield
        return
    fd = os.open(folder, os.O_RDONLY)
    try:
        end = time.monotonic() + LOCK_WAIT
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() > end:
                    raise Refused("another write on this workspace is still running; run the same command again")
                time.sleep(0.02)
        yield
    finally:
        os.close(fd)


def _writer(extra=0):
    """A writer `fn(root, ...)` that returns (ok, message) and `extra` more: run in one locked step, a refusal turned into
    (False, "refused: ...") and None for the rest. Called inside another writer's step it only adds to that step."""
    def deco(fn):
        @functools.wraps(fn)
        def run(root, *a, **kw):
            if _step():
                return fn(root, *a, **kw)
            none = (None,) * extra
            try:
                root = os.path.realpath(os.path.abspath(_text(root, "the root", 1000)))
                with _lock(_store_folders(root)[-1]):  # the topmost root of the repo: a backlog below it takes the same lock
                    _LOCAL.step = step = _Step()
                    try:
                        out = fn(root, *a, **kw)
                        if not kw.get("plan"):
                            step.commit(root)
                        return out
                    finally:
                        _LOCAL.step = None
            except Refused as e:
                return (False, "refused: %s" % e) + none
            except Stands as e:
                return (False, str(e)) + none
            except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError) as e:
                return (False, "refused: %s" % clean("%s: %s" % (type(e).__name__, e), 200)) + none
        return run
    return deco


def read_lines(path):
    return _bytes(path).decode("utf-8-sig", "replace").replace("\r\n", "\n").replace("\r", "\n").split("\n")


def rel(path, root):
    try:
        return os.path.relpath(path, root)
    except ValueError:
        return path


class Findings(object):
    def __init__(self):
        self.items = []

    def add(self, path, line, code, message, severity="error"):
        self.items.append({"file": clean(path, 300), "line": line, "code": code, "message": clean(message, 200), "severity": severity})


# ---------------------------------------------------------------- lane roots

def docs_root_of(root):
    """The lane's `SAID.docs-root:` from its own `## Lane` block; `docs/` when the block says nothing."""
    try:
        with open(os.path.join(root, "CLAUDE.md"), encoding="utf-8-sig", errors="replace") as fh:
            block = said_status.lane_block_lines(fh.read())
    except (OSError, ValueError):
        block = None
    value = said_status._block_key(block, "docs-root") if block else None
    value = (value or "docs/").rstrip("/") + "/"
    if value.startswith(("/", "~")) or ".." in value.split("/"):
        return "docs/"
    return value


def lane_rows(root):
    """[(token, absolute lane root)]: the registry rows of `<root>/CLAUDE.md`, else the root itself
    under its own `SAID.lane:` token (or `lane`)."""
    try:
        rows, _ = said_status.read_lane_registry(root)
    except Exception as e:  # a refused registry: one lane, the root, and a finding by the caller
        rows = []
        lane_rows.refused = str(e)
    if rows:
        return [(clean(token, 40), os.path.realpath(os.path.join(root, lane_root))) for token, lane_root in rows]
    token = None
    try:
        with open(os.path.join(root, "CLAUDE.md"), encoding="utf-8-sig", errors="replace") as fh:
            block = said_status.lane_block_lines(fh.read())
        token = said_status._block_key(block, "lane") if block else None
    except (OSError, ValueError):
        pass
    return [(clean(token or "lane", 40), root)]


lane_rows.refused = ""


# ---------------------------------------------------------------- the backlog file

class _Ctx(object):
    """What the profile layer needs from this module: where findings go, the lane tokens, how a link resolves."""

    def __init__(self, findings, rp, lanes=(), base_dir="", root="", token=""):
        self.findings, self.rp, self.lanes, self.base_dir, self.root, self.token = findings, rp, set(lanes), base_dir, root, token

    def add(self, line, code, message, severity="error"):
        self.findings.add(self.rp, line, code, message, severity=severity)

    def path(self, target):
        return os.path.normpath(os.path.join(self.base_dir, target))

    def exists(self, target):
        """Whether a relative link target exists; a promoted feature link also when the feature's working dir does."""
        tpath = self.path(target)
        if _exists(tpath):
            return True
        parts = target.replace("\\", "/").split("/")
        ident = todo_md.feature_head(parts[-1]) if "features" in parts and parts[-1].endswith(".md") else ""
        lane_root = os.path.normpath(os.path.join(os.path.dirname(tpath), "..", ".."))
        return bool(ident) and _isdir(os.path.join(lane_root, "docs", "working", ident))


def read_backlog(root, docs_root, findings, path=None, lines=None):
    """The backlog at `path` (default: the root's), read from `lines` when given (a rewrite checked before it is written)."""
    path = path or os.path.join(root, docs_root, "backlog.md")
    out = {"path": rel(path, root), "exists": _isfile(path), "targets": {}, "sections": [], "entries": [], "records": []}
    if not out["exists"]:
        return out
    ctx = _Ctx(findings, out["path"], {token for token, _ in lane_rows(root)}, os.path.dirname(path), root)
    targets, fmt, _, sections, entries = said_todo.read_backlog(read_lines(path) if lines is None else lines, ctx)
    out["targets"] = {clean(k, 120): clean(v, 40) for k, v in targets.items()}
    out["front"] = {"format": clean(fmt or "", 40), "targets": out["targets"]}
    out["sections"] = sections
    out["entries"] = entries
    out["records"] = read_records(root, docs_root, findings)
    by_folder = {r["folder"]: r for r in out["records"]}
    for e in entries:
        if any(sb["text"].startswith(NAMES_FEATURE) for sb in e["sub_bullets"]):  # such a note is no promotion
            own = [lk["id"] for sb in e["sub_bullets"] if not sb["text"].startswith(NAMES_FEATURE) for lk in sb["links"] if lk["kind"] == "feature"]
            e["feature"] = own[-1] if own else None
        e["stage"] = entry_stage(e)
        e["trail"] = entry_trail(e, by_folder.get(e.get("record")), root)
    return out


def _unfenced(lines):
    """([(number, line)] of the lines outside a fenced code block, whether the last block is closed)."""
    out, fence = [], None
    for n, ln in enumerate(lines, 1):
        s = ln.strip()
        if fence:
            fence = None if fence_closes(s, *fence) else fence
            continue
        opened = fence_open(s)
        if opened:
            fence = opened[:2]
        else:
            out.append((n, ln))
    return out, fence is None


def read_records(root, docs_root, findings):
    bdir = os.path.join(root, docs_root, "backlog")
    records = []
    if not _isdir(bdir):
        return records
    for d in sorted(_listdir(bdir)):
        p = os.path.join(bdir, d)
        if not _isdir(p) or d.startswith("."):
            continue
        fm = todo_md.record_folder(d)
        if not fm:
            continue  # a folder outside the record grammar (a generator, a map) is not a record
        rec = {"folder": clean(d, 200), "path": clean(rel(os.path.join(p, "idea.md"), root), 300), "stamp": fm[0], "date": stamp_date(fm[0]),
               "kind": clean(fm[1], 40), "slug": clean(fm[2], 160), "exists": _isfile(os.path.join(p, "idea.md")),
               "title": "", "status": "", "status_class": "unrecorded", "priority": "", "priority_line": None,
               "resolution": "", "feature_line": "", "feature": None, "trail": []}
        known = rec["kind"] in RECORD_KINDS
        if not known:  # one finding on the folder, not a second for its missing idea.md
            findings.add(clean(rel(p, root), 300), 0, "record-kind-unknown", "the folder kind `%s` is not idea, handover or bugfix" % rec["kind"])
        if not rec["exists"]:
            if known:
                findings.add(clean(rel(p, root), 300), 0, "record-no-idea", "a record folder without idea.md")
            records.append(rec)
            continue
        lines = read_lines(os.path.join(p, "idea.md"))
        sec = ""
        for i, ln in _unfenced(lines)[0]:
            s = ln.strip()
            if ln.startswith("# ") and not rec["title"]:
                rec["title"] = clean(ln[2:].strip(), 200)
                continue
            if i <= 40 and not sec:  # the head of the document, never a text it carries
                word = said_todo.priority_head(s)
                if word is not None and rec["priority_line"] is None:
                    rec["priority_line"] = i
                    letter = norm_priority(word)
                    if letter and letter not in PRIORITY_LETTERS:
                        findings.add(rec["path"], i, "priority-letter", "the priority `%s` is outside A, B, C (High, Medium, Low)" % clean(letter, 20))
                    rec["priority"] = letter if letter in PRIORITY_LETTERS else ""
                status = said_todo.bold_line(s, "Status")
                if status is not None and not rec["status"]:
                    rec["status"] = clean(status, 160)
            if ln.startswith("## "):
                sec = ln[3:].strip()
                continue
            if sec.startswith("Resolution") and s and not s.startswith("<") and not rec["resolution"]:
                rec["resolution"] = clean(s, 200)
            if sec.startswith("4. Feature") and s.startswith("-") and not rec["feature_line"]:
                rec["feature_line"] = clean(s[1:].strip(), 200)
                fid = said_todo.feature_search(rec["feature_line"])
                if fid and not rec["feature_line"].lower().startswith("none"):
                    rec["feature"] = fid
        low = rec["status"].lower()
        if rec["resolution"]:
            rec["status_class"] = "resolved"
        elif low.startswith("idea"):
            rec["status_class"] = "idea"
        elif low.startswith("pre-scope"):  # the template's bare state word: the folder's kind decides
            rec["status_class"] = "bugfix" if rec["kind"] == "bugfix" else "idea"
        elif low.startswith("owed"):
            rec["status_class"] = "owed"
        elif low.startswith("in scope"):
            rec["status_class"] = "in-scope"
        elif low.startswith("bugfix"):
            rec["status_class"] = "bugfix"
        records.append(rec)
    return records


def entry_stage(e):
    """Promoted once a feature link is read, Record once a record link is, else Entry; done is a state, not a stage."""
    return "Promoted" if e.get("feature") else "Record" if e.get("record") else "Entry"


def entry_trail(e, rec, root):
    """entry -> idea record -> feature scope -> spec -> tasks, each with its existence."""
    trail = []
    if rec:
        trail.append({"kind": rec["kind"], "path": rec["path"], "exists": rec["exists"], "date": rec["date"]})
    fid = e.get("feature") or (rec or {}).get("feature")
    fp = e.get("feature_path") or ""
    if fid and fp:
        lane_root = os.path.normpath(os.path.join(os.path.dirname(fp), "..", ".."))
        docs = os.path.join(lane_root, "docs")
        for kind, path in (("scope", os.path.join(docs, "working", fid, "scope.md")),
                           ("spec", os.path.join(docs, "features", fid + ".md")),
                           ("tasks", os.path.join(docs, "features", fid + ".tasks.md"))):
            trail.append({"kind": kind, "path": rel(path, root), "exists": _isfile(path)})
    return trail


# ---------------------------------------------------------------- the todo files

def read_lane_todo(token, lane_root, root, findings):
    docs_root = docs_root_of(lane_root)
    path = os.path.join(lane_root, docs_root, "todo.md")
    out = {"lane": token, "root": rel(lane_root, root), "path": rel(path, root), "exists": _isfile(path),
           "sections": [], "entries": []}
    if not out["exists"]:
        return out
    ctx = _Ctx(findings, out["path"], (), os.path.dirname(path), root, token)
    fmt, _, sections, entries = said_todo.read_lane(read_lines(path), ctx)
    out["front"] = {"format": clean(fmt or "", 40)}
    out["sections"] = sections
    out["entries"] = entries
    return out


# ---------------------------------------------------------------- the whole read

def known_features(rows):
    """The feature ids any registry lane holds: a spec file `<docs>features/<id>.md` or a working folder `<docs>working/<id>/`."""
    ids = set()
    for _token, lane_root in rows:
        docs = os.path.join(lane_root, docs_root_of(lane_root))
        for sub, tail in (("features", ".md"), ("working", "")):
            try:
                names = _listdir(os.path.join(docs, sub))
            except OSError:
                continue
            ids.update(n[:len(n) - len(tail)] for n in names if n.endswith(tail) and todo_md.is_feature_id(n[:len(n) - len(tail)]))
    return ids


def serves_feature(entry, known):
    """The known feature id a todo line's first `in <id>` sub-bullet names, else ''."""
    for b in entry["sub_bullets"]:
        ident = b["kind"] == "in" and todo_md.serves_id(b["text"])
        if ident:
            return ident if ident in known else ""
    return ""


def read_all(root):
    root = os.path.realpath(os.path.abspath(root))  # absolute and physical before anything derives from it
    findings = Findings()
    docs_root = docs_root_of(root)
    lane_rows.refused = ""
    rows = lane_rows(root)
    if lane_rows.refused:
        findings.add("CLAUDE.md", 0, "registry-refused", lane_rows.refused)
    data = {"root": root, "docs_root": docs_root, "backlog": read_backlog(root, docs_root, findings),
            "todo": [read_lane_todo(token, lane_root, root, findings) for token, lane_root in rows]}
    known = known_features(rows)
    for t in data["todo"]:
        for e in t["entries"]:
            e["serves"] = serves_feature(e, known)
    data["findings"] = findings.items
    bl = data["backlog"]
    data["counts"] = {
        "backlog_entries": len(bl["entries"]), "backlog_records": len(bl["records"]),
        "backlog_open": sum(1 for e in bl["entries"] if e["state"] == "open"),
        "backlog_wip": sum(1 for e in bl["entries"] if e["state"] == "wip"),
        "backlog_done": sum(1 for e in bl["entries"] if e["state"] == "done"),
        "backlog_prioritized": sum(1 for e in bl["entries"] if e["priority"]),
        "todo_lanes": len(data["todo"]), "todo_files": sum(1 for t in data["todo"] if t["exists"]),
        "todo_entries": sum(len(t["entries"]) for t in data["todo"]),
        "findings": len(findings.items),
    }
    return data


def render_text(data):
    bl = data["backlog"]
    out = ["backlog: %s%s" % (bl["path"], "" if bl["exists"] else " (missing)")]
    for sec in bl["sections"]:
        total = len(sec["entries"]) + sum(len(t["entries"]) + sum(len(u["entries"]) for u in t["subtopics"]) for t in sec["topics"])
        out.append("  # %s%s  (%d entries, %d topics)" % (sec["title"], " [target]" if sec["kind"] == "target" else "", total, len(sec["topics"])))
        for e in sec["entries"]:
            out.append("    %s" % entry_line(e))
        for t in sec["topics"]:
            out.append("    ## %s  (%d)" % (t["title"], len(t["entries"]) + sum(len(u["entries"]) for u in t["subtopics"])))
            for e in t["entries"]:
                out.append("      %s" % entry_line(e))
            for u in t["subtopics"]:
                out.append("      ### %s  (%d)" % (u["title"], len(u["entries"])))
                for e in u["entries"]:
                    out.append("        %s" % entry_line(e))
    if bl["records"]:
        out.append("  records: %d" % len(bl["records"]))
        for r in bl["records"]:
            out.append("    %s  %s  %s" % (r["folder"], r["status_class"], ("[#%s]" % r["priority"]) if r["priority"] else ""))
    for t in data["todo"]:
        out.append("todo %s: %s%s" % (t["lane"], t["path"], "" if t["exists"] else " (missing)"))
        for sec in t["sections"]:
            n = len(sec["entries"]) + sum(len(s["entries"]) for s in sec["subsections"])
            out.append("  # %s  (%d entries)" % (sec["title"], n))
    if data["findings"]:
        out.append("findings: %d" % len(data["findings"]))
        for f in data["findings"]:
            out.append("  %s:%s %s %s" % (f["file"], f["line"], f["code"], f["message"]))
    else:
        out.append("findings: none")
    return "\n".join(out)


def entry_line(e):
    mark = {"open": "[ ]", "wip": "[+]", "done": "[X]"}.get(e["state"], "[?]")
    prio = ("[#%s] " % e["priority"]) if e["priority"] else ""
    tags = "".join(" #" + t for t in e.get("tags") or [])
    return "%s %s%s%s%s %s" % (mark, ("[%s] " % e["date"]) if e["stamp"] else "", prio, e["text"][:80], tags, ("-> " + e["feature"]) if e.get("feature") else "")


# ---------------------------------------------------------------- the backlog board's view model
#
# One view model for the board page and `--board backlog` (text and `--json`), so the page's numbers are
# the terminal's: every entry once by stage and once by priority, each row with its record trail and the
# feature it was promoted into. Paths are root-relative; no absolute path leaves the reader.

STAGE_ORDER = STAGES
PRIORITY_ORDER = ("A", "B", "C", "none")


def board_row(e):
    return {"key": e["key"], "line": e["line"], "state": e["state"], "stamp": e["stamp"], "date": e["date"],
            "position": 0 if e.get("parent") else e.get("position") or 0,
            "priority": e["priority"], "section": e["section"], "group": e["group"], "subgroup": e["subgroup"], "text": e["text"], "tags": e["tags"],
            "author": e.get("author") or "", "stage": e["stage"], "feature": e.get("feature") or "", "record": e.get("record") or "",
            "trail": [{"kind": t["kind"], "path": t["path"], "exists": t["exists"], "date": t.get("date") or ""} for t in e["trail"]],
            "raw": e.get("raw", ""),
            "notes": [{"text": b["text"], "depth": b["depth"], "line": b["line"], "raw": b.get("raw", "")} for b in e["sub_bullets"]]}


def board_view(data):
    bl = data["backlog"]
    rows = [board_row(e) for e in bl["entries"]]
    stages = [s for s in STAGE_ORDER if any(r["stage"] == s for r in rows)]
    stages += sorted({r["stage"] for r in rows} - set(STAGE_ORDER))
    by_stage = [{"stage": s, "rows": [r for r in rows if r["stage"] == s]} for s in stages]
    by_priority = [{"priority": p, "rows": [r for r in rows if (r["priority"] or "none") == p]} for p in PRIORITY_ORDER]
    by_priority = [g for g in by_priority if g["rows"]]
    outline = [{"title": sec["title"], "topics": [{"title": t["title"], "subtopics": [u["title"] for u in t["subtopics"]]} for t in sec["topics"]]} for sec in bl["sections"]]
    notes = [{"section": s["title"], "group": t["title"] if t else "", "subgroup": u["title"] if u else "", "lines": heading_note(u or t or s)}
             for s in bl["sections"] for t in [None] + s["topics"] for u in [None] + (t["subtopics"] if t else []) if heading_note(u or t or s)]
    return {"board": "backlog", "path": bl["path"], "exists": bl["exists"], "targets": bl["targets"], "outline": outline, "notes": notes,
            "by_stage": by_stage, "by_priority": by_priority,
            "counts": {"entries": len(rows),
                       "by_stage": {g["stage"]: len(g["rows"]) for g in by_stage},
                       "by_priority": {g["priority"]: len(g["rows"]) for g in by_priority},
                       "findings": len(data["findings"])}}


def render_board_text(view):
    c = view["counts"]
    out = ["backlog board: %s%s  %d entries, %d findings" % (view["path"], "" if view["exists"] else " (missing)",
                                                            c["entries"], c["findings"])]
    for title, groups, label in (("by stage", view["by_stage"], "stage"), ("by priority", view["by_priority"], "priority")):
        out.append("  %s" % title)
        for g in groups:
            out.append("    %s  (%d)" % (g[label], len(g["rows"])))
            for r in g["rows"]:
                trail = ", ".join("%s%s" % (t["kind"], "" if t["exists"] else " (missing)") for t in r["trail"])
                out.append("      %s%s" % (board_line(r), ("  trail: " + trail) if trail else ""))
    return "\n".join(out)


def board_line(r):
    mark = {"open": "[ ]", "wip": "[+]", "done": "[X]"}.get(r["state"], "[?]")
    prio = ("[#%s] " % r["priority"]) if r["priority"] else ""
    return "%s %s%s%s%s%s" % (mark, ("[%s] " % r["date"]) if r["stamp"] else "", prio, r["text"][:80],
                              (" -> " + r["feature"]) if r["feature"] else "", (" ~@" + r["author"]) if r.get("author") else "")


# ---------------------------------------------------------------- the todo board's view model
#
# One tab per registry lane whose todo file exists, none for a lane without one; when no lane has one, the
# board names the paths it checked. The page, `--board todo` and `--board todo --json` share this model.

TODO_STATES = ("open", "wip", "done")


def todo_row(e, depth, parent_line):
    return {"key": e["key"], "line": e["line"], "depth": depth, "state": e["state"], "stamp": e["stamp"],
            "position": 0 if e.get("parent") else e.get("position") or 0,
            "date": e["date"], "priority": e["priority"], "section": e["section"], "subsection": e["subsection"],
            "text": e["text"], "parent_line": parent_line, "raw": e["raw"], "serves": e["serves"],
            "sub_bullets": [{"kind": b["kind"], "text": b["text"], "line": b["line"], "raw": b["raw"]} for b in e["sub_bullets"]]}


def heading_note(box):
    """The lines of a heading's note without their `>`, [] for a heading with none."""
    out = []
    for ln in (box.get("note") or {}).get("lines") or []:
        ln = ln.lstrip()[1:]
        out.append(ln[1:] if ln[:1] == " " else ln)
    return out


def todo_tab(t):
    rows, stack, sect = [], [], None  # stack: (indent, line) of the open boxes; depth and parent by indent, never by key
    for e in t["entries"]:
        where = (e["section"], e["subsection"])
        if where != sect:
            stack, sect = [], where
        while stack and stack[-1][0] >= e["indent"]:
            stack.pop()
        rows.append(todo_row(e, len(stack), stack[-1][1] if stack else 0))
        stack.append((e["indent"], e["line"]))
    counts = {"entries": len(rows)}
    for s in TODO_STATES + ("unknown",):
        counts[s] = sum(1 for r in rows if r["state"] == s)
    for p in PRIORITY_ORDER:
        counts[p] = sum(1 for r in rows if (r["priority"] or "none") == p)
    notes = [{"section": s["title"], "subsection": u["title"] if u else "", "lines": heading_note(u or s)}
             for s in t["sections"] for u in [None] + s["subsections"] if heading_note(u or s)]
    return {"lane": t["lane"], "root": t.get("root") or "", "path": t["path"], "rows": rows, "counts": counts, "notes": notes,
            "outline": [{"title": s["title"], "subsections": [u["title"] for u in s["subsections"]]} for s in t["sections"]]}


def todo_view(data):
    tabs = [todo_tab(t) for t in data["todo"] if t["exists"]]
    return {"board": "todo", "tabs": tabs, "checked": [t["path"] for t in data["todo"]],
            "counts": {"tabs": len(tabs), "entries": sum(t["counts"]["entries"] for t in tabs),
                       "findings": len(data["findings"])}}


def todo_filter(rows, state="all", priority="all"):
    """The rows that match, each with its non-matching ancestors before it as context: (row, matched)."""
    hit = {r["line"] for r in rows if (state == "all" or r["state"] == state)
           and (priority == "all" or (r["priority"] or "none") == priority)}
    parent = {r["line"]: r["parent_line"] for r in rows}
    keep = set(hit)
    for line in hit:
        p = parent.get(line)
        while p:
            keep.add(p)
            p = parent.get(p)
    return [(r, r["line"] in hit) for r in rows if r["line"] in keep]


def render_todo_text(view):
    c = view["counts"]
    out = ["todo board: %d tabs, %d entries, %d findings" % (c["tabs"], c["entries"], c["findings"])]
    if not view["tabs"]:
        out.append("  no lane has a todo file; checked: %s" % (", ".join(view["checked"]) or "no lane"))
    for t in view["tabs"]:
        tc = t["counts"]
        out.append("  %s: %s  %d entries (open %d, in progress %d, done %d, unknown %d; A %d, B %d, C %d, none %d)"
                   % (t["lane"], t["path"], tc["entries"], tc["open"], tc["wip"], tc["done"], tc["unknown"], tc["A"], tc["B"], tc["C"], tc["none"]))
        for r in t["rows"]:
            mark = {"open": "[ ]", "wip": "[+]", "done": "[X]"}.get(r["state"], "[?]")
            prio = ("[#%s] " % r["priority"]) if r["priority"] else ""
            out.append("    %s%s %s%s%s" % ("  " * r["depth"], mark, ("[%s] " % r["date"]) if r["stamp"] else "", prio, r["text"][:80]))
    return "\n".join(out)


# ---------------------------------------------------------------- the writers
#
# Two writes, one code path for the page routes and the manage skill: a priority token on an entry
# line, a todo line or a record head, and a manual order (a line move within an entry's section and
# topic, its sub-bullets and nested boxes carried). A write names its target by the reader's stable
# key and line position and refuses when the file no longer holds that entry there, checked again on
# the bytes it is about to rewrite; a refusal leaves every byte as it was. The file is rewritten byte
# for byte except the edited or moved lines (line endings, a byte-order mark, the trailing newline and
# the file mode kept), through a fresh temp file in the same directory, and only inside the root (or
# the lane root) it was read from. Every argument is treated as untrusted: an odd value is a refusal,
# never an exception.

def _text(value, what, cap=200):
    if not isinstance(value, str):
        raise Refused("%s must be text" % what)
    return clean(value, cap)


def _int(value, what):
    if isinstance(value, bool) or not isinstance(value, int):
        try:
            value = int(str(value).strip())
        except (TypeError, ValueError):
            raise Refused("%s must be a whole number" % what)
    return value


def _read_raw(path):
    text = _bytes(path).decode("utf-8", "surrogateescape")
    bom = text.startswith("\ufeff")
    return bom, (text[1:] if bom else text).split("\n")


def _eol(lines):
    """('\\r' when every line but the last ends in CR, else ''), and whether the file ends in a newline."""
    body = lines[:-1]
    crlf = bool(body) and all(ln.endswith("\r") for ln in body)
    return ("\r" if crlf else ""), lines[-1] == ""


def _apply_eol(lines, cr, terminated):
    """Every line but the last ends with the file's terminator; the last line is bare (unterminated
    file) or empty (terminated file). Only called when the file was consistent to begin with."""
    if not cr:
        return lines
    out = [ln if ln.endswith("\r") else ln + "\r" for ln in lines[:-1]]
    last = lines[-1]
    out.append("" if terminated else last.rstrip("\r"))
    return out


def _write_raw(path, bom, lines):
    """`path` holds `lines` from here on in this step."""
    _step().write(path, (("\ufeff" if bom else "") + "\n".join(lines)).encode("utf-8", "surrogateescape"))


def _docs_home(lane):
    """The real folder of `lane`'s declared docs root: every backlog, record and todo write stays in it
    (a symlinked docs root is the lane's own choice)."""
    return os.path.realpath(os.path.join(lane, docs_root_of(lane).rstrip("/")))


def _inside(path, root):
    """The real path of `path`, which must lie under `root` (both physical)."""
    real = os.path.realpath(path)
    if real != root and not real.startswith(root.rstrip(os.sep) + os.sep):
        raise Refused("%s lies outside %s; a write never leaves its root" % (rel(path, root), root))
    return real


def _check_letter(letter):
    letter = _text(letter, "the priority letter", 20).strip()
    if letter.lower() == "none":
        letter = ""
    if letter and letter not in PRIORITY_LETTERS:
        raise Refused("the priority letter `%s` is outside A, B, C (or `none` to remove)" % letter)
    return letter


def _open_list(root, lane):
    """The reader's view of the backlog, or of `lane`'s todo list: (real file path, key prefix, entries, top-level containers)."""
    containers = []
    if lane is None:
        bl = read_backlog(root, docs_root_of(root), Findings())  # a backlog write reads no todo file
        if not bl["exists"]:
            raise Refused("no backlog file at %s" % bl["path"])
        for sec in bl["sections"]:
            containers.append(("section `%s`" % sec["title"], sec["entries"]))
            for tp in sec["topics"]:
                containers.append(("topic `%s` of section `%s`" % (tp["title"], sec["title"]), tp["entries"]))
                for u in tp["subtopics"]:
                    containers.append(("subtopic `%s` of topic `%s`" % (u["title"], tp["title"]), u["entries"]))
        return _inside(os.path.join(root, bl["path"]), _docs_home(root)), "backlog", bl["entries"], containers
    data = read_all(root)
    lane = _text(lane, "the lane token", 40)
    t = next((t for t in data["todo"] if t["lane"] == lane), None)
    if t is None:
        raise Refused("no lane `%s` in the registry" % lane)
    if not t["exists"]:
        raise Refused("lane `%s` has no todo file (%s)" % (lane, t["path"]))
    for sec in t["sections"]:
        containers.append(("section `%s`" % sec["title"], sec["entries"]))
        for sub in sec["subsections"]:
            containers.append(("sub-section `%s` of section `%s`" % (sub["title"], sec["title"]), sub["entries"]))
    lane_root = os.path.realpath(os.path.join(root, t["root"]))
    return _inside(os.path.join(root, t["path"]), _docs_home(lane_root)), "todo-" + lane, t["entries"], containers


def _pick(entries, who, line=None):
    """The entry `who` names, its id or its key, at `line` when one is given."""
    who = _text(who, "the entry", 80)
    same = [e for e in entries if who and who in (e["key"], e["id"])]
    if line is not None:
        line = _int(line, "the line")
        at = next((e for e in same if e["line"] == line), None)
        if at is None:
            where = ("it is now at line %d" % same[0]["line"]) if same else "it is not in the file"
            raise Refused("stale position: line %d does not hold the entry `%s` (%s)" % (line, who, where))
        return at
    if len(same) != 1:
        raise Refused("no entry `%s` in the file" % who if not same else "`%s` names %d entries; give the line too" % (who, len(same)))
    return same[0]


def _locate(root, key, line, lane):
    """`_open_list` and the entry `key` at `line` in it."""
    key = _text(key, "the key", 80)
    line = _int(line, "the line")
    if lane is None and not key.startswith("backlog:"):
        raise Refused("`%s` is not a backlog key; a todo key needs its lane" % key)
    path, prefix, entries, containers = _open_list(root, lane)
    if not key.startswith(prefix + ":"):
        raise Refused("`%s` is not a key of lane `%s`" % (key, lane))
    return path, prefix, entries, containers, _pick(entries, key, line)


def _verify_raw(lines, prefix, key, line):
    """The bytes about to be rewritten still hold `key` at `line` (the check the reader made, redone
    on this read, so a change between the two reads is a refusal)."""
    if line < 1 or line > len(lines):
        raise Refused("stale position: line %d is past the end of the file" % line)
    box = todo_md.box_of(lines[line - 1].rstrip("\r"))
    if not box or stable_key(prefix, box[2]) != key:
        raise Refused("stale position: the file changed since it was read; line %d no longer holds `%s`" % (line, key))


def _container_of(containers, entry):
    for name, members in containers:
        if any(m["line"] == entry["line"] for m in members):
            return name, [m for m in members if m.get("parent") is None]
    return None, []


def _opens_entry_or_heading(body):
    s = body.lstrip(" ")
    return todo_md.box_of(body) is not None or (len(body) - len(s) <= 3 and s.startswith("#"))


def _block_last(entries, top, entry, lines):
    """The 1-based last line of the entry's block as the reader attached it: its sub-bullets, its
    nested boxes and theirs; refused when another top-level entry sits inside that span, or when a line
    that belongs to no entry follows it before the next entry or heading (it would attach to another entry)."""
    last = entry["line"]
    pending = [entry]
    seen = set()
    while pending:
        e = pending.pop()
        if e["line"] in seen:
            continue
        seen.add(e["line"])
        last = max([last] + [sb["line"] for sb in e["sub_bullets"]])
        for child in entries:
            if child.get("parent") == e["key"] and child["line"] > entry["line"]:
                last = max(last, child["line"])
                pending.append(child)
    inside = [t["line"] for t in top if entry["line"] < t["line"] <= last]
    if inside:
        raise Refused("the block of line %d runs over the entry at line %d; fix the file's indentation first" % (entry["line"], inside[0]))
    for i in range(last, len(lines)):
        body = lines[i].rstrip("\r")
        if _opens_entry_or_heading(body):
            break
        if body.strip():
            raise Refused("line %d belongs to no entry; a write would attach it to another entry, fix the file first" % (i + 1))
    return last


def _token_line(line, letter):
    """The box line with its priority token written, replaced or removed; every other byte kept."""
    new = todo_md.with_priority(line, letter)
    if new is None:
        raise Refused("line is not a checkbox entry")
    return new


def _split_cr(line):
    body = line.rstrip("\r")
    return body, line[len(body):]


AUTHOR_CAP = 40


def operator_name(root):
    """The operator's author name: the root's git `user.name`, lowercased, each run of other than a-z and 0-9 one `-`."""
    try:
        r = subprocess.run(["git", "config", "--get", "user.name"], cwd=root, capture_output=True, text=True, timeout=10)
        raw = r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError):
        raw = ""
    if not raw:
        raise Refused("no operator name: git config user.name is unset")
    name = "".join(c if ("a" <= c <= "z" or "0" <= c <= "9") else " " for c in raw.lower())
    name = "-".join(name.split())
    if not todo_md.is_author(todo_md.AUTHOR_LEAD + name) or len(name) > AUTHOR_CAP or name == todo_md.AGENT:
        raise Refused("no operator name: git config user.name `%s` gives no author (a letter first, at most %d characters, not `%s`)"
                      % (clean(raw, 40), AUTHOR_CAP, todo_md.AGENT))
    return name


def _author_word(author):
    if not todo_md.is_author(todo_md.AUTHOR_LEAD + str(author)) or author == todo_md.AGENT:
        raise Refused("`%s` is no author name of a person" % clean(str(author), 40))
    return todo_md.AUTHOR_LEAD + author


def _authored(line, author):
    """The box line with its author written or replaced right before the trailing id; every other byte kept."""
    word = _author_word(author)
    body, cr = _split_cr(line)
    core = body.rstrip()
    trail = body[len(core):]
    ident = todo_md.trailing_id(core)
    if ident:
        core = core[:len(core) - len(ident)].rstrip()
    old = todo_md.trailing_author(core)
    if old:
        core = core[:len(core) - len(old)].rstrip()
    return core + " " + word + (" " + ident if ident else "") + trail + cr


def _new_codes(before, after):
    """The finding codes `after` adds over `before`."""
    return Counter(f["code"] for f in after) - Counter(f["code"] for f in before)


@_writer()
def set_priority(root, letter, key=None, line=None, lane=None, record=None, *, author):
    """Write, replace or remove (`none`) the priority token of one entry line (`key` + `line`, with
    `lane` for a todo line) or of one record head (`record`, the folder name). (ok, message)."""
    letter = _check_letter(letter)
    if record is not None:
        return True, _set_record_priority(root, _text(record, "the record folder"), letter)
    if key is None or line is None:
        raise Refused("name the entry, or the record folder")
    path, prefix, entries, containers, at = _locate(root, key, line, lane)
    bom, lines = _read_raw(path)
    _verify_raw(lines, prefix, at["key"], at["line"])
    new = _token_line(lines[at["line"] - 1], letter)
    if new == lines[at["line"] - 1]:
        return True, "same %s:%d already %s" % (rel(path, root), at["line"], letter or "none")
    lines[at["line"] - 1] = _authored(new, author)
    _write_raw(path, bom, lines)
    return True, "wrote %s:%d priority %s -> %s" % (rel(path, root), at["line"], at["priority"] or "none", letter or "none")


def _set_record_priority(root, folder, letter):
    if not todo_md.record_folder(folder) or "/" in folder or "\\" in folder or folder in (".", ".."):
        raise Refused("`%s` is not a record folder name (<YYMMDD>-<kind>-<slug>)" % folder)
    path = os.path.join(root, docs_root_of(root), "backlog", folder, "idea.md")
    if not _isfile(path):
        raise Refused("no record %s" % rel(path, root))
    path = _inside(path, _docs_home(root))
    bom, lines = _read_raw(path)
    cr, terminated = _eol(lines)
    head = min(40, len(lines))
    pl = next((j for j in range(head) if said_todo.priority_head(lines[j].rstrip("\r").strip()) is not None), None)
    new = ("**Priority:** [#%s]" % letter) if letter else None
    if pl is not None:
        if new:
            if lines[pl].rstrip("\r").strip() == new:
                return "same %s already %s" % (rel(path, root), letter)
            lines[pl] = new + cr
        else:
            del lines[pl]
    elif new:
        st = next((j for j in range(head) if said_todo.bold_line(lines[j].rstrip("\r").strip(), "Status") is not None), None)
        h1 = next((j for j in range(head) if lines[j].startswith("# ")), None)
        at = (st + 1) if st is not None else ((h1 + 1) if h1 is not None else 0)
        if st is None and h1 is not None and at < len(lines) and lines[at].strip() == "":
            at += 1
        if at >= 40:
            raise Refused("no room for a priority line in the first 40 lines of %s (the reader looks no further)" % rel(path, root))
        lines.insert(at, new + cr)
    else:
        return "same %s already none" % rel(path, root)
    _write_raw(path, bom, _apply_eol(lines, cr, terminated))
    return "wrote %s priority -> %s" % (rel(path, root), letter or "none")


def _spec_head_lines(lines, letter, cr):
    """`lines` of a feature spec with the `**Priority:**` line of its head set to `letter` ('' removes it);
    a minted id token that ends that line stays. A new line goes under the title, a blank line each side;
    removing it takes the blank it made. Every other line is kept as it was."""
    term = lines[-1:] if lines and lines[-1] == "" else []
    body = lines[:len(lines) - len(term)]
    at = said_status.head_priority(body)[1]
    if at is not None:
        ident = said_todo.priority_head_parts(body[at].rstrip("\r").strip())[1]
        if letter or ident:
            body[at] = " ".join(w for w in ("**Priority:**", ("[#%s]" % letter) if letter else "", ident or "") if w) + cr
        else:
            del body[at]
            if at and not body[at - 1].strip() and (at >= len(body) or not body[at].strip()):
                del body[at - 1]
        return body + term
    if not letter:
        return lines
    h1 = next((j for j in range(min(said_status.HEAD_LINES, len(body))) if body[j].startswith("# ")), None)
    pos, put = (0, []) if h1 is None else (h1 + 1, [])
    if h1 is not None:
        if pos < len(body) and not body[pos].strip():
            pos += 1
        else:
            put.append(cr)
    if pos >= said_status.HEAD_LINES:
        raise Refused("no room for a priority line in the first %d lines of the spec (the reader looks no further)" % said_status.HEAD_LINES)
    put.append("**Priority:** [#%s]" % letter + cr)
    if pos < len(body) and body[pos].strip():
        put.append(cr)
    return body[:pos] + put + body[pos:] + term


def _spec_in(spec, lane_root):
    """The real path of a feature spec, which must lie in the lane (its root or its declared docs root)."""
    try:
        return _inside(spec, lane_root)
    except Refused:
        return _inside(spec, _docs_home(lane_root))


@_writer()
def set_feature_priority(root, spec, lane_root, letter):
    """Write, replace or remove (`none`) the `**Priority:**` line on the head of one feature spec, a file inside
    `lane_root`; a trailing id token on that line stays. `root` is the workspace. (ok, message)."""
    letter = _check_letter(letter)
    lane_root = os.path.realpath(os.path.abspath(lane_root))
    path = _spec_in(_text(spec, "the spec path", 1000), lane_root)
    if not _isfile(path):
        raise Refused("no spec at %s" % rel(path, lane_root))
    bom, lines = _read_raw(path)
    now = said_status.head_priority(lines)[0]
    cr, terminated = _eol(lines)
    new = _spec_head_lines(lines, letter, cr)
    if new == lines:
        return True, "same %s already %s" % (rel(path, lane_root), letter or "none")
    _write_raw(path, bom, _apply_eol(new, cr, terminated))
    return True, "wrote %s priority %s -> %s" % (rel(path, lane_root), now or "none", letter or "none")


@_writer()
def move_entry(root, key, line, lane=None, to=None, before=None, *, author):
    """Move the entry `key` at `line` (with `lane` for a todo entry) to position `to` (1-based) among
    the top-level entries of its own section, topic or subtopic, or ahead of the entry `before` (a key in the
    same container); the entry's sub-bullets and nested boxes travel with it. (ok, message)."""
    if (to is None) == (before is None):
        raise Refused("name the destination: `to`, a position, or `before`, an entry; one of them")
    path, prefix, entries, containers, at = _locate(root, key, line, lane)
    if at.get("parent"):
        raise Refused("`%s` is a nested box; move its top-level entry" % at["key"])
    name, top = _container_of(containers, at)
    if name is None:
        raise Refused("the entry sits in no section")
    top = sorted(top, key=lambda e: e["line"])
    others = [e for e in top if e["line"] != at["line"]]
    if before is not None:
        before = _text(before, "the key to move before", 80)
        target = next((e for e in top if before in (e["key"], e["id"])), None)
        if target is None:
            if any(before in (e["key"], e["id"]) for e in entries):
                raise Refused("`%s` is outside the entry's %s; an entry moves within its own section, topic or subtopic" % (before, name))
            raise Refused("no entry `%s` to move before" % before)
        if target["line"] == at["line"]:
            return True, "same %s:%d already there" % (rel(path, root), at["line"])
        to = next(i + 1 for i, e in enumerate(others) if e["line"] == target["line"])
    to = _int(to, "the position")
    if to < 1 or to > len(top):
        raise Refused("position %d is outside 1..%d of the entry's %s" % (to, len(top), name))
    if others[:to - 1] + [at] + others[to - 1:] == top:
        return True, "same %s:%d already at position %d" % (rel(path, root), at["line"], to)
    bom, lines = _read_raw(path)
    for e in top:
        _verify_raw(lines, prefix, e["key"], e["line"])
    cr, terminated = _eol(lines)
    last = {e["line"]: _block_last(entries, top, e, lines) for e in top}
    s = at["line"]
    moving = lines[s - 1:last[s]]
    moving[0] = _authored(moving[0], author)
    del lines[s - 1:last[s]]

    def adj(n):
        return n - len(moving) if n > s else n

    if to - 1 < len(others):
        idx = adj(others[to - 1]["line"]) - 1
    else:
        idx = adj(last[others[-1]["line"]])
    lines[idx:idx] = moving
    _write_raw(path, bom, _apply_eol(lines, cr, terminated))
    return True, "wrote %s: moved line %d (%d lines) to position %d of %s" % (rel(path, root), s, len(moving), to, name)


# ---------------------------------------------------------------- the manager's operations
#
# lint, and the operations of `write`, serve the backlog manager skill. A line starting `refused:` means that every
# file stands as it stood.

ARG_CAP = {"the slug": 60, "the feature id": 40, "the task id": 40, "the kind": 20, "the date": 10}


def _exact(value, what, grammar):
    """The argument as given, accepted whole by its ASCII grammar (a todo_md predicate) and within its length:
    never stripped, cut or cleaned into shape first."""
    if not isinstance(value, str):
        raise Refused("%s must be text" % what)
    if len(value) > ARG_CAP[what] or not grammar(value):
        raise Refused("%s `%s` is not in its grammar" % (what, clean(value, 40).replace("\n", " ")))
    return value
KIND_TITLE = {"idea": "Idea", "bugfix": "Bugfix"}
KIND_STATUS = {"idea": "Idea / pre-scope", "bugfix": "Bugfix / not started"}


def lint(root):
    """The backlog against its frontmatter grammar plus the priority grammar: (data, exit code)."""
    root = os.path.realpath(os.path.abspath(root))
    findings = Findings()
    docs_root = docs_root_of(root)
    bl = read_backlog(root, docs_root, findings)
    if not bl["exists"]:
        findings.add(bl["path"], 0, "backlog-missing", "no backlog file")
    items = sorted((dict(f, severity="warning" if f["severity"] == "warn" else f["severity"]) for f in findings.items),
                   key=lambda f: (f["file"] != bl["path"], f["file"], f["line"], f["code"]))
    errors = sum(1 for f in items if f["severity"] == "error")
    data = {"path": bl["path"], "findings": items, "errors": errors, "warnings": len(items) - errors}
    return data, (1 if errors else 0)


def render_lint(data):
    out = ["%s:%s %s %s: %s" % (f["file"], f["line"], f["severity"], f["code"], f["message"]) for f in data["findings"]]
    out.append("lint: %d error%s, %d warning%s" % (data["errors"], "" if data["errors"] == 1 else "s",
                                                   data["warnings"], "" if data["warnings"] == 1 else "s"))
    return "\n".join(out)


def _backlog_entry(root, key, line):
    """(backlog path, raw bom, raw lines, the entry, the reader's backlog) for a top-level entry."""
    path, prefix, entries, containers, at = _locate(root, key, line, None)
    if at.get("parent"):
        raise Refused("`%s` is a nested box; the backlog nests one level only, fix the file first" % at["key"])
    if at["indent"] != 0:
        raise Refused("the entry at line %d sits at %d spaces, outside the grammar; fix the file first" % (at["line"], at["indent"]))
    bom, lines = _read_raw(path)
    _verify_raw(lines, prefix, at["key"], at["line"])
    return path, bom, lines, at, entries


def _words(text, what):
    if not isinstance(text, str):
        raise Refused("%s must be text" % what)
    if "\n" in text or "\r" in text:
        raise Refused("%s must be one line" % what)
    words = text.strip()
    if not words:
        raise Refused("%s are empty" % what)
    if MIDDOT in words:
        raise Refused("%s carry the middle dot; separate with `, `, ` / ` or ` - `" % what)
    if clean(words, 300) != words or any(unicodedata.category(c) in ("Cf", "Cs", "Co", "Cn") for c in words):
        raise Refused("%s carry control or invisible characters, or run over 300 characters" % what)
    if "](" in words:
        raise Refused("%s carry a link; the record and promote operations write those" % what)
    hashes = len(words) - len(words.lstrip("#"))
    if words[:3] in ("```", "~~~") or words.startswith(("<!--", ">")) or (0 < hashes <= 6 and words[hashes:hashes + 1] in ("", " ")):
        raise Refused("%s open a block (fence, comment, quote or heading); write plain words" % what)
    if any(w.lower() in FORMER_STAGES for w in bracket_words(words)):
        raise Refused("%s carry a former stage word in brackets; the stage is read from the links" % what)
    if todo_md.has_stamp_or_token(words):
        raise Refused("%s carry a stamp or a priority token; the operation writes those" % what)
    if any(todo_md.id_start(w) for w in words.split()):
        raise Refused("%s carry an id; the writer mints it" % what)
    if any(todo_md.author_start(w) for w in words.split()):
        raise Refused("%s carry an author; the writer writes it" % what)
    return words


ID_ROOM = 300 - (todo_md.ID_DIGITS + 2)  # the words of a new line: the id and its space count in the 300


def _now_ms():
    return int(time.time() * 1000)


def mint_id(taken):
    """A new line's id: `@` and the clock in Unix milliseconds, one millisecond later until no line of the file has it."""
    ms = _now_ms()
    while "@%d" % ms in taken:
        ms += 1
    return "@%d" % ms


def _room(words, author):
    room = ID_ROOM - len(_author_word(author)) - 1
    if len(words) > room:
        raise Refused("the words run over %d characters; the line's author and id count in the 300" % room)


def _line_room(text):
    """An entry line's text after its box, without the stamp and the priority token, holds within 300 characters."""
    if len(todo_md.strip_lead(text)) > 300:
        raise Refused("the line would run over 300 characters")


def _guard(root, path, old, new, span):
    """Refuse a rewrite that adds a finding the file did not have, or leaves an error on a line it wrote (`span`: line numbers)."""
    rp = rel(path, root)
    items = _findings_of(root, rp, new)
    if _new_codes(_findings_of(root, rp, old), items) or any(f["severity"] == "error" and f["file"] == rp and f["line"] in span for f in items):
        raise Refused("the write would leave a line that breaks the backlog grammar")


def _code(text):
    """`text` as one inline code span: a fence one backtick longer than its longest run, padded when it starts or ends with a backtick."""
    run = best = 0
    for c in text:
        run = run + 1 if c == "`" else 0
        best = max(best, run)
    fence = "`" * (best + 1)
    pad = " " if text.startswith("`") or text.endswith("`") else ""
    return fence + pad + text + pad + fence


def _is_own_heading(line):
    """Whether a line reads as a heading of an idea document itself: `## 1.` to `## 5.`, `## Resolution`."""
    return line[:3] == "## " and (line[3:4] in tuple("12345") and line[4:5] == "." or line[3:].startswith("Resolution"))


def _text_of_part(value, name):
    """A part of the document as the caller gives it: any text of several lines, kept as it is. A text that would change
    how the document around it reads is refused."""
    if not isinstance(value, str) or not value.strip():
        raise Refused("the document's part `%s` is empty; give it from the sources, `none yet` when there is none" % name)
    if "\0" in value:
        raise Refused("the document's part `%s` is no plain text" % name)
    lines = value.rstrip("\n").split("\n")
    outside, closed = _unfenced(lines)
    if not closed:
        raise Refused("the document's part `%s` opens a code fence and does not close it" % name)
    head = next((ln for _, ln in outside if _is_own_heading(ln)), None)
    if head:
        raise Refused("the document's part `%s` holds the line `%s`, a heading of the document itself; make its headings deeper%s" % (
            name, clean(head, 60), "" if name == "note" else ", or give the whole text as a file with `attach`"))
    return lines


def _as_note(lines):
    """A note's lines as a document holds them: a bullet; a text that opens with a code fence stands as it is, since a bullet would hide the fence."""
    return list(lines) if lines[0].lstrip()[:3] in ("```", "~~~") else ["- " + lines[0]] + lines[1:]


def _unfilled(line):
    """A template line that still waits for words: it holds a `<the need>` outside a code span. A comment, a web address and an HTML tag are none."""
    text = todo_md.masked(line)
    at = text.find("<")
    while at >= 0:
        if text.startswith("<!--", at):
            at = text.find("<", text.find("-->", at)) if "-->" in text[at:] else -1
            continue
        inner, end, _ = text[at + 1:].partition(">")
        if end and inner[:1].isalpha() and "://" not in inner and "@" not in inner and "=" not in inner and inner.rstrip("/ ").lower() not in HTML_TAGS:
            return True
        at = text.find("<", at + 1)
    return False


def _fill_template(tpl, kind, entry, notes, section, rel_backlog, parts, author, report):
    """idea.md from the template: the head lines, the item and the notes word for word, each of the DOC_PARTS, and what `other`
    gives for a part of the workspace's own. A part left without words is refused by its name."""
    other = parts.get("other") or {}
    if not isinstance(other, dict):
        raise Refused("`other` must be an object: the name of a part and its text")
    head, secs, used = [], [], set()
    for ln in tpl:
        body = ln.rstrip("\r")
        if body.startswith("## "):
            secs.append((body, []))
        else:
            (secs[-1][1] if secs else head).append(body)
    out, front = ["# %s: %s" % (KIND_TITLE[kind], entry["text"])], 0
    fixed = {"Date": entry["date"], "Status": KIND_STATUS[kind], "Trigger": "raised by %s on %s" % (author, entry["date"]),
             "Scope of this doc": "the context of this entry: the need, what was found, what is proposed and where it comes from",
             "Backlog entry": "`%s` section `# %s` - %s" % (rel_backlog, section, _code("[%s] %s" % (entry["date"], entry["text"])))}
    asked = lambda name: used.add(name) or _text_of_part(other.get(name), name)
    own = [h[3:].strip() for h, _ in secs if _is_own_heading(h)] + list(fixed)
    for k in other:
        if k in own:
            raise Refused("the part `%s` is filled by the operation; `other` is for a part of the workspace's own" % k)
    if head[:1] == ["---"] and "---" in head[1:]:  # front matter stays the first thing in the file
        front = head.index("---", 1) + 1
        for n, body in enumerate(head[:front]):
            key = body.partition(":")[0].strip()
            if key in fixed and _unfilled(body):
                head[n] = "%s: %s" % (key, fixed[key])
            elif key in other or _unfilled(body):
                head[n] = "%s: %s" % (key, " ".join(asked(key)))
        out = head[:front] + out
    titled = False
    for body in head[front:]:
        name = body[2:].partition(":**")[0] if body.startswith("**") and ":**" in body else None
        if body.startswith("# ") and not titled:
            titled = True
        elif name in other or name and name not in fixed and _unfilled(body.partition(":**")[2]):
            out.append("**%s:** %s" % (name, " ".join(asked(name))))
        elif name in fixed:
            out.append("**%s:** %s" % (name, fixed[name]))
        elif not _unfilled(body):
            out.append(body)
    text = {k: _text_of_part(parts.get(k), k) for k in DOC_PARTS}
    whole = {"1.": [entry["text"]], "2.": notes + [""] * bool(notes) + text["need"] + [""] + text["findings"],
             "3.": text["proposal"], "4.": ["- none yet"], "5.": text["sources"] + ([""] + ["- the attached report: [%s](%s)" % (report, "<%s>" % report if " " in report else report)] if report else []),
             "Re": []}
    lost = [k for k in ("1.", "2.", "3.", "5.") if not any(h[3:5] == k for h, _ in secs)]
    if lost:
        raise Refused("the template has no `## %s` section" % lost[0])
    for h, body in secs:
        name = h[3:].strip()
        mine = whole[name[:2]] if _is_own_heading(h) else asked(name) if name in other or any(_unfilled(ln) for _, ln in _unfenced(body)[0]) else None
        if mine is None:
            out += [h] + body
        else:
            out += [h, ""] + (mine + [""] if mine else [])
    odd = [k for k in other if k not in used]
    if odd:
        raise Refused("the template has no part `%s`" % clean(str(odd[0]), 60))
    return out


def _report(root, path):
    """(the name, the bytes) of a report to copy beside a document."""
    path = _text(path, "the report", 1000)
    full = os.path.realpath(os.path.join(root, os.path.expanduser(path)))
    name = os.path.basename(path.rstrip("/"))  # the name he was shown, not the one a link points to
    if not _isfile(full):
        raise Refused("no report file at %s" % path)
    if name.lower() == "idea.md" or name != clean(name, 200) or any(c in name for c in "[]()<>"):
        raise Refused("the report's name `%s` cannot stand beside the document; rename a copy of it" % clean(name, 60))
    return name, _bytes(full)


@_writer()
def record(root, key, line, kind, slug, parts, *, author, extra=()):
    """Give an entry its idea document, a new folder `backlog/<stamp>-<kind>-<slug>/` with `idea.md` from the workspace's
    `backlog/template-idea.md`, else from the built-in one; the entry's notes move in, it keeps its first line, one link
    and its `after:`, `wait:` and `done:` notes, which the board reads there, and the note that names its feature.
    `parts`: a text for each of the DOC_PARTS, `other` for parts of the workspace's own, `attach`, a report to copy beside it;
    `extra`: the lines of one more note, put after the entry's. (ok, message)."""
    if kind == "handover":
        raise Refused("no new `handover` is made: an owed reply belongs in a todo list; write it there")
    if not isinstance(kind, str) or kind not in NEW_KINDS:
        raise Refused("the kind `%s` is not idea or bugfix" % clean(str(kind), 20).replace("\n", " "))
    slug = _exact(slug, "the slug", said_todo.is_slug)
    path, bom, lines, at, entries = _backlog_entry(root, key, line)
    if at["record"] or at["feature"] or any(lk["kind"] == "record" for lk in at["links"]):
        raise Refused("the entry at line %d already carries a record or feature link" % at["line"])
    if at["state"] == "done":
        raise Refused("the entry at line %d is done; a done entry is ticked in place" % at["line"])
    if not at["stamp"]:
        raise Refused("the entry at line %d has no `[YYYY-MM-DD]` stamp; the folder name needs the day" % at["line"])
    name = "%s-%s-%s" % (at["stamp"], kind, slug)
    bdir = os.path.join(os.path.dirname(path), "backlog")
    tpl_path = os.path.join(bdir, "template-idea.md")
    tpl = _read_raw(_inside(tpl_path, _docs_home(root)))[1] if _isfile(tpl_path) else TEMPLATE
    folder = os.path.join(bdir, name)
    if _lexists(folder):
        raise Refused("the record folder %s exists" % rel(folder, root))
    if len(_block_lines(lines, at)) != len(at["sub_bullets"]):
        raise Refused("the entry's block holds more than its sub-bullets; fix the file first")
    _block_last(entries, [e for e in entries if e.get("parent") is None], at, lines)
    stay, service = [], False
    for sb in at["sub_bullets"]:
        service = todo_md.note_kind(sb["text"]) in todo_md.COLON_KINDS or sb["text"].startswith(NAMES_FEATURE) if sb["depth"] == 0 else service
        if service:
            stay.append(sb["line"])
    notes = [_raw_sub(lines, sb) for sb in at["sub_bullets"] if sb["line"] not in stay]  # the file's own bytes, never the reader's capped text
    rel_backlog = rel(path, root)
    report = _report(root, parts["attach"]) if parts.get("attach") else None
    idea = _fill_template(tpl, kind, dict(at, text=_raw_text(lines, at)), ["- " + n for n in notes] + list(extra), at["section"], rel_backlog, parts, author, report and report[0])
    cr, terminated = _eol(lines)
    ind = " " * (at["indent"] + 2)
    link = "%s- [%s](backlog/%s/idea.md)" % (ind, name, name)
    first = at["line"]
    last = max([first] + [sb["line"] for sb in at["sub_bullets"]])
    was = list(lines)
    lines[first - 1] = _authored(lines[first - 1], author)
    lines[first:last] = [link] + [was[n - 1] for n in stay]
    _inside(bdir, _docs_home(root))
    _step().makedirs(folder)
    _write_raw(os.path.join(folder, "idea.md"), False, "\n".join(idea).rstrip("\n").split("\n") + [""])
    if report:
        _step().write(os.path.join(folder, report[0]), report[1])
    _guard(root, path, was, lines, range(first, first + 2 + len(stay)))
    _write_raw(path, bom, _apply_eol(lines, cr, terminated))
    return True, "wrote %s:%d: the entry has a document, %s%s; it keeps its first line and the link" % (
        rel_backlog, first, rel(os.path.join(folder, "idea.md"), root), ", and a copy of the report %s" % report[0] if report else "")


@_writer()
def note(root, key, line, text, parts, *, author):
    """Add a note to an entry: into its document when it has one, else as a line under it; a third one makes the document,
    with `kind`, `slug` and the document's parts from `parts`. The entry's words, date and id stay. (ok, message)."""
    path, bom, lines, at, entries = _backlog_entry(root, key, line)
    if at["feature"]:
        raise Refused("the entry at line %d is promoted (%s); its feature owns it" % (at["line"], at["feature"]))
    if at["state"] == "done":
        raise Refused("the entry at line %d is done; a new entry can name it" % at["line"])
    service = isinstance(text, str) and not todo_md.plain_count([text.strip()])  # `after:`, `wait:`, `done:` stand under the entry, where the board reads them
    need = "`slug` and %s" % ", ".join("`%s`" % p for p in DOC_PARTS)
    if at["record"] and not service:
        doc = _inside(os.path.join(os.path.dirname(path), "backlog", at["record"], "idea.md"), _docs_home(root))
        if not _isfile(doc):
            raise Refused("the entry's document %s is not there" % rel(doc, root))
        if any(parts.get(k) for k in DOC_PARTS + ("slug", "kind", "attach", "other")):
            raise Refused("the entry has its document already; the note goes into it, give the text only")
        new = _text_of_part(text, "note")
        dbom, was = _read_raw(doc)
        cr, terminated = _eol(was)
        body = [ln.rstrip("\r") for ln in was]
        heads = [n - 1 for n, ln in _unfenced(body)[0] if _is_own_heading(ln)]  # any other heading is the text's own
        two = next((i for i in heads if body[i].startswith("## 2.")), None)
        end = next((i for i in heads if (i > two if two is not None else body[i][3:].startswith("Resolution"))), len(body))
        while end > 1 and not body[end - 1].strip():
            end -= 1
        out = was[:end] + [""] + _as_note(new) + (was[end:] if any(b.strip() for b in body[end:]) else [""])
        _write_raw(doc, dbom, _apply_eol(out, cr, out[-1] == ""))
        return True, "wrote %s: the note stands in the entry's document" % rel(doc, root)
    plain = todo_md.plain_count(b["text"] for b in at["sub_bullets"] if b["depth"] == 0)
    if parts.get("slug") and not service:
        return record(root, at["key"], at["line"], parts.get("kind") or "idea", parts["slug"], parts, author=author,
                      extra=_as_note(_text_of_part(text, "note")))
    if any(parts.get(k) for k in DOC_PARTS + ("kind", "attach", "other")):
        raise Refused("a note under the entry takes the text only; a document takes %s" % need)
    if plain >= 2 and not service:
        raise Refused("the entry has two notes, and a third makes its document: give %s too" % need)
    if isinstance(text, str) and (len(text.strip()) > 300 or "\n" in text.strip()):
        raise Refused("the note runs over one line of 300 characters; give %s too, and it goes into a document" % need)
    words = _words(text, "the note")
    last = _block_last(entries, [e for e in entries if e.get("parent") is None], at, lines)
    cr, terminated = _eol(lines)
    old = list(lines)
    if last == len(lines):  # the file ends without a newline
        lines.append("")
        terminated = True
    lines[last:last] = ["  - " + words]
    _guard(root, path, old, lines, (last + 1,))
    _write_raw(path, bom, _apply_eol(lines, cr, terminated))
    return True, "wrote %s:%d: a note under the entry" % (rel(path, root), last + 1)


def _raw_sub(lines, sb):
    sp = todo_md.sub_split(lines[sb["line"] - 1].rstrip("\r"))
    if not sp:
        raise Refused("line %d is not a sub-bullet" % sb["line"])
    return sp[1]


def _raw_text(lines, at):
    """The entry's text from the file's own line: after the box, without the stamp and the token."""
    return todo_md.raw_text(lines[at["line"] - 1])


def _block_lines(lines, at):
    """The raw lines after the entry line that belong to its block (deeper indent, up to a blank line
    or a line at the entry's own depth or less)."""
    out = []
    for raw in lines[at["line"]:]:
        body = raw.rstrip("\r")
        if not body.strip():
            break
        if len(body) - len(body.lstrip(" ")) <= at["indent"]:
            break
        out.append(body)
    return out


def _stamp_of(today):
    """The `YYMMDD` stamp of a `YYYY-MM-DD` day of the calendar."""
    day = _exact(today, "the date", said_todo.is_day)
    try:
        datetime.date(int(day[:4]), int(day[5:7]), int(day[8:10]))
    except ValueError:
        raise Refused("the date `%s` is no day of the calendar" % today)
    return day[2:4] + day[5:7] + day[8:10]


def _entry_line(today, words, tokens=()):
    """The one place an entry line is composed: the open box, the stamp, the words, then any trailing tokens."""
    return " ".join(["- [ ] [%s]" % today, words] + list(tokens))


def _make_heading(path, level, title, end):
    """A new heading of `level` before the line numbered `end` (0-based, the file's end included), in this step's file."""
    bom, lines = _read_raw(path)
    cr, terminated = _eol(lines)
    lines += [] if terminated else [""]  # the last line of a file with no newline at its end stays a line
    at = min(end, len(lines))
    while at and not lines[at - 1].strip():
        at -= 1
    new = ([""] if at else []) + ["#" * level + " " + title] + (["=" * 78, ""] if level == 1 else [])
    lines[at:] = new + (lines[at:] if any(ln.strip() for ln in lines[at:]) else [""])
    if at + len(new) < len(lines) - 1 and lines[at + len(new)].strip():
        lines.insert(at + len(new), "")
    _write_raw(path, bom, _apply_eol(lines, cr, True))


def _declare_section(root, path, title):
    """Name a new section under `targets:` in the front matter, unless it is a lane's token."""
    if title in {token for token, _ in lane_rows(root)} or title in read_backlog(root, docs_root_of(root), Findings())["targets"]:
        return
    bom, lines = _read_raw(path)
    cr, terminated = _eol(lines)
    body = [ln.rstrip("\r") for ln in lines]
    end = body.index("---", 1) if body[0] == "---" and "---" in body[1:] else 0
    if not end:
        raise Refused("the backlog has no front matter to name the section `%s` in; fix the file first" % title)
    at = next((i for i in range(1, end) if body[i].rstrip() == "targets:"), None)
    if at is None:
        lines[end:end] = ["targets:", "  %s: external" % title]
    else:
        at += 1
        while at < end and body[at][:1] in (" ", "#", ""):
            at += 1
        lines.insert(at, "  %s: external" % title)
    _write_raw(path, bom, _apply_eol(lines, cr, terminated))
    if title not in read_backlog(root, docs_root_of(root), Findings())["targets"]:
        raise Refused("the section `%s` cannot be named under `targets:`; choose a plainer name" % title)


def _make_place(root, path, titles):
    """Make the backlog file, the section, the topic and the subtopic of `titles` that are missing. The headings made."""
    home, made = os.path.dirname(path), []
    if not _isfile(path):
        if not _isdir(home) and _lexists(os.path.join(root, docs_root_of(root).rstrip("/"))):
            raise Refused("the docs folder %s is a link to nothing, or no folder; mend it, then run the same command again" % docs_root_of(root))
        _step().makedirs(home)
        _write_raw(path, False, ["---", "format: %s" % FORMAT, "---", ""])
    for n, (title, kids) in enumerate(zip(titles, ("sections", "topics", "subtopics"))):
        bl = read_backlog(root, docs_root_of(root), Findings())
        box, end = bl, float("inf")
        for above, inner in zip(titles[:n], ("sections", "topics")):
            same = [b for b in box[inner] if b["title"] == above]
            if len(same) != 1:
                return made  # named twice: the write itself refuses it
            end = min([end] + [b["line"] - 1 for b in box[inner] if b["line"] > same[0]["line"]])
            box = same[0]
        if not any(b["title"] == title for b in box[kids]):
            if n == 0:
                _declare_section(root, path, title)
            _make_heading(path, n + 1, title, end)
            made.append(title)
    return made


@_writer(1)
def add(root, section, topic, subtopic, text, today, notes=None, *, author, after=None, make=False, feature=None, lane=None, item=None, task=None):
    """Append one open, stamped entry, with at most two note sub-bullets (typed ones not counted), at the end of a section, a topic
    or a subtopic, or right under the entry `after` names. With `make` a named heading that is missing is made, and so is
    a missing backlog file; without it neither is. With a `feature` of `lane` the entry and the feature's record name each
    other; `item` (words of one list item of its spec) or `task` (an id of its log) is what the entry was, and leaves it.
    (ok, message, written): the message names the new entry's key and line, `written` is {key, line}, the headings `made` and the new `file` (None on a refusal)."""
    if after is not None and any(x is not None for x in (section, topic, subtopic)):
        raise Refused("`after` names the place; leave the section, the topic and the subtopic out")
    if after is None:
        section = _words(section, "the section")
    topic = None if topic is None else _words(topic, "the topic")
    subtopic = None if subtopic is None else _words(subtopic, "the subtopic")
    if subtopic is not None and topic is None:
        raise Refused("a subtopic is named with its topic: name the topic too")
    words = _words(text, "the words")
    _room(words, author)
    notes = [_words(nt, "the note") for nt in (notes or [])]
    if todo_md.plain_count(notes) > 2:
        raise Refused("%d notes; an entry carries at most two sub-bullets besides `after:`, `wait:` and `done:`" % todo_md.plain_count(notes))
    if feature is None and any(x is not None for x in (lane, item, task)):
        raise Refused("`lane`, `item` and `task` need the `feature` they belong to")
    if feature is not None and lane is None:
        raise Refused("no `lane` for the feature `%s`; name its token of the registry" % clean(str(feature), 40))
    if item is not None and task is not None:
        raise Refused("one thing moves out with one entry: give the `item` or the `task`")
    if feature is not None and todo_md.plain_count(notes) > 1:
        raise Refused("an entry that names a feature has room for one note besides that; put the rest into a document")
    stamp = _stamp_of(today)
    path = _inside(os.path.join(root, docs_root_of(root), "backlog.md"), _docs_home(root))
    old, fresh = _read_raw(path)[1] if _isfile(path) else [""], not _isfile(path)
    made = _make_place(root, path, [x for x in (section, topic, subtopic) if x is not None]) if make and after is None else []
    bl = read_backlog(root, docs_root_of(root), Findings())  # a backlog write reads no todo file
    if not bl["exists"]:
        raise Refused("no backlog file at %s; with a section and `make` the call makes both" % bl["path"])
    hint = lambda found: "" if found else ", or give `make` to make it"
    box, beside = None, None
    if after is not None:
        beside = _pick(bl["entries"], after)
        if beside.get("parent") or beside["indent"] != 0:
            raise Refused("`%s` is no top-level entry; name one" % clean(str(after), 80))
        where = "%s, under the entry `%s`" % (_container_of(_open_list(root, None)[3], beside)[0], clean(beside["text"], 80))
    else:
        secs = [s for s in bl["sections"] if s["title"] == section]
        if len(secs) != 1:
            raise Refused("%s sections titled `%s`; name one that exists once%s" % ("no" if not secs else len(secs), section, hint(secs)))
        box, where = secs[0], "section `%s`" % section
    if box and topic is None:
        if box["topics"]:
            raise Refused("section `%s` holds topics; name the topic" % section)
    elif box:
        tps = [t for t in box["topics"] if t["title"] == topic]
        if len(tps) != 1:
            raise Refused("%s topics titled `%s` in section `%s`%s" % ("no" if not tps else len(tps), topic, section, hint(tps)))
        box, where = tps[0], "topic `%s` of section `%s`" % (topic, section)
        if subtopic is None:
            if box["subtopics"]:
                raise Refused("topic `%s` holds subtopics; name the subtopic" % topic)
        else:
            us = [u for u in box["subtopics"] if u["title"] == subtopic]
            if len(us) != 1:
                raise Refused("%s subtopics titled `%s` in topic `%s`%s" % ("no" if not us else len(us), subtopic, topic, hint(us)))
            box, where = us[0], "subtopic `%s` of topic `%s`" % (subtopic, topic)
    key = stable_key("backlog", "[%s] %s" % (today, words))
    if any(e["key"] == key for e in bl["entries"]):
        raise Refused("an entry with these words is already in the backlog (key %s)" % key)
    ident = mint_id({e["id"] for e in bl["entries"]})
    bom, lines = _read_raw(path)
    top = [beside] if beside else [e for e in box["entries"] if e.get("parent") is None]
    if top:
        last = top[-1]
        _verify_raw(lines, "backlog", last["key"], last["line"])
        after = _block_last(bl["entries"], [e for e in bl["entries"] if e.get("parent") is None], last, lines)
    else:
        after = (box.get("note") or {}).get("last") or box["line"]
        while after < len(lines) and todo_md.rule_line(lines[after].rstrip("\r")):
            after += 1
        if after < len(lines) - 1 and not lines[after].strip() and not (made and (topic or subtopic)):
            after += 1
    cr, terminated = _eol(lines)
    names, told, gone = _in_feature(root, path, lane, feature, words, ident, today, item, task) if feature is not None else (None, "", [])
    new = [_entry_line(today, words, [_author_word(author), ident])] + ["  - %s" % nt for nt in notes + ([names] if names else [])]
    lines[after:after] = new
    _guard(root, path, old, lines, range(after + 1, after + len(new) + 1))
    _write_raw(path, bom, _apply_eol(lines, cr, terminated))
    news = ["the file"] * fresh + ["the heading `%s`" % x for x in made]
    return True, "wrote %s:%d: a new open entry in %s; key %s line %d%s" % (
        rel(path, root), after + 1, where, key, after + 1, "; made: %s" % ", ".join(news) if news else "") + told, dict({"gone": gone} if gone else {}, **dict({"key": key, "line": after + 1}, **dict({"made": made} if made else {}, **({"file": rel(path, root)} if fresh else {}))))


# ---------------------------------------------------------------- an entry and a feature's record

BLOCK_STARTS = ("#", "|", ">", "```", "~~~", "<!--")  # what ends a list with no blank line between
OPEN_TASK = ("todo", "backlog")


def _indent(line):
    line = line.expandtabs(4)
    return len(line) - len(line.lstrip(" "))


def _starts_item(line):
    """Whether a line opens a list item; a rule (`- - -`) opens none."""
    text = line.strip()
    return scan_list_marker(text) is not None and not is_thematic(text)


def _heading(line):
    """(level, title) of a heading line, else None."""
    head = parse_atx(line.lstrip(" ")) if len(line) - len(line.lstrip(" ")) < 4 else None
    return head if head and head[0] < 7 else None


def _none_yet(line):
    """Whether a line is only the mark of an empty list: `None yet.`, `- none`, `_Nothing yet._`."""
    text = line.strip()
    mark = scan_list_marker(text)
    text = mark["after"].strip() if mark and not mark["ordered"] else text
    return text.lstrip("*_(").rstrip(".)*_").casefold() in ("none", "none yet", "nothing", "nothing yet")


def _cells(line):
    """The cells of a table row, split at each bar with no backslash before it; what `|` joins back."""
    out = [""]
    for n, ch in enumerate(line):
        if ch == "|" and line[n - 1:n] != "\\":
            out.append("")
        else:
            out[-1] += ch
    return out


def _names_task(cell, task):
    """Whether a table cell holds the task's id and nothing else, bare or as a link."""
    text = cell.strip(" \t`*")
    href = text[len(task) + 2:]
    return text == task or text.startswith("[%s]" % task) and (not href or href[0] == "(" and href.find(")") == len(href) - 1)


def _seen(body):
    """([(index, line)] of the lines a reader of the page sees as text: no code block, comment or front matter; whether the last of those is closed)."""
    head = body.index("---", 1) if body[0] == "---" and "---" in body[1:] else -1
    free, closed = _unfenced(body)
    out, note = [], False
    for n, ln in free:
        opens = not note and ln.lstrip().startswith("<!--")
        if note or opens:
            note = "-->" not in ln
        elif n - 1 > head:
            out.append((n - 1, ln))
    return out, closed and not note


def _list_items(body, first=0, stop=None):
    """[(first line, the line after its own text, the line after its nested lines)] of the list items a reader sees, 0-based."""
    stop = len(body) if stop is None else stop
    starts, out = [i for i, ln in _seen(body)[0] if _starts_item(ln)], []
    for i in [i for i in starts if first <= i < stop]:
        deep, end, j = _indent(body[i]), i + 1, i + 1
        while j < stop:
            text = body[j].strip()
            if text and _indent(body[j]) <= deep:
                break
            j += 1
            end = j if text else end
        out.append((i, min([k for k in starts if i < k < end], default=end), end))
    return out


def _ends_clear(body, end, name):
    """Refuse when the line right after a list item may belong to it or to what follows: nobody can tell."""
    text = body[end].strip() if end < len(body) else ""
    if text and not _starts_item(text) and not is_thematic(text) and not text.startswith(BLOCK_STARTS):
        raise Refused("line %d of %s follows a list item with no indent and no blank line between; give it one of the two first" % (end + 1, name))


def _take_item(body, item, name):
    """Take the one list item that holds the words `item` out of `body`, with its nested lines; the lines taken."""
    if not any(x[0].isalnum() for x in _atoms(_text(item, "the item", 300))[0]):
        raise Refused("the item has no words; give words that stand in it")
    hits = [(i, end) for i, own, end in _list_items(body) if _find(_atoms("\n".join(body[i:own])), _atoms(item)) >= 0]
    if len(hits) != 1:
        raise Refused("%s of %s with the words `%s`; give words that stand in that one item only" % (
            "%d list items" % len(hits) if hits else "no list item", name, clean(item, 120)))
    (i, end), = hits
    _ends_clear(body, end, name)
    gone = body[i:end]
    del body[i:end]
    if i and i < len(body) - 1 and not body[i - 1].strip() and not body[i].strip():
        del body[i]
    return gone


def _list_leftover(body, line, name):
    """Put `line` into the list under `## Leftovers`, in place of its empty mark; a spec without that heading gets it as its last section."""
    free, closed = _seen(body)
    heads = [(i, h[0], h[1].casefold()) for i, ln in free for h in [_heading(ln)] if h]
    mine = [i for i, level, title in heads if level == 2 and title == "leftovers"]
    if len(mine) > 1 or not closed:
        raise Refused("%s %s; mend it first" % (name, "has %d headings `Leftovers`" % len(mine) if closed else "ends inside a code block or a comment"))
    if not mine:
        while body and not body[-1].strip():
            body.pop()
        body += ["", "## Leftovers", "", line, ""]
        return
    end = next((i for i, level, _ in heads if i > mine[0] and level <= 2), len(body))
    held = [i for i, ln in free if mine[0] < i < end and ln.strip()]
    if len(held) == 1 and _none_yet(body[held[0]]):
        body[held[0]] = line
        return
    at = max([e for _, _, e in _list_items(body, mine[0], end)], default=0)
    if at:
        _ends_clear(body, at, name)
        body.insert(at, line)
        return
    while not body[end - 1].strip():
        end -= 1
    body[end:end] = ["", line] + ([""] if end < len(body) and body[end].strip() else [])


def _cancel_task(body, task, today, link, name):
    """Mark one open task of a log Canceled with `link`, on its status line and in its summary row; its text stays."""
    task = _exact(task, "the task id", lambda t: said_status.TASK_ID_RE.fullmatch(t))
    free = _seen(body)[0]
    heads = [i for i, ln in free if ln.startswith("## ")]
    mine = [i for i in heads for h in [said_status.HEADER_RE.match(body[i])] if h and h.group(1) == task]
    if len(mine) != 1:
        raise Refused("%s `%s` in %s" % ("%d tasks" % len(mine) if mine else "no task", task, name))
    end = next((i for i in heads if i > mine[0]), len(body))
    at, state = next(((i, m) for i, ln in free if mine[0] < i < end for m in [said_status.STATUS_RE.match(ln)] if m), (None, None))
    if at is None:
        raise Refused("the task %s has no status line in %s; mend it first" % (task, name))
    if state.group(1).lower() not in OPEN_TASK:
        raise Refused("the task %s is %s; only an open one moves out" % (task, state.group(1)))
    mark = "Canceled (%s), %s" % (today, link)
    more = body[at][state.end(1):]
    dated = more.lstrip()
    if dated[:1] == "(" and dated[11:12] == ")" and "".join(dated[1:11].split("-")).isdigit():
        more = dated[12:]
    body[at] = body[at][:state.start(1)] + mark + more
    rows = []
    for i, ln in free:
        cells = _cells(ln)
        if ln.startswith("|") and len(cells) > 3 and _names_task(cells[1], task):
            top = i
            while top and body[top - 1].startswith("|"):
                top -= 1
            titles = [c.strip(" *").casefold() for c in _cells(body[top])]
            if "status" not in titles or titles.index("status") >= len(cells):
                raise Refused("the summary row of the task %s in %s has no `Status` column; mend the table first" % (task, name))
            rows.append((i, cells, titles.index("status")))
    if len(rows) > 1:
        raise Refused("%d summary rows of the task %s in %s; mend the table first" % (len(rows), task, name))
    for i, cells, n in rows:
        cells[n] = " %s " % mark
        body[i] = "|".join(cells)
    return len(rows)


def _in_feature(root, path, lane, feature, words, ident, today, item, task):
    """Write into the feature's record the one line, or the one task mark, that names the new entry. (the entry's note, what was done, the lines taken out)."""
    feature = _exact(feature, "the feature id", todo_md.is_feature_id)
    within, (doc,) = _lane_paths(root, _text(lane, "the lane token", 40), feature, ("feature-spec",) if task is None else ("task-log",))
    href = os.path.relpath(doc, os.path.dirname(path)).replace(os.sep, "/")
    doc = _spec_in(doc, within)
    name = rel(doc, root)
    if not _isfile(doc):
        raise Refused("no feature record at %s; name a feature that has one" % name)
    link = "[backlog entry %s](%s)" % (ident, os.path.relpath(path, os.path.dirname(doc)).replace(os.sep, "/"))
    bom, lines = _read_raw(doc)
    cr, terminated = _eol(lines)
    body = [ln[:-1] if cr and ln.endswith("\r") else ln for ln in lines]
    gone = []
    if task is not None:
        rows = _cancel_task(body, task, today, link, name)
        told = "\nwrote %s: the task %s is Canceled and names the entry%s" % (name, task, "" if rows else "; the log has no summary row for it")
    else:
        gone = _take_item(body, item, name) if item is not None else []
        line = "- %s: %s" % (words, link)
        _list_leftover(body, line, name)
        told = "\nwrote %s: under Leftovers `%s`" % (name, line) + ("\nwrote %s: taken out of the spec:\n%s" % (name, "\n".join(gone)) if gone else "")
    if terminated and body[-1]:
        body.append("")
    elif not terminated and not body[-1]:
        body.pop()
    _write_raw(doc, bom, _apply_eol(body, cr, terminated))
    return "%s%s](%s)" % (LISTED if item is None and task is None else MOVED_OUT, task or feature, href), told, gone


EDIT_OPS = ("text", "note", "note-add", "note-del", "tag-add", "tag-del", "restore", "restore-note")
LINE_CAP = 1000  # a whole entry line, tags and token included


def _is_tag(word):
    return len(word) > 1 and bool(take_tags(word)[0])


def _still_reads(line, expected):
    """True while the file's line is the text the editor was shown."""
    return line.rstrip("\r") == expected


def _entry_parts(text):
    """(lead words: the stamp and the priority token, the other words, the trailing id token) of an entry's text; the
    author word is left out, every writer writes its own."""
    words = todo_md.words_of(text)
    ident = words.pop() if len(words) > 1 and todo_md.is_id(words[-1]) else ""
    if len(words) > 1 and todo_md.is_author(words[-1]):
        words.pop()
    n = len(todo_md.lead_spans(" ".join(words)))
    return words[:n], words[n:], ident


def strip_id(text):
    """(the text without its trailing minted id token, the token): the sheet edits the first and never shows the second."""
    i = text.rfind(" ")
    return (text[:i], text[i + 1:]) if i > 0 and todo_md.is_id(text[i + 1:]) else (text, "")


def _compose(pre, words):
    line = pre + " ".join(w for w in words if w)
    _line_room(line[len(pre):])
    return line


def _clause_at(words):
    """(from, to) of the `- supersedes [<day>]` or `- supersedes "<the old words>"` in an entry's words, else None."""
    for i in range(len(words) - 3, -1, -1):
        if words[i:i + 2] == ["-", "supersedes"]:
            w = words[i + 2]
            if w[:1] == "[" and w[-1:] == "]" and said_todo.is_day(w[1:-1]):
                return i, i + 3
            ends = [k for k in range(i + 2, len(words)) if words[k].endswith('"')]
            if w.startswith('"') and ends:
                return i, ends[-1] + 1
    return None


def _edit_entry(op, body, text, author, today):
    """The entry line after a text or tag operation: its box, token and trailing id kept, the author written. New words
    get the stamp `today` and the clause `supersede` writes, which names the day of the words replaced."""
    bx = todo_md.box_of(body)
    pre = body[:bx[4]]
    lead, rest, ident = _entry_parts(bx[2])
    ident = _author_word(author) + (" " + ident if ident else "")
    if op == "text":
        a = _clause_at(rest)
        clause, own = (rest[a[0]:a[1]], rest[:a[0]] + rest[a[1]:]) if a else ([], rest)
        plain = lambda ws: [w for w in ws if not _is_tag(w)]
        if clause and isinstance(text, str) and "\n" not in text and "\r" not in text:  # the editor sends the clause back with the words
            sent = text.split()
            b = _clause_at(sent)
            if b and plain(sent[b[0]:b[1]]) == plain(clause):
                text = " ".join(sent[:b[0]] + sent[b[1]:])
        words = _words(text, "the words").split()
        if any(todo_md.id_start(w) for w in words):
            raise Refused("the words carry an id token; the board writes those")
        if not any(not _is_tag(w) for w in words):
            raise Refused("the words are only tags; the entry needs words of its own")
        typed = {w for w in words if _is_tag(w)}
        if plain(words) != plain(own):
            stamped = bool(lead) and said_todo.is_day(lead[0][1:-1])
            if not (clause and stamped and lead[0] == "[%s]" % today):  # a second change on one day keeps the older day
                clause = ["-", "supersedes", lead[0] if stamped else '"%s"' % " ".join(own)]
            lead = ["[%s]" % today] + lead[stamped:]
        return _compose(pre, lead + words + [w for w in own if _is_tag(w) and w not in typed] + clause + [ident])
    tag = _text(text, "the tag", 60)
    if take_tags("#" + tag)[0] != [tag]:
        raise Refused("`%s` is not a tag: a letter first, then letters, digits, `-` or `_`" % clean(tag, 40))
    if op == "tag-add":
        if "#" + tag in rest:
            raise Refused("the entry already has the tag `%s`" % tag)
        return _compose(pre, lead + rest + ["#" + tag, ident])
    if "#" + tag not in rest:
        raise Refused("the entry has no tag `%s`" % tag)
    return _compose(pre, lead + [w for w in rest if w != "#" + tag] + [ident])


@_writer(1)
def edit(root, op, line, expected, text=None, depth=None, *, author, today=None):
    """Replace line `line` of the backlog if it still reads `expected`, by one operation: `text` (the entry's words),
    `note` (a note's words), `note-add` (a note of `depth` after the entry's or a note's last line), `note-del`,
    `tag-add`, `tag-del`, and the two Undo forms `restore` (an entry line as it was) and `restore-note` (a removed note,
    after its anchor line). Refused when the line changed or the result breaks the grammar.
    (ok, message, written): `written` is {line, raw} of the line now in the file, None on a refusal."""
    if op not in EDIT_OPS:
        raise Refused("the operation `%s` is not one of %s" % (clean(str(op), 20), ", ".join(EDIT_OPS)))
    line = _int(line, "the line")
    if not isinstance(expected, str) or len(expected) > LINE_CAP or "\n" in expected:
        raise Refused("the expected line must be one line of text within %d characters" % LINE_CAP)
    bl = read_backlog(root, docs_root_of(root), Findings())
    if not bl["exists"]:
        raise Refused("no backlog file at %s" % bl["path"])
    path = _inside(os.path.join(root, bl["path"]), _docs_home(root))
    bom, lines = _read_raw(path)
    if line < 1 or line > len(lines) or not _still_reads(lines[line - 1], expected):
        raise Refused("stale line: line %d changed in the file since it was read" % line)
    was, cr = _split_cr(lines[line - 1])
    ent = next((e for e in bl["entries"] if e["line"] == line), None)
    sub = next(((e, b) for e in bl["entries"] for b in e["sub_bullets"] if b["line"] == line), None)
    if ent is not None and (ent.get("parent") or ent["indent"] != 0):
        raise Refused("the entry at line %d sits outside the grammar; fix the file first" % line)
    out, at = [], line
    if op in ("text", "tag-add", "tag-del", "restore"):
        if ent is None:
            raise Refused("line %d is not an entry line" % line)
        if op == "restore":
            new = _text(text, "the line", LINE_CAP)
            a, b = todo_md.box_of(new), todo_md.box_of(was)
            if new != text or not a or not b or a[0] != b[0]:
                raise Refused("the line to restore is not an entry line")
            new = _authored(new, author)
        else:
            day = today or datetime.date.today().isoformat()
            _stamp_of(day)
            new = _edit_entry(op, was, text, author, day)
        out = [new]
    elif op in ("note", "note-del"):
        if sub is None:
            raise Refused("line %d is not a note" % line)
        e, b = sub
        if any(lk["kind"] in ("record", "feature") for lk in b["links"]):
            raise Refused("a note that carries the record or feature link is changed by creating the record or scoping the feature")
        if op == "note":
            out = [todo_md.sub_split(was)[0] + "- " + _words(text, "the note")]
        else:
            nxt = e["sub_bullets"][e["sub_bullets"].index(b) + 1:][:1]
            if nxt and nxt[0]["depth"] > b["depth"]:
                raise Refused("the note has notes under it; remove those first")
    else:
        anchor = ent if ent is not None else (sub[0] if sub else None)
        if anchor is None:
            raise Refused("line %d is neither an entry line nor a note" % line)
        deepest = -1 if ent is not None else sub[1]["depth"]
        if op == "note-add":
            depth = _int(depth, "the depth")
            new = " " * (2 + 2 * depth) + "- " + _words(text, "the note") if 0 <= depth <= deepest + 1 else None
            if new is None:
                raise Refused("a note sits at depth 0 to %d here, one level under the note above at most" % (deepest + 1))
            if line != anchor["line"] + len(_block_lines(lines, anchor)):
                raise Refused("a note is added after the last line of the entry")
        else:
            new = _text(text, "the note", LINE_CAP)
            m = todo_md.sub_split(new)
            depth = (len(m[0]) - 2) // 2 if m else -1
            if new != text or not m or (len(m[0]) - 2) % 2 or not 0 <= depth <= deepest + 1:
                raise Refused("the line to restore is not a note that fits under line %d" % line)
        added = todo_md.plain_count([todo_md.sub_split(new)[1]])
        if depth == 0 and added and todo_md.plain_count(b["text"] for b in anchor["sub_bullets"] if b["depth"] == 0) >= 2:
            raise Refused("an entry carries at most two sub-bullets besides `after:`, `wait:` and `done:`")
        out = [was, new]
        at = line + 1
    before = _findings_of(root, bl["path"], lines)
    lines[line - 1:line] = [x + cr for x in out]
    if _new_codes(before, _findings_of(root, bl["path"], lines)):
        raise Refused("the edit would break the backlog grammar")
    cr_all, terminated = _eol(lines)
    _write_raw(path, bom, _apply_eol(lines, cr_all, terminated))
    written = {"line": line - 1, "raw": lines[line - 2].rstrip("\r")} if op == "note-del" else {"line": at, "raw": out[-1]}  # a removal names the line above, where Undo anchors
    return True, "wrote %s:%d: %s" % (rel(path, root), at, op), written


STATE_MARK = {"open": " ", "wip": "+", "done": "X"}
TODO_EDIT_OPS = ("text", "sub", "sub-add", "sub-del", "restore-sub")


def _todo_open(root, lane, line, expected):
    """(root, the lane's todo tab, its real file path, bom, lines, line) when the file's line still reads `expected`."""
    root = os.path.realpath(os.path.abspath(_text(root, "the root", 1000)))
    lane = _text(lane, "the lane token", 40)
    line = _int(line, "the line")
    if not isinstance(expected, str) or len(expected) > LINE_CAP or "\n" in expected:
        raise Refused("the expected line must be one line of text within %d characters" % LINE_CAP)
    t = next((t for t in read_all(root)["todo"] if t["lane"] == lane), None)
    if t is None:
        raise Refused("no lane `%s` in the registry" % lane)
    if not t["exists"]:
        raise Refused("lane `%s` has no todo file (%s)" % (lane, t["path"]))
    path = _inside(os.path.join(root, t["path"]), _docs_home(os.path.realpath(os.path.join(root, t["root"]))))
    bom, lines = _read_raw(path)
    if line < 1 or line > len(lines) or not _still_reads(lines[line - 1], expected):
        raise Refused("stale line: line %d changed in the file since it was read" % line)
    return root, t, path, bom, lines, line


def _todo_findings(root, t, lines):
    f = Findings()
    said_todo.read_lane(lines, _Ctx(f, t["path"], (), os.path.dirname(os.path.join(root, t["path"])), root, t["lane"]))
    return f.items


def _todo_commit(path, bom, lines, root=None, t=None, old=None):
    """Write `lines`; with `old` (the lines before the edit) a rewrite that adds a finding the file did not have is refused first."""
    if old is not None and _new_codes(_todo_findings(root, t, old), _todo_findings(root, t, lines)):
        raise Refused("the edit would break the todo grammar")
    cr_all, terminated = _eol(lines)
    _write_raw(path, bom, _apply_eol(lines, cr_all, terminated))


@_writer(1)
def todo_state(root, lane, line, expected, state, *, author):
    """Set the state of lane `lane`'s todo line `line` (`open`, `wip`, `done`: the box ` `, `+`, `X`) if it still reads
    `expected`; every other byte of the line stays. (ok, message, {line, raw} written, None on a refusal)."""
    if not isinstance(state, str) or state not in STATE_MARK:
        raise Refused("the state must be one of %s" % ", ".join(STATE_MARK))
    root, t, path, bom, lines, line = _todo_open(root, lane, line, expected)
    ent = next((e for e in t["entries"] if e["line"] == line), None)
    if ent is None:
        raise Refused("line %d is not a todo line" % line)
    if ent["state"] == state:
        raise Refused("the line is already %s" % state)
    body, cr = _split_cr(lines[line - 1])
    bx = todo_md.box_of(body)
    lines[line - 1] = _authored(body[:bx[3]] + STATE_MARK[state] + body[bx[3] + 1:], author) + cr
    _todo_commit(path, bom, lines)
    return True, "wrote %s:%d: state %s" % (rel(path, root), line, state), {"line": line, "raw": lines[line - 1].rstrip("\r")}


def _sub_words(text):
    words = text.strip() if isinstance(text, str) else text
    _words(todo_md.undated(words) if isinstance(words, str) else words, "the sub-item")  # the date of a `done:` note is the writer's own word
    if not todo_md.sub_item_ok(words):
        raise Refused("a sub-item is `in <feature id>`, `adr: ...`, `ref: ...`, `after: ...`, `wait: ...` or `done: ...`")
    return words


@_writer(1)
def todo_edit(root, lane, op, line, expected, text=None, *, author):
    """Replace line `line` of lane `lane`'s todo file if it still reads `expected`, by one operation: `text` (the line's
    words; its box, stamp, priority token and trailing id token stay), `sub` (a sub-item's words), `sub-add` (a sub-item
    after the line's last), `sub-del`, and the Undo form `restore-sub` (a removed sub-item, after its anchor line).
    (ok, message, {line, raw} written, None on a refusal)."""
    if op not in TODO_EDIT_OPS:
        raise Refused("the operation `%s` is not one of %s" % (clean(str(op), 20), ", ".join(TODO_EDIT_OPS)))
    root, t, path, bom, lines, line = _todo_open(root, lane, line, expected)
    old = list(lines)
    was, cr = _split_cr(lines[line - 1])
    ent = next((e for e in t["entries"] if e["line"] == line), None)
    sub = next(((e, b) for e in t["entries"] for b in e["sub_bullets"] if b["line"] == line), None)
    at = line
    if op == "text":
        if ent is None:
            raise Refused("line %d is not a todo line" % line)
        bx = todo_md.box_of(was)
        lead, _rest, ident = _entry_parts(bx[2])
        words = _words(text, "the words").split()
        if any(todo_md.id_start(w) for w in words):
            raise Refused("the words carry an id token; the board writes those")
        lines[line - 1] = _compose(was[:bx[4]], lead + words + [_author_word(author), ident]) + cr
    elif op in ("sub", "sub-del"):
        if sub is None or sub[1]["kind"] not in todo_md.NOTE_KINDS:
            raise Refused("line %d is not an `in`, `adr:`, `ref:`, `after:`, `wait:` or `done:` sub-item" % line)
        if op == "sub":
            lines[line - 1] = todo_md.sub_split(was)[0] + "- " + _sub_words(text) + cr
        else:
            del lines[line - 1]
    elif op == "sub-add":
        if ent is None:
            raise Refused("line %d is not a todo line" % line)
        at = max([ent["line"]] + [b["line"] for b in ent["sub_bullets"]]) + 1
        lines.insert(at - 1, " " * (ent["indent"] + 2) + "- " + _sub_words(text) + cr)
    else:
        if ent is None and sub is None:
            raise Refused("line %d is neither a todo line nor a sub-item" % line)
        new = _text(text, "the line", LINE_CAP)
        m = todo_md.sub_split(new)
        if new != text or not m or len(m[0]) % 2 or not todo_md.sub_item_ok(m[1]):
            raise Refused("the line to restore is not a sub-item")
        at = line + 1
        lines.insert(line, new + cr)
    _todo_commit(path, bom, lines, root, t, old)
    written = {"line": line - 1, "raw": lines[line - 2].rstrip("\r")} if op == "sub-del" else {"line": at, "raw": lines[at - 1].rstrip("\r")}  # a removal names the line above, where Undo anchors
    return True, "wrote %s:%d: %s" % (rel(path, root), at, op), written


def _findings_of(root, rp, lines):
    f = Findings()
    read_backlog(root, docs_root_of(root), f, path=os.path.join(root, rp), lines=lines)
    return f.items


@_writer()
def supersede(root, key, line, text, today, *, author):
    """Replace the entry's line in place: open, stamped `today`, the new words, then
    ` - supersedes [<old stamp>]` (or the old text quoted when it has no stamp), the author and the entry's own id
    (one minted only for a line that has none). (ok, message)."""
    words = _words(text, "the words")
    _room(words, author)
    stamp = _stamp_of(today)
    path, bom, lines, at, entries = _backlog_entry(root, key, line)
    if at["state"] == "done":
        raise Refused("the entry at line %d is done; a done entry is ticked in place, never replaced" % at["line"])
    if at["feature"]:
        raise Refused("the entry at line %d is promoted (%s); its feature owns it" % (at["line"], at["feature"]))
    old = ("[%s]" % at["date"]) if at["stamp"] else ('"%s"' % _raw_text(lines, at))
    body, cr = _split_cr(lines[at["line"] - 1])
    token = (" [#%s]" % at["priority"]) if at["priority"] else ""
    ident = at["id"] or mint_id({e["id"] for e in entries})  # the entry keeps its id: a cite of it still resolves
    tail = "%s - supersedes %s %s %s" % (words, old, _author_word(author), ident)
    _line_room(tail)
    was = list(lines)
    lines[at["line"] - 1] = "%s- [ ] [%s]%s %s%s" % (" " * at["indent"], today, token, tail, cr)
    _guard(root, path, was, lines, (at["line"],))
    _write_raw(path, bom, lines)
    return True, "wrote %s:%d: the entry superseded, it names %s" % (rel(path, root), at["line"], old)


@_writer()
def done(root, key, line, reason=None, today=None, *, author):
    """Tick the entry done in place: its box becomes `[X]` and its author the write's, every other byte kept. With a
    `reason` it is cancelled: a `done:` note of the day `today` says so and why. (ok, message)."""
    if (reason is None) != (today is None):
        raise Refused("a cancelled entry takes `reason` and `today`, a finished one takes neither")
    if reason is not None:
        _stamp_of(today)
        note = "  - done: [%s] cancelled, %s" % (today, _words(reason, "the reason"))
    path, bom, lines, at, entries = _backlog_entry(root, key, line)
    if at["state_char"] == "X":  # a lowercase [x] reads as done and is ticked to [X]
        raise Refused("the entry at line %d is already done" % at["line"])
    if at["feature"]:
        raise Refused("the entry at line %d is promoted (%s); its feature owns it" % (at["line"], at["feature"]))
    body, cr = _split_cr(lines[at["line"] - 1])
    bx = todo_md.box_of(body)
    was = list(lines)
    lines[at["line"] - 1] = _authored(body[:bx[3]] + "X" + body[bx[3] + 1:], author) + cr
    if reason is None:
        _guard(root, path, was, lines, (at["line"],))
        _write_raw(path, bom, lines)
        return True, "wrote %s:%d: the entry is done [X]" % (rel(path, root), at["line"])
    eol, terminated = _eol(was)
    last = max([at["line"]] + [b["line"] for b in at["sub_bullets"]])
    if last == len(lines):  # the file ends without a newline
        lines.append("")
        terminated = True
    lines[last:last] = [note]
    _guard(root, path, was, lines, (at["line"], last + 1))
    _write_raw(path, bom, _apply_eol(lines, eol, terminated))
    return True, "wrote %s:%d: the entry is cancelled, done [X] with the reason under it" % (rel(path, root), at["line"])


def _own_document(at, entries, lines, last):
    """The document's folder name that goes with an entry: the one link that is a whole note right under it. A link among other words
    names a document that stands beside the entry; one that no other entry holds is refused, since nobody can tell whose it is."""
    def linked(text):
        """[(folder name, whether the link is the whole text)] of the links to a document."""
        out = []
        for label, target in todo_md.links_in(text):
            box, _, rest = target.partition("/")
            doc, _, leaf = rest.partition("/")
            if box == "backlog" and todo_md.record_folder(doc) and "\\" not in doc:
                out.append((doc, leaf == "idea.md" and text == "[%s](%s)" % (label, target)))
        return out
    own = [doc for sb in at["sub_bullets"] if sb["depth"] == 0 for doc, whole in linked(_raw_sub(lines, sb).strip()) if whole]
    if len(set(own)) > 1:
        raise Refused("the entry at line %d has %d documents (%s); take out the link that is not its own first" % (at["line"], len(set(own)), ", ".join(sorted(set(own)))))
    rest = [(n, ln) for n, ln in enumerate(lines, 1) if not at["line"] <= n <= last]
    holds = lambda ln, doc: any(not (p[:1].isalnum() or p[:1] in ("-", "_")) for p in ln.rstrip("\r").split("backlog/" + doc)[1:])
    mine = own[0] if own else None
    held = next((n for n, ln in rest if mine and holds(ln, mine)), None)
    if held:
        raise Refused("another entry links the document %s (line %d); mend that link first" % (mine, held))
    for doc in [doc for ln in lines[at["line"] - 1:last] for doc, _ in linked(ln)]:
        if doc != mine and not any(holds(ln, doc) for _, ln in rest):
            raise Refused("the entry at line %d names the document %s among other words, and no other entry links it; make the link a note of its own, "
                          "or give it to the entry it belongs to" % (at["line"], doc))
    return mine


@_writer(1)
def remove(root, key, line, *, author):
    """Take an entry out that was never his: its line, its notes and its document's folder. The message holds every word
    removed. (ok, message, {document}: the folder's name, None when the entry had none)."""
    path, bom, lines, at, entries = _backlog_entry(root, key, line)
    if at["feature"]:
        raise Refused("the entry at line %d is promoted (%s); its feature owns it" % (at["line"], at["feature"]))
    last = _block_last(entries, [e for e in entries if e.get("parent") is None], at, lines)
    if any(e.get("parent") == at["key"] and at["line"] < e["line"] <= last for e in entries):
        raise Refused("the entry at line %d has boxes under it; close or remove those by hand first" % at["line"])
    said, gone = [_split_cr(ln)[0] for ln in lines[at["line"] - 1:last]], ""
    doc = _own_document(at, entries, lines, last)
    if doc:
        folder = os.path.join(os.path.dirname(path), "backlog", doc)
        if _isdir(folder):
            if _own_place(folder) != _inside(folder, _docs_home(root)):
                raise Refused("the document's folder %s is a link; a write never removes through one" % rel(folder, root))
            files, dirs = _under_folder(folder, root)
            for f in files:
                data = _bytes(f)
                said += ["", "%s:" % rel(f, root), data.decode("utf-8") if _is_text(data) else "(%d bytes, no text)" % len(data)]
                _step().remove(f)
            for d in dirs:
                _step().rmdir(d)
            gone = " and its document %s" % rel(folder, root)
    still = [lk["href"] for sb in at["sub_bullets"] if sb["text"].startswith(NAMES_FEATURE) for lk in sb["links"] if lk["kind"] == "feature"]
    was = list(lines)
    cr, terminated = _eol(lines)
    del lines[at["line"] - 1:last]
    _guard(root, path, was, lines, ())
    _write_raw(path, bom, _apply_eol(lines, cr, terminated))
    said += ["note: %s still names the entry; that line is changed there" % rel(os.path.normpath(os.path.join(os.path.dirname(path), h)), root) for h in still]
    return True, "\n".join(["wrote %s:%d: the entry%s is removed; the words removed:" % (rel(path, root), at["line"], gone)] + said), {"document": doc if gone else None}


def _is_text(data):
    try:
        return "\0" not in data.decode("utf-8")
    except UnicodeDecodeError:
        return False


def _under_folder(folder, root):
    """(every file, every folder deepest first, `folder` itself last) of a folder to remove; a link in it refuses the removal."""
    files, dirs = [], []
    for name in sorted(_listdir(folder)):
        p = os.path.join(folder, name)
        if os.path.islink(p) or not (_isfile(p) or _isdir(p)):
            raise Refused("%s is a link or no plain file; take it out by hand first" % rel(p, root))
        if _isdir(p):
            more = _under_folder(p, root)
            files, dirs = files + more[0], dirs + more[1]
        else:
            files.append(p)
    return files, dirs + [folder]


def _lane_paths(root, token, feature, axes):
    """(the folder a write must stay in, [the feature's path for each of the lane's keys `axes`]) for a registry
    token: the lane root, or the real folder of its declared docs root when the first path lies under it."""
    try:
        rows = said_status.read_lane_registry(root)[0]
    except Exception as e:
        raise Refused("the registry of CLAUDE.md is refused: %s" % clean(str(e), 120))
    hit = [lr for t, lr in rows if t == token]
    if not hit:
        raise Refused("no lane `%s` in the registry of %s" % (token, "CLAUDE.md"))
    lane_root = os.path.realpath(os.path.join(root, hit[0]))
    try:
        with open(os.path.join(lane_root, "CLAUDE.md"), encoding="utf-8-sig", errors="replace") as fh:
            block = said_status.lane_block_lines(fh.read())
    except OSError:
        block = None
    if not block:
        raise Refused("lane `%s` has no `## Lane` block" % token)
    out = []
    for axis in axes:
        v = said_status._block_key(block, axis)
        if not v or "<id>" not in v or v.startswith(("/", "~")) or ".." in v.split("/"):
            raise Refused("lane `%s` declares no usable SAID.%s (a path holding <id>)" % (token, axis))
        out.append(os.path.join(lane_root, v.replace("<id>", feature)).rstrip("/"))
    within = lane_root
    docs = docs_root_of(lane_root)
    if said_status._block_key(block, axes[0]).startswith(docs):  # a symlinked docs root is the lane's own choice
        within = os.path.realpath(os.path.join(lane_root, docs.rstrip("/")))
    return within, out


@_writer()
def promote(root, key, line, target_lane, feature, *, author):
    """Promote an entry's record to a feature of a registry lane: what the record folder holds moves straight into the
    lane's working dir for the feature and the folder goes; the entry goes `[+]`, its link becomes the feature link and
    names the document in its new place. (ok, message)."""
    token = _text(target_lane, "the lane token", 40)
    feature = _exact(feature, "the feature id", todo_md.is_feature_id)
    lane_root, (wdir, spec) = _lane_paths(root, token, feature, ("working", "feature-spec"))
    path, bom, lines, at, entries = _backlog_entry(root, key, line)
    if at["state"] == "done":
        raise Refused("the entry at line %d is done" % at["line"])
    if at["feature"]:
        raise Refused("the entry at line %d is already promoted (%s)" % (at["line"], at["feature"]))
    sb = next((s for s in at["sub_bullets"] if any(lk["kind"] == "record" for lk in s["links"])), None)
    src = os.path.join(os.path.dirname(path), "backlog", at["record"]) if at["record"] else None
    if sb is None or not src or not todo_md.record_folder(at["record"]) or at["record"] in (".", "..") \
            or "/" in at["record"] or "\\" in at["record"] or not _isdir(src):
        raise Refused("the entry at line %d has no record folder to promote" % at["line"])
    src = _inside(src, _docs_home(root))
    _within_before_write(wdir, lane_root)  # the deepest existing ancestor lies in the lane, before any write
    _under_folder(src, root)  # a link in it would point elsewhere from its new place
    names = sorted(_listdir(src))
    taken = [n for n in names if _lexists(os.path.join(wdir, n))]
    if taken:
        raise Refused("%s holds %s already; rename one of the two, then ask again" % (rel(wdir, root), ", ".join(taken)))
    href = os.path.relpath(spec, os.path.dirname(path)).replace(os.sep, "/")
    rel_b = rel(path, root)
    link = "[%s](%s)" % (feature, href)
    if "idea.md" in names:
        link += ", document [idea.md](%s)" % os.path.relpath(os.path.join(wdir, "idea.md"), os.path.dirname(path)).replace(os.sep, "/")
    did = ["wrote move %s -> %s" % (rel(os.path.join(src, n), root), rel(os.path.join(wdir, n), root)) for n in names]
    did.append("wrote %s:%d [%s] -> [+], the link becomes %s" % (rel_b, at["line"], at["state_char"], link))
    carry = at["priority"] if at["priority"] in PRIORITY_LETTERS else ""
    if carry and _isfile(spec):
        spec_path = _spec_in(spec, lane_root)
        set_feature_priority(root, spec_path, lane_root, carry)
        did.append("wrote %s head gets **Priority:** [#%s]" % (rel(spec_path, root), carry))
    elif carry:
        did.append("note: no spec at %s yet; set its priority there once it exists" % rel(spec, root))
    cr, terminated = _eol(lines)
    body, c = _split_cr(lines[at["line"] - 1])
    bx = todo_md.box_of(body)
    lines[at["line"] - 1] = _authored(body[:bx[3]] + "+" + body[bx[3] + 1:], author) + c
    sbody, sc = _split_cr(lines[sb["line"] - 1])
    ind = sbody[:len(sbody) - len(sbody.lstrip(" "))]
    end = "](backlog/%s/idea.md)" % at["record"]
    at_end = sbody.find(end)
    start = sbody.find("[", sbody.rfind("]", 0, at_end) + 1, at_end) if at_end > 0 else -1
    lines[sb["line"] - 1] = (sbody[:start] + link + sbody[at_end + len(end):] if start >= 0 else "%s- %s" % (ind, link)) + sc
    there = "](%s/" % os.path.relpath(wdir, os.path.dirname(path)).replace(os.sep, "/")
    for other in at["sub_bullets"]:  # a note that links another of the files follows it
        lines[other["line"] - 1] = lines[other["line"] - 1].replace("](backlog/%s/" % at["record"], there)
    _step().makedirs(wdir)
    _inside(wdir, lane_root)
    for n in names:
        _step().move(os.path.join(src, n), os.path.join(wdir, n))
    _step().rmdir(src)
    _write_raw(path, bom, _apply_eol(lines, cr, terminated))
    if "idea.md" in names:
        did.append("document: %s" % rel(os.path.join(wdir, "idea.md"), root))
    return True, "\n".join(did)


# ---------------------------------------------------------------- migrate

STAGE_TAGS = {"entry": "", "idea": "", "owed reply": "", "bugfix": "", "promoted": "", "done": "",
              "scoped": "scoped", "wip only": "wip", "resolved": "resolved"}  # a former stage word: dropped (derived now) or a tag
P_LETTERS = {"P1": "A", "P2": "B"}
PREVIEW_CAP = 40


def _former_stamp(word, line):
    """`20YY-MM-DD` for a former stamp word `@YYMMDD`, None for any other word; a stamp that is no day is refused."""
    if len(word) != 7 or word[0] != "@" or not word[1:].isdigit():
        return None
    try:
        day = datetime.date(2000 + int(word[1:3]), int(word[3:5]), int(word[5:7]))
    except ValueError:
        raise Refused("line %d: the stamp `[%s]` is no calendar day" % (line, word))
    return day.isoformat()


def _stamps_only(text, line):
    """`text` with each former stamp rewritten (the todo target's whole job)."""
    out, pos = [], 0
    for a, b, w in bracket_spans(text):
        day = _former_stamp(w, line)
        if day:
            out.append(text[pos:a] + "[" + day + "]")
            pos = b
    return "".join(out) + text[pos:]


def _entry_text(text, line):
    """One entry's text in grammar v2: stamps as dates, the P scale as A/B, a former stage word dropped or a tag."""
    out, pos, letter, tags, cut, lead_to = [], 0, "", [], False, 0
    for a, b, w in bracket_spans(text):
        day = _former_stamp(w, line)
        in_lead = not text[lead_to:a].strip()  # only brackets stand between the start and this one
        if day:
            out.append(text[pos:a] + "[" + day + "]")
        elif len(w) == 2 and w[0] in "Pp" and w[1].isdigit():
            if w.upper() not in P_LETTERS:
                raise Refused("line %d: the priority `[%s]` has no A, B or C (only P1 and P2 map)" % (line, w))
            if letter:
                raise Refused("line %d: two former priorities" % line)
            letter, cut = P_LETTERS[w.upper()], True
            out.append(text[pos:a])
        elif w.lower() in STAGE_TAGS and in_lead:
            if STAGE_TAGS[w.lower()]:
                tags.append(STAGE_TAGS[w.lower()])
            cut = True
            out.append(text[pos:a])
        else:
            continue
        pos = b
        lead_to = b if in_lead else lead_to
    out.append(text[pos:])
    new = "".join(out)
    if not cut and new == text:
        return text
    new = " ".join(todo_md.words_of(new))
    if letter:
        if todo_md.find_token(new):
            raise Refused("line %d: a former priority beside a `[#...]` priority" % line)
        sm = todo_md.find_stamp(new)
        new = (new[:sm[1]] + " [#%s]" % letter + new[sm[1]:]) if sm else "[#%s] %s" % (letter, new)
    have = new.split()
    for t in tags:
        if "#" + t not in have:
            new += " #" + t
            have.append("#" + t)
    return new.strip()


def _assign_ids(lines):
    """`lines` with an id on every entry line outside a fence: an id there stays, the former letter form
    (`@B` or `@T` and 13 digits) is written bare, the others get the migration time, one millisecond later on a clash."""
    entry = []
    fence, taken = False, set()
    for i, ln in enumerate(lines):
        if ln.startswith("```"):
            fence = not fence
        bx = None if fence else todo_md.box_of(ln)
        if bx and bx[1] in STATES:
            entry.append(i)
            taken.add(todo_md.trailing_id(ln))
    out = list(lines)
    for i in entry:
        if todo_md.trailing_id(out[i]):
            continue
        head, _, last = out[i].rpartition(" ")
        bare = "@" + last[2:]
        if last[:2] in ("@B", "@T") and todo_md.is_id(bare) and bare not in taken:
            out[i] = head + " " + bare
            taken.add(bare)
        else:
            ident = mint_id(taken)
            taken.add(ident)
            out[i] = out[i].rstrip() + " " + ident
    return out


def _assign_authors(lines, author):
    """`lines` with `author` written before the id of every entry line outside a fence that has no author word;
    a line with one, well-formed or not, stays as it is."""
    out, fence = list(lines), False
    for i, ln in enumerate(lines):
        if ln.startswith("```"):
            fence = not fence
            continue
        bx = None if fence else todo_md.box_of(ln)
        if bx and bx[1] in STATES and not any(todo_md.author_start(w) for w in todo_md.words_of(bx[2])):
            out[i] = _authored(ln, author)
    return out


def _at_current(bodies):
    """True when the file's frontmatter already names the current format."""
    end = _front_end(bodies) if bodies and bodies[0].strip() == "---" else None
    return end is not None and any(ln.partition(":")[0].strip() == "format" and ln.partition(":")[2].strip() == FORMAT for ln in bodies[1:end])


def _front_end(lines):
    """The index of the closing `---` of the frontmatter; the opening one is line 1."""
    for i in range(1, len(lines)):
        if lines[i].rstrip("\r").strip() == "---":
            return i
    return None


def _migrate_front(bodies, end):
    """The frontmatter (line, original line number) pairs in grammar v2: the former top-level key renamed `targets`, the `structure` block dropped,
    a rejected former `format` line replaced (the caller writes the current one first)."""
    front, has_targets, has_former, in_block = [], False, False, False
    for i in range(1, end):
        ln = bodies[i]
        if in_block and (not ln.strip() or ln.startswith((" ", "\t"))):
            continue
        in_block = False
        if ln.strip() and not ln.startswith((" ", "\t")) and not ln.lstrip().startswith("#"):
            key, _, val = ln.partition(":")
            low = key.strip().lower()
            if low == "format":
                if val.strip() == FORMAT:
                    raise Refused("the file is already at %s; migrate runs once" % FORMAT)
                if val.strip() not in FORMER_FORMATS:
                    raise Refused("line %d: a `format` key of `%s`; the former grammar has none" % (i + 1, clean(val.strip(), 40)))
                continue
            if low == "structure":
                in_block = True
                continue
            has_targets = has_targets or low == "targets"
            if low in FORMER_KEYS:
                has_former = True
                if val.strip():
                    raise Refused("line %d: `%s` carries a value; it is a map of `<name>: external`" % (i + 1, low))
                if has_targets:
                    raise Refused("line %d: `%s` beside `targets:`; merge them by hand" % (i + 1, low))
                ln = "targets:"
        front.append((ln, i + 1))
    if has_former and has_targets:
        raise Refused("the former top-level key beside `targets:` in the frontmatter; merge them by hand")
    return front


def _migrate_backlog_lines(bodies):
    """(new body lines, original line number per new line) for a former-grammar backlog; refuses what it cannot map."""
    end = _front_end(bodies)
    if not bodies or bodies[0].strip() != "---" or end is None:
        raise Refused("the file has no frontmatter, so it is not a backlog file (a todo file is `migrate todo`)")
    out, origin = ["---", "format: " + FORMAT], [1, 0]
    for ln, n in _migrate_front(bodies, end):
        out.append(ln)
        origin.append(n)
    out.append("---")
    origin.append(end + 1)
    in_group, in_fence = False, False
    for i in range(end + 1, len(bodies)):
        ln, n = bodies[i], i + 1
        new = ln
        if ln.startswith("```"):
            in_fence = not in_fence
        elif not in_fence:
            box = todo_md.box_of(ln)
            grp = todo_md.group_of(ln)
            if ln.startswith("# ") and ln[2:].strip():
                in_group = False
            elif grp:
                new, in_group = "## " + grp, True
            elif box:
                indent, st, text = box[:3]
                if in_group and indent != 2:
                    raise Refused("line %d: an entry at %d spaces under a group; entries sit 2 spaces under it (a column-0 entry after a group would join it)" % (n, indent))
                body = _entry_text(text, n)
                if in_group or body != text:
                    new = "- [%s] %s" % (st, body) if in_group or box[0] == 0 else ln[:len(ln) - len(ln.lstrip())] + "- [%s] %s" % (st, body)
            elif in_group and todo_md.sub_split(ln) and ln.startswith("  "):
                new = ln[2:]
        out.append(new)
        origin.append(n)
    return out, origin


def _migrate_todo_lines(bodies):
    """(new body lines, original line number per new line) for a todo file: the frontmatter with the version key,
    the todo format comment dropped, the stamps rewritten."""
    if bodies and bodies[0].strip() == "---":
        end = _front_end(bodies)
        if end is not None and any(ln.partition(":")[0].strip() == "format" and ln.partition(":")[2].strip() == FORMAT for ln in bodies[1:end]):
            raise Refused("the file is already at %s; migrate runs once" % FORMAT)
        raise Refused("the file has frontmatter, so it is a backlog file (that is `migrate backlog`)")
    out, origin, in_fence, i = ["---", "format: " + FORMAT, "---"], [0, 0, 0], False, 0
    while i < len(bodies):
        ln = bodies[i]
        if not in_fence and ln.startswith("<!-- todo format"):
            start = i
            while i < len(bodies) and "-->" not in bodies[i]:
                i += 1
            if i == len(bodies):
                raise Refused("line %d: the todo format comment never closes; close it by hand, then migrate" % (start + 1))
            i += 1
            if i < len(bodies) and not bodies[i].strip():
                i += 1
            continue
        if ln.startswith("```"):
            in_fence = not in_fence
        out.append(ln if in_fence else _stamps_only(ln, i + 1))
        origin.append(i + 1)
        i += 1
    return out, origin


@_writer(1)
def migrate(root, target, lane=None, file=None, full=False, *, author, plan=False):
    """Rewrite a former-grammar backlog (target `backlog`) to grammar v2, or a todo file's stamps (target `todo`),
    writing `author` on every entry line that has none; a file already at the current format gets the authors only.
    With `plan` it lists every line it would change. (ok, message, the numbers of the lines the plan lists)."""
    if target not in ("backlog", "todo"):
        raise Refused("the target is `backlog` or `todo`")
    if file is not None and target == "backlog":
        raise Refused("the backlog is one fixed file, %sbacklog.md; `file` is for a todo list" % docs_root_of(root))
    if file is not None:
        if not os.path.isabs(file) or os.path.realpath(file) != file:
            raise Refused("the file must be an absolute, physical path (no symlink in it)")
        path = _inside(file, root)
        own = os.path.join(root, docs_root_of(root), "backlog.md")
        if _isfile(path) and _isfile(own) and os.path.samefile(path, own):
            raise Refused("%s is the backlog; its target is `backlog`" % rel(path, root))
    elif target == "backlog":
        path = os.path.join(root, docs_root_of(root), "backlog.md")
    else:
        if lane is None:
            raise Refused("migrating a todo list needs its lane or its file")
        row = next((r for r in lane_rows(root) if r[0] == _text(lane, "the lane token", 40)), None)
        if row is None:
            raise Refused("no lane `%s` in the registry" % lane)
        path = os.path.join(row[1], docs_root_of(row[1]), "todo.md")
    if not _isfile(path):
        raise Refused("no %s file at %s" % (target, rel(path, root)))
    path = _inside(path, root)
    bom, lines = _read_raw(path)
    bodies = [_split_cr(ln)[0] for ln in lines]
    current = _at_current(bodies)
    if current:  # the format is already current: only the unauthored lines change
        new, origin = list(bodies), list(range(1, len(bodies) + 1))
    else:
        new, origin = (_migrate_backlog_lines if target == "backlog" else _migrate_todo_lines)(bodies)
        new = _assign_ids(new)
    new = _assign_authors(new, author)
    if current and new == bodies:
        return True, "same: %s is at %s and every entry line has an author; nothing to migrate" % (rel(path, root), FORMAT), []
    if target == "todo":
        ctx = lambda: _Ctx(Findings(), rel(path, root), (), os.path.dirname(path), root, "x")
        if len(said_todo.read_lane(bodies, ctx())[3]) != len(said_todo.read_lane(new, ctx())[3]):
            raise Refused("the migration would change the number of todo lines; fix the file by hand, then migrate")
    if target == "backlog":
        findings = Findings()
        read_backlog(root, docs_root_of(root), findings, path=path, lines=new)
        bad = sorted((f["line"], f["message"]) for f in findings.items if f["severity"] == "error" and f["file"] == rel(path, root))
        if bad:
            n = (origin[bad[0][0] - 1] if 0 < bad[0][0] <= len(origin) else 0) or bad[0][0]
            raise Refused("line %d: %s; fix it by hand, then migrate" % (n, bad[0][1]))
    rp = rel(path, root)
    changes = ["line %d: %s -> %s" % (origin[j], clean(bodies[origin[j] - 1], 100), clean(new[j], 100))
               for j in range(len(new)) if origin[j] and bodies[origin[j] - 1] != new[j]]
    kept = set(origin)
    removed = ["line %d: %s -> (removed)" % (n, clean(bodies[n - 1], 100)) for n in range(1, len(bodies) + 1) if n not in kept]
    what = ("already %s: the author %s on every entry line that has none" % (FORMAT, _author_word(author)) if current
            else "grammar %s, `format` key added, `structure` block dropped, ids, authors %s" % (FORMAT, _author_word(author)) if target == "backlog"
            else "`format` key added, todo format comment dropped, stamps, ids, authors %s" % _author_word(author))
    said = ["plan: migrate %s (%s)" % (rp, what)]
    shown = removed + changes  # every deletion is listed first, so a cap never hides one before a change
    said += ["plan: %s" % c for c in (shown if full else shown[:PREVIEW_CAP])]
    listed = [int(c.split(":", 1)[0][len("line "):]) for c in (shown if full else shown[:PREVIEW_CAP])]
    if not full and len(shown) > PREVIEW_CAP:
        hid_r = max(0, len(removed) - PREVIEW_CAP)
        said.append("plan: ... not shown: %d changed lines, %d removed lines (`full` shows the whole plan)" % (len(shown) - PREVIEW_CAP - hid_r, hid_r))
    ends = [ln[len(b):] for ln, b in zip(lines, bodies)]  # each line keeps its own ending; a new line takes the first one's
    out = [b + (ends[origin[j] - 1] if origin[j] else ends[0]) for j, b in enumerate(new[:-1])] + [new[-1] + ends[-1]]
    _write_raw(path, bom, out)
    if plan:
        return True, "\n".join(said), listed
    return True, "wrote migrate %s: %d lines changed, %d removed%s" % (rp, len(changes), len(removed), ", format " + FORMAT), listed


def _within_before_write(path, root):
    """Refuse unless the deepest existing ancestor of `path` resolves inside `root`."""
    probe = path
    while not _lexists(probe):
        parent = os.path.dirname(probe)
        if parent == probe:
            break
        probe = parent
    _inside(probe, root)


def _slug(path):
    return "".join(ch if ch.isascii() and ch.isalnum() else "-" for ch in os.path.realpath(os.path.abspath(path)))


def _store_folders(root):
    """The root and the folders above it up to its git toplevel (the root alone outside git), physical."""
    d = os.path.realpath(os.path.abspath(root))
    out, up = [d], d
    while not os.path.exists(os.path.join(up, ".git")):
        nxt = os.path.dirname(up)
        if nxt == up:
            return [d]  # no git toplevel: the root alone
        up = nxt
        out.append(up)
    return out


def _fold(text):
    return " ".join(str(text or "").split()).lower()


# --- whose message a row of the transcript is: his, unless a mark says it is someone else's ---

OWN_COMMAND = "/said:backlog"  # this skill's own slash command: its words are a message
SENT_BY_HAND = ("typed", "queued")  # labels of a person's prompt; none is needed
HOST_KEY, HOST_KEY_SINCE = "turnAttributionKey", (2, 1, 319)  # on what a host itself sends, and the first version seen to store it
PASTE = "<pasted_content"
CITATIONS, CITATIONS_END = "<assistant_citations>", "</assistant_citations>"
NOTE, NOTE_END = "<system-reminder>", "</system-reminder>"
OPENINGS = (("<bash-", "a shell command or its output"), ("<local-command-", "a local command's output"),
            ("<task-notification", "a notification"), ("<cross-session-message", "a message from another session"),
            ("Another Claude session sent a message", "a message from another session"),
            ("<agent-message", "a message from another agent"), ("Delegated task node:", "a delegated agent's report"),
            ("The thread you launched, [", "a host's note on another session"),
            ("Context handoff (", "a host's summary of the conversation"))  # rows stored as the user's, known by their opening


def paste_blocks(text):
    """[(start, content start, content end, end)] of the pasted blocks. A block opens at a tag that carries an id and
    closes only at the closing tag with the same id, else it runs to the end; a tag with no id, and one inside a block
    or inside the citations a host appends, is text."""
    out, i = [], 0
    while True:
        k = text.find(PASTE, i)
        if k < 0:
            return out
        c = text.find(CITATIONS, i, k)
        e = text.find(CITATIONS_END, c) if c >= 0 else -1
        if e >= 0:
            i = e
            continue
        g = text.find(">", k)
        head = text[k:g + 1] if g >= 0 else ""
        q = head.find('id="')
        pid = head[q + 4:head.find('"', q + 4)] if q >= 0 and head.find('"', q + 4) > 0 else None
        if not pid:
            i = k + len(PASTE)
            continue
        close = '</pasted_content id="%s">' % pid
        e = text.find(close, g + 1)
        if e < 0:
            return out + [(k, g + 1, len(text), len(text))]
        i = e + len(close)
        out.append((k, g + 1, e, i))


def outside_pastes(text):
    """The text, same length, each pasted block blanked by NULs: a tag or an opening line inside a paste is text."""
    out, i = [], 0
    for start, _, _, end in paste_blocks(text):
        out.append(text[i:start] + "\0" * (end - start))
        i = end
    return "".join(out) + text[i:]


def without_paste_tags(text):
    """The text with the tags of its pasted blocks dropped, and the line break each tag stands on; the content stays."""
    out, i = [], 0
    for start, a, b, end in paste_blocks(text):
        inner = text[a:b]
        inner = inner[1:] if inner.startswith("\n") else inner
        out.append(text[i:start] + (inner[:-1] if b < end and inner.endswith("\n") else inner))
        i = end
    return "".join(out) + text[i:]


def without_notes(text):
    """The text without the notes a hook put into it, each kept when it stands inside a paste."""
    at = 0
    while True:
        bare = outside_pastes(text)
        i = bare.find(NOTE, at)
        j = bare.find(NOTE_END, i) if i >= 0 else -1
        if j < 0:
            return text
        text, at = text[:i] + " " + text[j + len(NOTE_END):], i


def message_text(content):
    """The text of a message's content, or None when it holds a tool result or no text."""
    if isinstance(content, str):
        return content
    if not isinstance(content, list) or any(isinstance(x, dict) and x.get("type") == "tool_result" for x in content):
        return None
    parts = [x.get("text") or "" for x in content if isinstance(x, dict) and x.get("type") == "text"]
    return "\n".join(parts) if parts else None


def is_command(text):
    return "<command-name>" in text and text.lstrip().startswith(("<command-message>", "<command-name>"))


def own_command_words(text):
    """The words after this skill's own slash command, in either stored form (the host's tags, or the line as typed),
    else None. A tag or a command inside a paste is text."""
    bare = outside_pastes(text)
    if not is_command(bare):
        t = text.strip()
        return t[len(OWN_COMMAND):].strip() if t == OWN_COMMAND or t.startswith((OWN_COMMAND + " ", OWN_COMMAND + "\n")) else None
    open_, close, a, b = "<command-name>", "</command-name>", "<command-args>", "</command-args>"
    i = bare.find(open_)
    j = bare.find(close, i)
    if j < 0 or bare.count(open_) != 1 or bare[i + len(open_):j].strip() != OWN_COMMAND or bare.count(a) != 1:
        return None
    k = bare.find(a) + len(a)
    m = bare.find(b, k)
    m = m if m >= 0 else text.rfind(b, k)  # an unclosed paste runs over the closing tag
    return text[k:m].strip() if m >= 0 else None


def by_script(rec):
    """True for a prompt the record marks as a script's: a script's entry point, or an SDK source and no entry point."""
    entry = rec.get("entrypoint")
    return entry.startswith("sdk") if isinstance(entry, str) and entry else rec.get("promptSource") == "sdk"


def lacks_host_key(rec):
    """True for a prompt sent through the SDK under a host's entry point without the key a host's own messages carry: a
    program started inside a host session inherits that entry point. A record of an older version, or of none, says nothing."""
    entry = rec.get("entrypoint")
    if rec.get("type") != "user" or rec.get("promptSource") != "sdk" or not (isinstance(entry, str) and entry) or by_script(rec) or rec.get(HOST_KEY):
        return False
    version = str(rec.get("version") or "").split("-")[0].split(".")
    return all(x.isascii() and x.isdigit() for x in version) and tuple(int(x) for x in version) >= HOST_KEY_SINCE


def copied(rec):
    """True for a row a fork of the session copied: the copy loses the key, so whose it was stands in the original only."""
    return lacks_host_key(rec) and isinstance(rec.get("forkedFrom"), dict)


def names_an_agent(text):
    """True when a message opens with a host's line: a bracket that says an agent sent it, not the user."""
    line = text.lstrip().split("\n", 1)[0].lower()
    if not line.startswith("["):
        return False
    for words in ("not the user", "not by the user", "not from the user"):
        k = line.find(words)
        while k > 0:  # a thread title in the line may hold the words too
            if line[k + len(words):].lstrip(" .!").startswith("]") and "agent" in line[:k]:
                return True
            k = line.find(words, k + 1)
    return False


def opening_mark(text):
    """What a row is by the way it opens, when it is not a message, else None."""
    t = text.strip()
    if t.startswith("[Request interrupted by user") and t.endswith("]") and "\n" not in t:
        return "an interrupt notice"
    return next((what for start, what in OPENINGS if t.startswith(start)), None)


def split_citations(text):
    """(the message, [the quoted excerpts], whether it holds words of its own): pastes without their tags, and each
    `[<id>]` marker of a quoted reply followed by the comment on that quote when it carries one."""
    bare = outside_pastes(text)
    i = bare.find(CITATIONS)
    head, quotes = text, []
    end = bare.find(CITATIONS_END, i) if i >= 0 else -1
    body = text[i + len(CITATIONS):end if end >= 0 else len(text)] if i >= 0 else ""
    if "[" in body and "]" in body:  # else the tag is only named, and is text
        head = text[:i].rstrip()
        tail = text[end + len(CITATIONS_END):].strip() if end >= 0 else ""
        if tail:  # words typed after the block are his too
            head = "%s\n%s" % (head, tail) if head else tail
        try:
            items = json.loads(body[body.index("["):body.rindex("]") + 1])
        except (ValueError, RecursionError):
            items = []
        for x in items if isinstance(items, list) else []:
            c = x.get("citation") if isinstance(x, dict) else None
            if not isinstance(c, dict) or not isinstance(x.get("id"), str):
                continue
            mark = "[%s]" % x["id"]
            if isinstance(c.get("text"), str):
                quotes.append(c["text"].strip())
            if isinstance(c.get("comment"), str) and c["comment"].strip():
                k = outside_pastes(head).find(mark)
                k = k + len(mark) if k >= 0 else -1
                head = "%s %s%s" % (head[:k], c["comment"].strip(), head[k:]) if k >= 0 \
                    else "%s\n%s %s" % (head, mark, c["comment"].strip())
    own = any(not (w.startswith("[") and w.endswith("]")) for w in outside_pastes(head).split())
    message = without_paste_tags(head).strip()
    return message, quotes, own and bool(message)


def queued_message(rec):
    """The attachment of a row that holds a message queued while the assistant worked, else None."""
    a = rec.get("attachment")
    return a if rec.get("type") == "attachment" and isinstance(a, dict) and a.get("type") == "queued_command" else None


def not_his(rec, text, queued):
    """Why a row's text is not the operator's, by a mark in the record or the host's opening line; None when nothing
    marks it. A missing label is no mark, and nothing inside a paste is one."""
    held = queued or rec
    origin = held.get("origin")
    kind = origin.get("kind") if isinstance(origin, dict) else origin
    if rec.get("isSidechain"):
        return "part of a subagent's exchange"
    if rec.get("isCompactSummary"):
        return "a summary of the conversation"
    if kind == "peer":
        return "a message from another session"
    if kind == "task-notification" or queued and held.get("commandMode") == "task-notification":
        return "a notification"
    if origin is not None and kind != "human":
        return "a message of another origin"
    if rec.get("isMeta") or held.get("isMeta") or rec.get("promptSource") == "system" \
            or queued and held.get("commandMode") != "prompt":
        return "text the tool added"
    by_hand = kind == "human" and rec.get("promptSource") in SENT_BY_HAND
    if (by_script(rec) or lacks_host_key(rec) and not copied(rec)) and not by_hand:
        return "a prompt a script sent"
    bare = outside_pastes(text)
    if names_an_agent(bare):
        return "a message an agent sent, as its first line says"
    if is_command(bare):
        return None if own_command_words(text) else "a command, not a message"
    return None if by_hand else opening_mark(bare)


def read_message(rec):
    """(the operator's words, None), (another's text, the mark that says so) or (None, None) for a row with no message.
    The words are whole: pastes without their tags, the comments on quoted replies, never the quotes themselves; for
    this skill's own command, the words after it."""
    try:
        queued = queued_message(rec)
        if not queued and rec.get("type") != "user":
            return None, None
        t = message_text(queued.get("prompt") if queued else (rec.get("message") or {}).get("content"))
        if not queued and (t is None or rec.get("toolUseResult") is not None):
            return t or "", "a tool's result"
        if t is None:
            return None, None
        t = without_notes(t)
        if not t.strip():
            return t, "text the tool added"
        why = not_his(rec, t, queued)
        if why:
            return t, why
        words = own_command_words(t)
        message, _, own = split_citations(t if words is None else words)
        return message, None if own else "quoted text only, with no words of his"
    except (AttributeError, TypeError):  # a record of another shape
        return None, None


def message_ids(rec):
    """The ids a message is known by: a queued one is stored again as a row of its own, under the id it came from."""
    q = queued_message(rec) or {}
    return [x for x in (q.get("source_uuid"), rec.get("uuid")) if isinstance(x, str) and x]


def session_messages(rows):
    """[{ids, at, row, text, why}] of a session's rows in order, one item a message: a queued message and the row the
    host stored for it again are one."""
    out, queued, script = [], [], False
    for i, rec in enumerate(rows):
        text, why = read_message(rec) if isinstance(rec, dict) else (None, None)
        if text is None:
            continue
        q = queued_message(rec)
        if rec.get("promptSource") == "sdk" and why in (None, "a prompt a script sent"):
            script = lacks_host_key(rec) and not copied(rec)
        if q and script:  # a queued row never has the key: it is of whoever sent the prompt before it
            why = why or "a prompt a script sent"
        at = (q or {}).get("timestamp") or rec.get("timestamp") or ""
        m = {"ids": message_ids(rec), "at": at, "row": i, "text": text, "why": why}
        twin = None if q else next((x for x in queued if set(x["ids"]) & set(m["ids"]) or at and (x["at"], x["text"]) == (at, text)), None)
        if twin:
            twin["ids"] += [x for x in m["ids"] if x not in twin["ids"]]
            queued.remove(twin)
            continue
        out.append(m)
        if q:
            queued.append(m)
    return out


# --- what his word covers: an ask, a yes to a text he was shown, or a pick in a question ---

ASK_SESSIONS = 5  # his message is looked up in the newest session files of the store only
QUESTION_TOOL = "AskUserQuestion"
BASES = ("ask", "yes")
PRIORITY_WORDS = ("prior", "\u043f\u0440\u0438\u043e\u0440")  # the stems, English and Russian, a letter follows
REMOVE_WORDS = frozenset("remove removes removed removing removal delete deletes deleted deleting deletion drop drops dropped dropping".split())
REMOVE_STEMS = ("\u0443\u0434\u0430\u043b", "\u0443\u0431\u0435\u0440", "\u0443\u0431\u0440\u0430", "\u0443\u0431\u0438\u0440", "\u0441\u043d\u0435\u0441")
KEEP_WORDS, KEEP_STEMS = frozenset("keep keeps kept keeping leave leaves left stay stays".split()), ("\u043e\u0441\u0442\u0430\u0432", "\u043e\u0441\u0442\u0430\u0451")
OUT_WORDS = REMOVE_WORDS | frozenset("out move moves moved moving take takes taking taken cancel cancels canceled cancelled".split())
OUT_STEMS = REMOVE_STEMS + ("\u043f\u0435\u0440\u0435\u043d", "\u0432\u044b\u043d\u0435\u0441", "\u0432\u044b\u043d\u043e\u0441", "\u043e\u0442\u043c\u0435\u043d")
NOT_WORDS = ("not", "t", "never", "no", "without", "\u043d\u0435", "\u0431\u0435\u0437")
JOINT_WORDS = ("and", "or", "then", "\u0438", "\u0430", "\u0438\u043b\u0438")
ENTRY_WORDS = frozenset("both it them they entry entries \u043e\u0431\u0430 \u043e\u0431\u0435 \u0438\u0445 \u0435\u0433\u043e \u0435\u0451 \u0435\u0435 \u0437\u0430\u043f\u0438\u0441\u044c \u0437\u0430\u043f\u0438\u0441\u0438".split())  # words for the entries shown
THIS_WORDS = frozenset("this these \u044d\u0442\u043e \u044d\u0442\u0438 \u044d\u0442\u0443 \u044d\u0442\u043e\u0442".split())  # the same, when no noun follows
ALONE_WORDS = frozenset("one two is are was can should would be as now out off up for \u0434\u0432\u0435 \u043c\u043e\u0436\u043d\u043e \u0443\u0436\u0435".split())
PLAIN_WORDS = frozenset("i we you all becomes ll d would will can may could should shall want let ok to be so then yes no now and as down the state status mark marking propose suggest go ahead out off s ready two duplicate superseded obsolete of my draft set its \u043f\u0443\u043d\u043a\u0442 \u043f\u0443\u043d\u043a\u0442\u0430 \u043f\u0443\u043d\u043a\u0442\u044b \u0437\u0430\u043f\u0438\u0441\u0435\u0439 "
                        "\u0432\u0441\u0435 \u043e\u0442\u043c\u0435\u0447\u0430\u0435\u043c \u0441\u0442\u0430\u0432\u043b\u044e \u044f \u0434\u0430 \u043d\u0435\u0442 \u043b\u0438 \u043c\u043e\u0436\u043d\u043e \u043f\u0440\u0435\u0434\u043b\u0430\u0433\u0430\u044e \u0432 \u043a\u0430\u043a \u0441\u0442\u0430\u0442\u0443\u0441 \u043e\u0442\u043c\u0435\u0442\u043a\u0443 \u043e\u0442\u043c\u0435\u0447\u0430\u044e \u043e\u0442\u043c\u0435\u0447\u0443 \u043e\u0442\u043c\u0435\u0442\u0438\u0442\u044c".split())
KNOWN_WORDS = frozenset("do does did you me my your please happy still also already today tomorrow safely right away here there below above following good in on at with for fully completely both same been being has have had get got gets proposal recommendation would like just simply okay think am m are fine any objections time us let consider marked \u0441\u0435\u0439\u0447\u0430\u0441 \u0441\u0435\u0433\u043e\u0434\u043d\u044f \u0443\u0436\u0435 \u0442\u0435\u043f\u0435\u0440\u044c \u043a \u043d\u0430 \u0438\u0437 \u0441 \u0442\u043e\u0436\u0435 \u043f\u043e\u043b\u043d\u043e\u0441\u0442\u044c\u044e \u0433\u043e\u0442\u043e\u0432\u0430 \u0433\u043e\u0442\u043e\u0432\u043e \u0433\u043e\u0442\u043e\u0432 \u0433\u043e\u0442\u043e\u0432\u044b \u0431\u044b\u043b \u0431\u044b\u043b\u0430 \u0431\u044b\u043b\u043e \u0431\u044b\u0442\u044c \u0431\u044b \u043a\u0430\u043a \u043c\u043d\u0435 \u043c\u044b \u043c\u043e\u0436\u0435\u043c \u043c\u043e\u0433\u0443 \u043d\u0443\u0436\u043d\u043e \u043d\u0430\u0434\u043e \u0441\u0442\u043e\u0438\u0442 \u0434\u0430\u0432\u0430\u0439 \u0434\u0430\u0432\u0430\u0439\u0442\u0435 \u043f\u043e\u0440\u0430 \u043f\u0440\u0435\u0434\u043b\u0430\u0433\u0430\u0435\u043c \u0445\u043e\u0447\u0443".split())  # say how, when or where of a close, or name an entry
PLACE_WORDS = frozenset("idea ideas item items line lines row rows backlog list \u0431\u044d\u043a\u043b\u043e\u0433\u0435 \u0431\u044d\u043a\u043b\u043e\u0433\u0430 \u0431\u0435\u043a\u043b\u043e\u0433\u0435 \u0431\u0435\u043a\u043b\u043e\u0433\u0430 \u0441\u043f\u0438\u0441\u043a\u0435 \u0441\u0442\u0440\u043e\u043a\u0443 \u0441\u0442\u0440\u043e\u043a\u0430 \u0438\u0434\u0435\u044e \u0438\u0434\u0435\u044f \u043f\u0443\u043d\u043a\u0442".split())  # an entry or its place, only as `this item`, `in the backlog`
OTHER_WORDS = frozenset("proposal recommendation draft objections time".split())  # a thing, when it follows the closing word
SUBJECT_WORDS = frozenset("it they both this these entry entries".split())
WHEN_WORDS = frozenset("now today already off out ok okay as of".split())
BE_WORDS = frozenset("is are be was were been being s get gets got".split())
REASON_WORDS = frozenset("so because since after when once if while until before unless although though but \u043f\u043e\u044d\u0442\u043e\u043c\u0443 \u043f\u043e\u0442\u043e\u043c\u0443 \u0442\u0430\u043a \u0435\u0441\u043b\u0438 \u043a\u043e\u0433\u0434\u0430 \u0440\u0430\u0437 \u043f\u043e\u0441\u043b\u0435 \u043f\u043e\u043a\u0430 \u043f\u043e\u0441\u043a\u043e\u043b\u044c\u043a\u0443 \u0432\u0435\u0434\u044c \u043d\u043e".split())  # what follows, or leads up to, one is a reason
PRONOUNS = frozenset("it them \u0435\u0433\u043e \u0435\u0451 \u0435\u0435".split())
LABEL_WORDS = frozenset("new \u0441\u043e\u0441\u0442\u043e\u044f\u043d\u0438\u0435 state status change changes becomes action proposed proposal draft \u0441\u0442\u0430\u0442\u0443\u0441 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u0434\u0435\u0439\u0441\u0442\u0432\u0438\u0435 \u0441\u0442\u0430\u043d\u0435\u0442".split())
ACT_WORDS = frozenset("close closing tick ticking cancel canceling cancelling complete finish mark marking \u043e\u0442\u043c\u0435\u0447\u0430\u044e \u043e\u0442\u043c\u0435\u0447\u0443 \u043e\u0442\u043c\u0435\u0442\u0438\u0442\u044c".split())  # who says them offers to do it
ACT_STEMS = ("\u0437\u0430\u043a\u0440\u044b\u0432\u0430", "\u0437\u0430\u043a\u0440\u044b\u0442\u044c", "\u0437\u0430\u043a\u0440\u043e\u044e", "\u043e\u0442\u043c\u0435\u043d\u044f", "\u043e\u0442\u043c\u0435\u043d\u044e", "\u043e\u0442\u043c\u0435\u043d\u0438\u0442\u044c")
CHANGE_WORDS = frozenset("raise lower set put reword rename rewrite move add promote".split())
STATE_WORDS = frozenset("to as down the state status \u0432 \u043a\u0430\u043a \u0441\u0442\u0430\u0442\u0443\u0441 \u043e\u0442\u043c\u0435\u0442\u043a\u0443".split())
CHANGE_STEMS = ("\u043f\u043e\u0434\u043d\u044f", "\u043f\u043e\u0434\u043d\u0438\u043c", "\u043f\u043e\u0441\u0442\u0430\u0432", "\u043f\u0435\u0440\u0435\u0438\u043c", "\u043f\u0435\u0440\u0435\u043d\u0435\u0441", "\u0434\u043e\u0431\u0430\u0432")
NOTE_STEMS = ("note", "\u0437\u0430\u043c\u0435\u0442")
DOCUMENT_WORDS, DOCUMENT_STEMS = frozenset("document documents doc".split()), ("\u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442",)
QUOTES = (('"', '"'), ("`", "`"), ("\u201c", "\u201d"), ("\u00ab", "\u00bb"))
CLOSE_WORDS = frozenset("done close closes closed closing tick ticks ticked ticking complete completes completed completing finish finishes finished finishing "
                        "cancel cancels canceled cancelled canceling cancelling cancellation".split())  # one of them stands in a text that closes an entry
CLOSE_STEMS = ("\u0437\u0430\u043a\u0440", "\u0433\u043e\u0442\u043e\u0432", "\u0432\u044b\u043f\u043e\u043b\u043d", "\u0441\u0434\u0435\u043b\u0430\u043d", "\u043e\u0442\u043c\u0435\u043d")
MARKS = "*_`[]\\\"'|\u201c\u201d\u2018\u2019\u00ab\u00bb"  # Markdown and quotes: an edge of the words, never part of them
DRAFT = "show him the draft in this session and write after his yes"


def _no_ask(cause, step=DRAFT):
    return Refused("no operator ask: %s; next: %s" % (cause, step))


def _unlisted(line):
    """(the line without the Markdown marks it opens with, whether it is a list item, its indent)."""
    body, item = line.lstrip(), False
    indent = len(line) - len(body)
    while True:
        head, _, rest = body.partition(" ")
        number = len(head) > 1 and head[:-1].isdigit() and head[-1] in ".)"
        if not rest or not (head in ("-", "*", "+") or number or head.strip(">") == "" or head.strip("#") == "" and len(head) <= 6):
            return body, item, indent
        item, body = item or head in ("-", "*", "+") or number, rest.lstrip()


def _atoms(text):
    """(the words and signs of a text in order, the places among them where a line, a quote or a Markdown mark stands)."""
    atoms, edges = [], {0}
    for line in unicodedata.normalize("NFC", str(text)).split("\n"):
        edges.add(len(atoms))
        word = False
        for c in _unlisted(line)[0]:
            if c.isalnum():
                if word:
                    atoms[-1] += c
                else:
                    atoms.append(c)
            elif c in MARKS:
                edges.add(len(atoms))
            elif not c.isspace():
                atoms.append(c)
            word = c.isalnum()
    return atoms, edges | {len(atoms)}


def _find(text, words, whole=False, exact=False):
    """Where `words` stand in `text` (both from `_atoms`), or -1. `whole`: no other word touches them on either side,
    so a part of a longer line is not the line. `exact`: capitals count."""
    (hay, edges), (want, _) = text, words
    if not exact:
        hay, want = [x.lower() for x in hay], [x.lower() for x in want]
    n = len(want)
    for i in range(len(hay) - n + 1) if n else ():
        if hay[i:i + n] == want and (not whole or (i in edges or not hay[i - 1][0].isalnum())
                                     and (i + n in edges or not hay[i + n][0].isalnum())):
            return i
    return -1


def _named(text, name):
    """Whether a text names an id, a slug, a lane or a kind: its exact letters, and no part of a longer name."""
    name = str(name)
    at = text.find(name)
    while at >= 0:
        end = at + len(name)
        if not (at and (text[at - 1].isalnum() or text[at - 1] == "-")) and not text[end:end + 1].isalnum() \
                and not (text[end:end + 1] == "-" and text[end + 1:end + 2].isalnum()):
            return True
        at = text.find(name, at + 1)
    return False


def _is_id(name):
    return name[:1] == "@" and name[1:].isdigit()


def _says(text, whole, stems):
    """Whether a text holds one of the words `whole`, or a word that opens with one of `stems`."""
    words = "".join(c if c.isalnum() else " " for c in text.lower()).split()
    return any(w in whole or w.startswith(stems) for w in words)


def _run(words):
    """The end of a list of words that no sign breaks."""
    cut = max([i for i, w in enumerate(words) if not w[0].isalnum()], default=-1)
    return words[cut + 1:]


def _keeps(text):
    """Whether a part of a text says something else of an entry than its removal: it stays, it is closed, or a `not` stands close before the word."""
    a = [x.lower() for x in text[0]]
    return any(x in KEEP_WORDS or x in CLOSE_WORDS or x.startswith(KEEP_STEMS + CLOSE_STEMS)
               or any(w in NOT_WORDS for w in _run(a[max(0, i - 3):i])) and (x in REMOVE_WORDS or x.startswith(REMOVE_STEMS)) for i, x in enumerate(a))


def _removes(text):
    """Whether a part of a text says that something is removed, and nothing else of it."""
    return any(x.lower() in REMOVE_WORDS or x.lower().startswith(REMOVE_STEMS) for x in text[0]) and not _keeps(text)


def _closes(words, last=False):
    """What a part of a text, the atoms of it, says of an entry: True, a word for a close; False, it stays or a `not`
    stands close before the word; None, neither. The first of them decides, `cancelled, it stays in the file` closes; with
    `last`, the last one: `keep the notes and close` leads what closes."""
    a = [x.lower() for x in words]
    for i, x in list(enumerate(a))[::-1 if last else 1]:
        if x in KEEP_WORDS or x.startswith(KEEP_STEMS):
            return False
        if x in CLOSE_WORDS or x.startswith(CLOSE_STEMS):
            return not any(w in NOT_WORDS for w in _run(a[max(0, i - 3):i]))
    return None


def _stays(text):
    """Whether a part of a text says that something is kept where it is, or a `not` stands close before a word for taking it out."""
    a = [x.lower() for x in text[0]]
    return any(x in KEEP_WORDS or x.startswith(KEEP_STEMS) or any(w in NOT_WORDS for w in _run(a[max(0, i - 3):i])) and (x in OUT_WORDS or x.startswith(OUT_STEMS))
               for i, x in enumerate(a))


def _leaves(text):
    """Whether a part of a text says that something is taken out of where it stands, and nothing else of it."""
    return any(x.lower() in OUT_WORDS or x.lower().startswith(OUT_STEMS) for x in text[0]) and not _stays(text)


def _letters(text, his=False):
    """The priority letters a text names: `[#A]`, `priority A`, `to A`, a letter alone between signs or marks; in
    his own words (`his`) also a letter that ends its clause."""
    a, edges = text
    low, out = [x.lower() for x in a], set()
    for i, x in enumerate(a):
        ends = i + 1 >= len(a) or not a[i + 1][0].isalnum()
        if x in PRIORITY_LETTERS and (
                i and low[i - 1] in ("#", ":", "=", "to") or any(w.startswith(PRIORITY_WORDS) for w in low[max(0, i - 3):i])
                or ends and (his or i in edges or i and not a[i - 1][0].isalnum()) or low[i + 1:i + 3][-1:] == ["priority"]):
            out.add(x)
    return out


def _rows(text):
    """[(line, its indent, whether it is a list item, whether it is a heading)] of the lines of a text that are not blank."""
    out = []
    for line in text.split("\n"):
        if line.strip():
            body, item, at = _unlisted(line)
            out.append((line, at, item, not item and line.lstrip()[:1] == "#" and body != line.lstrip()))
    return out


def _tied(shown, names, others, wanted, other):
    """Whether the shown text gives the entry `names` what `wanted` looks for. The closest line that names one of its kind
    (`wanted`, or `other`) decides: the entry's own line, the lines under it up to the next entry of the call (`others`),
    then the lines that lead it. With none there, the whole text does, when it names one of the kind only."""
    rows, words = _rows(shown), [_atoms(n) for n in others]

    def place_of(line, wants):
        """[(start, end)] in the line of each of the words."""
        got = [(_find(line, w, whole=w[0][:1] != ["@"]), len(w[0])) for w in wants]
        return [(i, i + n) for i, n in got if i >= 0]

    def says(part):
        part = (part, {0, len(part)}) if isinstance(part, list) else part
        return True if wanted(part) else False if other(part) else None

    def lone(line):
        """The line without the words of any entry: they name no place and no letter."""
        a, edges = _atoms(line)
        a = list(a)
        for w in [_atoms(n) for n in names] + words:
            while place_of((a, edges), [w]):
                (x, y), = place_of((a, edges), [w])
                a[x:y] = ["\0"] * (y - x)
        return a, edges

    for k in reversed(range(len(rows))):
        line, indent, item, _ = rows[k]
        text = _atoms(line)
        mine = place_of(text, [_atoms(n) for n in names])
        if not mine:
            continue
        start, end = min(x for x, _ in mine), max(y for _, y in mine)
        rest, edges = lone(line)
        near = [p for p in place_of(text, words) if p[1] <= start or p[0] >= end]
        if near:  # several entries on one line: what leads the first one, else what follows this one up to the next, the first named
            got = says((rest[:start], {x for x in edges if x <= start})) if not any(p[1] <= start for p in near) else None
            if got is not None:
                return got
            stop = min([p[0] for p in near if p[0] >= end], default=len(rest))
            for n in range(end + 1, stop + 1):
                got = says((rest[end:n], {x - end for x in edges if end <= x <= n}))
                if got is not None:
                    return got
        else:
            got = says((rest, edges))
        if got is not None:
            return got
        for line2, at, item2, heading in rows[k + 1:]:
            if heading or place_of(_atoms(line2), words) or item and at <= indent:
                break
            got = says(lone(line2))
            if got is not None:
                return got
        passed = False
        for line2, at, item2, heading in reversed(rows[:k]):
            named = place_of(_atoms(line2), words)
            passed = passed or bool(named)
            if named or not heading and (item2 and not at < indent or at > indent or passed and not item):
                continue
            indent = min(at, indent)
            got = says(lone(line2))
            if got is not None:
                return got
    whole = lone(shown)
    return wanted(whole) and not other(whole)


def _speaks(clause, before, bare):
    """Whether a clause that says of a close, and names no entry, speaks of the entry shown. Every word of it must be a known
    one (`KNOWN_WORDS`): an unknown word may be another subject or object, so it refuses. A reason (`REASON_WORDS`) and what
    follows a pronoun the closing word acts on are not read. Then a word for the entry is enough, else the words of its
    sentence `before` it must be plain too, and a bare `Done.` does only after a label (`State: done`, `Both -> done`), or
    when the text shows the entry with nothing proposed of it (`bare`)."""
    a = [x.lower() for x in clause]
    closes = [i for i, x in enumerate(a) if _closes([x]) is not None]
    start = max([i + 1 for i, x in enumerate(a[:closes[0]]) if x in REASON_WORDS], default=0)
    first = closes[0] - start
    a = a[start:]
    a = a[:next((i for i in range(first + 1, len(a)) if a[i] in REASON_WORDS), len(a))]
    to = next((i for i in range(first + 1, len(a)) if a[i] in THIS_WORDS | ENTRY_WORDS), None)  # what the closing word acts on
    if to and a[to] in PRONOUNS:
        a = a[:to + 1]
    drop, lead = set(), lambda i: next((k for k in range(i - 1, -1, -1) if a[k] not in ("the", "my", "our")), -1)
    for i, x in enumerate(a):  # `this item`, `in the backlog` say no other thing; `the list` does
        if x in PLACE_WORDS and lead(i) >= 0 and a[lead(i)] in THIS_WORDS | {"both", "in", "on", "from", "\u0432", "\u0438\u0437"}:
            drop |= set(range(lead(i) + 1, i + 1))
    a, first = [x for i, x in enumerate(a) if i not in drop], first - sum(i < first for i in drop)
    plain = lambda x, more=frozenset(): not x[0].isalnum() or x in PLAIN_WORDS | KNOWN_WORDS | more or _closes([x]) is not None
    if not all(plain(x, THIS_WORDS | ENTRY_WORDS | ALONE_WORDS) for x in a) or a[first] == "closes" and not to:
        return False
    said = next((i for i, x in enumerate(a) if i >= first or x in ACT_WORDS or x.startswith(ACT_STEMS)), first)
    if any(x in OTHER_WORDS or x in ("state", "status") and i > first or x == "the" and a[i + 1:i + 2] not in ([w] for w in ("entry", "entries", "two", "state", "status")) for i, x in enumerate(a) if i > said):
        return False  # `close the proposal`, `it completes the draft`
    who = [i for i, x in enumerate(a[:first]) if x in SUBJECT_WORDS]
    if any(x in OTHER_WORDS and (who and i > who[0] or BE_WORDS & set(a[i:first]) and "to" not in a[i:first]) for i, x in enumerate(a[:first])):
        return False  # `they marked the draft done`, `the draft of it is complete`
    if who and not BE_WORDS & set(a) and not {"set", "want", "like", "consider"} & set(a[:who[0]]) and who[0] < said and (any(x[0].isalnum() and x not in WHEN_WORDS for x in a[first + 1:]) or "they" in a[:first] and a[first + 1:] or any(x not in PLAIN_WORDS | ALONE_WORDS | SUBJECT_WORDS | {"already", "now", "marked", ",", ":"} for x in a[who[0]:first])):
        return False  # `they closed it`: the word for the entry acts, it is not what is closed
    if any(x in ENTRY_WORDS or x in THIS_WORDS and (a[i + 1:i + 2] == [] or a[i + 1] in ALONE_WORDS or i + 2 == len(a) and _closes(a[i + 1:])) for i, x in enumerate(a)):
        return True
    act = any(x in ACT_WORDS or x.startswith(ACT_STEMS) for x in a)
    label = before[-1:] and not before[-1][0].isalnum() and before[-2:-1] and before[-2].lower() in LABEL_WORDS | ENTRY_WORDS
    return all(plain(x, THIS_WORDS) for x in a) and all(plain(x.lower(), LABEL_WORDS | ENTRY_WORDS) for x in before) and bool(act or label or bare and all((x in PLAIN_WORDS or x not in KNOWN_WORDS or _closes([x]) is not None) for x in a))


def _shown_closed(shown, names, others):
    """Whether the shown text says of the entry `names` that it is closed. A sentence that names it decides first, by the
    words that lead it or follow it, entries joined by `and` or a comma being one; then a line under it; then the heading
    over it; then a sentence that names it and proposes another change; then a clause with no name that speaks of the entry
    (`_speaks`). `others`: the names of the other entries."""
    wants = sorted([(_atoms(n)[0], "\0") for n in names] + [(_atoms(n)[0], "\1") for n in others], key=lambda w: -len(w[0]))
    own = head = lead = wide = at = apart = None
    used = seen = bare = False
    for line, indent, item, heading in _rows(shown):
        body, box = _unlisted(line)[0], None
        if body[:3].lower() in ("[x]", "[ ]"):
            body, box = body[3:], body[1:2] != " "
        a = _atoms(body.replace("[X]", "done").replace("[x]", "done"))[0]
        low = [x.lower() for x in a]
        for want, mark in wants:
            n, want = len(want), [x.lower() for x in want]
            for i in range(len(a) - n + 1) if n else ():
                if low[i:i + n] == want:
                    a[i:i + n] = low[i:i + n] = [mark] * n
        if not a:
            continue
        if not {"\0", "\1"} & set(a):
            if heading or a[-1:] == [":"] or not seen and len(a) <= 2 and a[-1][0].isalnum() or body[:2] == "**" == body.rstrip()[-2:]:
                says = _closes(a)
                if says is not None or used:
                    lead, used = says, False
                at = None
                continue
            if box is not None or low[:1] and low[0].startswith(NOTE_STEMS):
                continue
        elif "\0" in a:
            at, head = indent, lead
            own = True if box else own
        else:
            at = None if at is not None and indent <= at else at
        used = used or "\0" in a or "\1" in a
        ends = [i for i, x in enumerate(a) if x in (".", "?", "!", ";")]
        for x, y in zip([0] + [i + 1 for i in ends], ends + [len(a)]):
            part, sign = a[x:y], a[y:y + 1]
            runs = []  # [first, last + 1, whether the entry is in it] of the entries, the joined ones as one
            for i, w in enumerate(part):
                if w in ("\0", "\1"):
                    gap = part[runs[-1][1]:i] if runs else [":"]
                    if all(g in (",", "/", "&", "(", ")") or g.lower() in JOINT_WORDS + ("also", "plus", "as", "well", "the", "entry", "\u0437\u0430\u043f\u0438\u0441\u044c") for g in gap):
                        runs[-1][1:] = [i + 1, runs[-1][2] or w == "\0"]
                    else:
                        runs.append([i, i + 1, w == "\0"])
            joint = lambda i, j, none: max([k for k in range(i, j) if not part[k][0].isalnum() or part[k].lower() in JOINT_WORDS], default=none)
            for k, (first, last, mine) in enumerate(runs):
                if mine:
                    change = any(w.lower() in CHANGE_WORDS or w.lower().startswith(CHANGE_STEMS) for w in part[joint(0, first, -1) + 1:first])
                    says = _closes(part[joint(runs[k - 1][1], first, first) if k else 0:first], last=True)
                    if says is None:
                        after = part[last:joint(last, runs[k + 1][0], last) if k + 1 < len(runs) else len(part)]
                        says = _closes(after)
                        if says and change:  # `raise it to A and close it` closes, `set it to done` too, `raise it, now that the log is done` does not
                            says = any(_closes(after[n:n + 1]) and (after[n - 1].lower() in JOINT_WORDS or {w.lower() for w in after[:n]} <= PLAIN_WORDS) for n in range(1, len(after))) or None
                    if says is None and change:
                        apart = False
                    own = own if says is None else says
            if runs:
                if any(mine for _, _, mine in runs):
                    seen, bare = True, sign != ["?"] and all(w in ("\0", "\1") or not w[0].isalnum() or w.isdigit() or w.lower() in ENTRY_WORDS for w in part)
                continue
            bare = bare and not (item and _closes(part) is None and part and part[0].lower() not in ("added", "by", "created", "updated"))
            if at is not None and indent > at:
                own = _closes(part) if own is None else own
                continue
            cuts = [i for i, w in enumerate(part) if not w[0].isalnum() or w.lower() in JOINT_WORDS]
            for i, j in zip([0] + [n + 1 for n in cuts], cuts + [len(part)]):
                says = _closes(part[i:j])
                if says is not None and _speaks(part[i:j], part[:i], seen and bare):
                    wide = wide or says
    return bool(next((x for x in (own, head, apart, wide) if x is not None), None))


def _position(text, names, to):
    """Whether a text gives the place `to` in an order: `to 2`, `position 2`, `2nd`, or the entry as item 2 of a list."""
    for line in text.split("\n"):
        a = [x.lower() for x in _atoms(line)[0]]
        for i, x in enumerate(a):
            if x in ("%d%s" % (to, e) for e in ("st", "nd", "rd", "th")) or x == str(to) and (
                    i and (a[i - 1] in ("to", "#", ":", "\u043d\u0430", "\u2192", ">") or a[i - 1].startswith(("position", "place", "number", "\u043c\u0435\u0441\u0442", "\u043f\u043e\u0437\u0438\u0446")))
                    or any(w.startswith(("place", "position", "\u043c\u0435\u0441\u0442", "\u043f\u043e\u0437\u0438\u0446")) for w in a[i + 1:i + 4])):
                return True
        if line.lstrip().startswith(("%d." % to, "%d)" % to)) and any(_find(_atoms(line), _atoms(n)) >= 0 for n in names):
            return True
    return False


def _unshown(root, writes, shown, said):
    """The first thing the call writes that stands neither in the text he was shown nor in his own words, else None.
    `writes`: [(operation, [the entry's words, its id], whether the call made the entry, the writer's result)]."""
    text, his = _atoms(shown), _atoms(said)
    has = lambda x, whole=True: _find(text, _atoms(x), whole) >= 0 or _find(his, _atoms(x)) >= 0
    named = lambda x: _named(shown, x) or _named(said, x)
    places = [c for sec in read_backlog(root, docs_root_of(root), Findings())["sections"] for tp in [None] + sec["topics"]
              for u in [None] + (tp["subtopics"] if tp else []) for c in [[x["title"] for x in (sec, tp, u) if x]]]
    for o, names, made, out in writes:
        others = [x for _, n, _, _ in writes if n and n[0] != (names or [None])[0] for x in n]
        if names and not made and not any(named(n) if _is_id(n) else has(n) for n in names):
            return "the entry `%s`" % names[0]
        other = o.get("other") or {}
        for what in [o.get("text"), o.get("reason")] + (o.get("notes") or []) + [o.get(k) for k in DOC_PARTS] + list(other.values()) + [o.get("attach") and os.path.basename(o["attach"]), o.get("item")]:
            if what and not has(what):
                return "`%s`" % what
        if o["op"] in ("supersede", "note") and _find(his, _atoms(o["text"])) < 0:
            rest = [x for e in _open_list(root, o.get("lane"))[2] for x in (e["text"], e["id"]) if x and x not in names]
            of, at, holds = [], None, lambda ln, n: _find(_atoms(ln), _atoms(n), whole=not _is_id(n)) >= 0
            for ln, indent, _, _ in _rows(shown):  # whose line shows the new words: the entry it names, else the one it stands under
                bare = ln.replace(o["text"], "")
                if any(holds(bare, n) for n in names + rest):
                    at = (indent, any(holds(bare, n) for n in names))
                elif at and indent <= at[0]:
                    at = None
                if holds(ln, o["text"]):
                    of.append(at is None or at[1])
            if of and not any(of):
                return "`%s` for `%s`" % (o["text"], names[0])
        for what in [o.get("slug"), o.get("feature"), o.get("kind"), o.get("task")]:
            if what and not named(what):
                return "`%s`" % what
        if o["op"] == "add" and o.get("after"):
            by = next((e for e in _open_list(root, None)[2] if o["after"] in (e["key"], e["id"])), None)
            if not named(o["after"]) and not (by and has(by["text"])):
                return "the place under `%s` for `%s`" % (by["text"] if by else o["after"], names[0])
        elif o["op"] == "add":
            place = [o[k] for k in ("section", "topic", "subtopic") if o.get(k)]
            need = place if out[2].get("made") or sum(c[-1] == place[-1] for c in places) > 1 else place[-1:]
            wanted = lambda p: all(_find(p, _atoms(x)) >= 0 for x in need)
            rivals = {c[-1] for c in places} - set(place)
            if not wanted(his) and not _tied(shown, names, others, wanted, lambda p: any(_find(p, _atoms(x), exact=True) >= 0 for x in rivals)):
                return "the place `%s` for `%s`" % (", ".join(place), names[0])
            if out[2].get("file") and "backlog.md" not in shown + "\n" + said:
                return "the new file `%s`" % out[2]["file"]
        if o["op"] == "set-priority":
            letter = _check_letter(o["letter"])
            wanted = (lambda p: letter in _letters(p)) if letter else (lambda p: _find(p, _atoms("none")) >= 0)
            mine = letter in _letters(his, True) if letter else wanted(his)
            if not mine and not _tied(shown, names, others, wanted, lambda p: _letters(p) - {letter}):
                return "the priority %s for `%s`" % (letter or "none", names[0])
        if o.get("item") or o.get("task"):
            lines = [_unlisted(ln)[0] for ln in out[2].get("gone", []) if ln.strip()]
            for ln in lines:
                if not has(ln, False):
                    return "`%s`, which leaves %s" % (ln, o["feature"])
            what = o.get("item") or o["task"]
            if not (_leaves(his) and not _stays(his)) and not _tied(shown, lines + [what], others, _leaves, _stays):
                return "that `%s` leaves %s" % (what, o["feature"])
        if o["op"] == "promote" or o.get("feature"):
            row = next((r for r in lane_rows(root) if r[0] == o["lane"]), None)
            if not named(o["lane"]) and not (row and has(rel(row[1], root), False)):
                return "the lane `%s`" % o["lane"]
        if o["op"] == "move" and not (_position(shown, names, o["to"]) or _position(said, names, o["to"]) if "to" in o
                                      else named(o["before"]) or any(has(e["text"]) for e in _open_list(root, o.get("lane"))[2] if o["before"] in (e["key"], e["id"]))):
            return "the new position of `%s`" % names[0]
        if o["op"] == "done" and not _closes(his[0]):
            rest = [x for e in _open_list(root, o.get("lane"))[2] for x in (e["text"], e["id"]) if x and x not in names]
            if not _shown_closed(shown.replace(o.get("reason") or "\0", ""), names, rest):
                return "that `%s` is closed" % names[0]
        if o["op"] == "remove":
            if not _removes(his) and not _tied(shown, names, others, _removes, _keeps):
                return "that `%s` is removed" % names[0]
            doc = out[2]["document"]
            if doc and not named(doc) and not any(_says(x, DOCUMENT_WORDS, DOCUMENT_STEMS) for x in (shown, said)):
                return "that its document `%s` is removed too" % doc
        if o["op"] == "migrate":
            for x in [o["target"]] + ["line %d" % n for n in out[2]]:
                if not has(x, False):
                    return "`%s` of the plan" % x
    return None


def _without(text, label, labels):
    """A question with a label he did not pick taken out. The label stays inside a longer quoted title that names no other label."""
    out, at = "", 0
    while True:
        n = text.find(label, at)
        if n < 0:
            return out + text[at:]
        end, keep = n + len(label), False
        for a, b in QUOTES:
            if a == b and text.count(a, 0, n) % 2 == 0:
                continue
            i, j = text.rfind(a, 0, n), text.find(b, end)
            if 0 <= i < j and text.rfind(b, 0, n) <= i:
                span = text[i + 1:j]
                keep = keep or span.strip() != label and not any(x in span for x in labels if x not in label)
        out, at = out + text[at:n] + (label if keep else "..."), end


def dialog_answers(rec, by_uuid):
    """[{ids, at, text, why, shown, listed}] of an answer to the question tool, one item a question: `shown` is the question
    and the option he picked, `listed` whether his answer is an option and not words of his own."""
    res = rec.get("toolUseResult")
    if rec.get("type") != "user" or rec.get("isSidechain") or not isinstance(res, dict):
        return []
    qs, ans = res.get("questions"), res.get("answers")
    src = by_uuid.get(str(rec.get("sourceToolAssistantUUID"))) or {}
    parts = lambda r: [x for x in (r.get("message") or {}).get("content") or [] if isinstance(x, dict)]
    asks = {x.get("id") for x in parts(src) if x.get("type") == "tool_use" and x.get("name") == QUESTION_TOOL}
    if not isinstance(qs, list) or not isinstance(ans, dict) \
            or not any(x.get("type") == "tool_result" and x.get("tool_use_id") in asks for x in parts(rec)):
        return []
    out = []
    for n, q in enumerate(q for q in qs if isinstance(q, dict)):
        text = ans.get(q.get("question"))
        if not isinstance(text, str) or not text.strip():
            continue
        options = [o for o in q.get("options") or [] if isinstance(o, dict) and isinstance(o.get("label"), str) and o["label"]]
        picked = [o for o in options if o["label"] == text]
        left = text
        for o in sorted(options, key=lambda o: -len(o["label"])) if q.get("multiSelect") and not picked else []:
            if o["label"] in left:  # several picks come joined; the longest label first, so a part of one is no pick
                left = left.replace(o["label"], "", 1)
                picked.append(o)
        asked = q["question"]
        for o in options:  # a question that names its options shows only the one he picked
            if picked and o not in picked and len(o["label"]) > 3:
                asked = _without(asked, o["label"], [x["label"] for x in options])
        shown = [asked] + [str(o.get(k) or "") for o in picked for k in ("label", "description", "preview")]
        out.append({"ids": ["%s:%d" % (rec.get("uuid") or "", n)] if rec.get("uuid") else [], "at": rec.get("timestamp") or "", "text": text,
                    "why": None, "shown": "\n\n".join(shown), "listed": bool(picked)})
    return out


def _sent_while_working(m, rows):
    """True for a message that came while the assistant was still at work: queued, or an answer to its question."""
    return "listed" in m or bool(queued_message(rows[m["row"]])) or rows[m["row"]].get("promptSource") == "queued"


def _session(rows):
    """The messages of one session file, answers to questions included, each of his with `citable`: his latest one, and
    those he sent while the assistant was at work on it."""
    by_uuid = {r["uuid"]: r for r in rows if isinstance(r.get("uuid"), str)}
    out = session_messages(rows)
    for i, r in enumerate(rows):
        try:
            out += [dict(a, row=i) for a in dialog_answers(r, by_uuid)]
        except (AttributeError, TypeError):  # a record of another shape
            continue
    out.sort(key=lambda m: m["row"])
    now = True
    for m in reversed(out):
        m["citable"] = now and not m["why"] and not copied(rows[m["row"]])
        if now and not m["why"] and not _sent_while_working(m, rows):  # a copy is not cited, and still displaces what is older
            now = False
    return out


def _shown_before(rows, messages, m):
    """What he had before him: for an answer the question and its pick, else the assistant's text since his message before this one."""
    if "listed" in m:
        return m["shown"]
    start = max([x["row"] for x in messages if x["row"] < m["row"] and not x["why"] and "listed" not in x], default=-1)
    said = [message_text(r["message"].get("content")) for r in rows[start + 1:m["row"]]
            if r.get("type") == "assistant" and not r.get("isSidechain") and isinstance(r.get("message"), dict)]
    text = "\n\n".join(t for t in said if t)
    while "<!--" in text:  # a comment is not shown
        a, _, b = text.partition("<!--")
        text = a + b.partition("-->")[2]
    return text


def _cite(root, quote, basis, used):
    """[(his message, the text he was shown before it)] that `quote` cites, one item but for a dialog in which he gave the
    same answer to several questions: each of them, then all together. They stand in one of the ASK_SESSIONS newest session files of the
    root's Claude Code transcript store: <config>/projects/<slug>/*.jsonl, the slug of the root or of a folder above it
    up to its git toplevel; the cwd never counts. The newest file counts in which the words are his, the message his latest
    and used by no write; else the refusal names what the newest file with the words says."""
    want = _atoms(quote or "")
    if not str(quote or "").strip():
        raise _no_ask("no words of his are given", "pass --asked with the words of his message that asks for this or says yes to it; without one, " + DRAFT)
    if basis not in BASES:
        raise _no_ask("the basis is not named", "pass --basis ask when his message itself asks for this, --basis yes when it approves what you showed him")
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    files = []
    for d in _store_folders(root):
        files += glob.glob(os.path.join(glob.escape(os.path.join(base, "projects", _slug(d))), "*.jsonl"))

    def age(x):
        try:
            return -os.path.getmtime(x)
        except OSError:
            return 0

    fault = None
    for p in sorted(set(files), key=age)[:ASK_SESSIONS]:
        rows = []
        try:
            with open(p, encoding="utf-8", errors="replace") as h:
                for line in h:
                    try:
                        r = json.loads(line)
                    except (ValueError, RecursionError):
                        continue
                    if isinstance(r, dict):
                        rows.append(r)
        except OSError:
            continue
        messages = _session(rows)
        # words with no letter in them, a plus sign for one, are his only when they are his whole message
        hit = [m for m in reversed(messages) if (_find(_atoms(m["text"]), want) >= 0 if any(x[0].isalnum() for x in want[0])
                                                 else m["text"].strip() == quote.strip())]
        for m in hit:
            if m["citable"] and m["ids"] and all(_is_message_id(x) for x in m["ids"]) and not set(m["ids"]) & set(used):
                if m.get("listed") and basis == "ask":
                    raise _no_ask("he picked an option in a question, and a pick is a yes to what the question shows, not an ask",
                                  "pass --basis yes when the question showed the entry; else " + DRAFT)
                same = [x for x in hit if "listed" in m and x["row"] == m["row"] and not set(x["ids"]) & set(used)]
                return [(x, _shown_before(rows, messages, x)) for x in same or [m]] + ([(dict(
                    m, ids=sum([x["ids"] for x in same], [])), "\n\n".join(x["shown"] for x in same))] if len(same) > 1 else [])
        his = [m for m in hit if not m["why"]]
        if hit and not fault:
            fault = (_no_ask("already used: an earlier write used the message with these words, and one message is used by one write") if any(set(m["ids"]) & set(used) for m in his)
                     else _no_ask("the record gives the message with these words no id, so it could not be marked as used") if any(m["citable"] for m in his)
                     else _no_ask("these words are not in his latest message, and he has written since") if his
                     else _no_ask("these words are no message of his: they stand in %s" % hit[0]["why"]))
    raise fault or _no_ask("no message with these words is in the %d newest session records of this workspace" % ASK_SESSIONS,
                           "quote his last message word for word; when it is not on record, " + DRAFT)


# ---------------------------------------------------------------- one call: a list of operations, all or none

USED = "backlog.used"  # beside the backlog: the ids of the messages a write used, one a line


def _is_message_id(word):
    return isinstance(word, str) and 0 < len(word) <= 100 and all(c.isascii() and (c.isalnum() or c in "-_.:") for c in word)


def _used_files(root):
    """The used files of the root and of each folder above it whose session store counts: a message seen from both is one."""
    return [os.path.join(_docs_home(d), USED) for d in _store_folders(root)]


def _used_ids(root):
    """{used file: the ids in it} of the files there are. One that does not read is a refusal, never an empty list."""
    out = {}
    for path in _used_files(root):
        if not _lexists(path):
            continue
        try:
            ids = _bytes(_inside(path, os.path.dirname(path))).decode("ascii").replace("\r\n", "\n").split("\n")
        except (OSError, UnicodeDecodeError):
            ids = []
        if len(ids) < 2 or ids.pop() or not all(_is_message_id(x) for x in ids):
            raise Refused("%s does not read as a list of message ids, one a line; put it back as it was, then run the same command again"
                          % rel(path, root))
        out[path] = ids
    return out


def _mark_used(root, used, ids):
    """Add `ids` beside the root's backlog, beside each backlog above it, and at the topmost root, where a second root of the repo looks too."""
    step, files, n = _step(), _used_files(root), len(_step().todo)
    for d, path in zip(_store_folders(root), files):
        home = os.path.dirname(path)
        if path not in (files[0], files[-1]) and path not in used and not _isfile(os.path.join(home, "backlog.md")):
            continue
        if not _isdir(home) and _lexists(os.path.join(d, docs_root_of(d).rstrip("/"))):
            raise Refused("the docs folder %s of %s is a link to nothing, or no folder; mend it, then run the same command again" % (docs_root_of(d), rel(d, root)))
        step.makedirs(home)  # a workspace with a todo list only may have no docs folder yet
        had = used.get(path, [])
        _write_raw(path, False, had + [x for x in dict.fromkeys(ids) if x not in had] + [""])
    marks, rest = step.todo[n:], step.todo[:n]
    homes = [t for t in rest if t[0] == "mkdir" and any(_under(m[1], t[1]) for m in marks)]  # the docs folder this call makes for its file
    step.todo[:] = homes + marks + [t for t in rest if t not in homes]  # first on disk: a process killed half way leaves a used message, never one to use again


def _id_or_key(e):
    return e["id"] or e["key"]


ENTRY = ("entry", "line")
OPERATIONS = {  # name -> (the fields it needs, the fields it may have, the writer over (root, fields, entry, author))
    "add": (("text", "today"), ("section", "topic", "subtopic", "after", "make", "notes", "feature", "lane", "item", "task"),
            lambda r, o, e, by: add(r, o.get("section"), o.get("topic"), o.get("subtopic"), o["text"], o["today"], o.get("notes"), author=by,
                                    after=o.get("after"), make=o.get("make") is True, **{k: o.get(k) for k in ("feature", "lane", "item", "task")})),
    "record": (("entry", "kind", "slug") + DOC_PARTS, ("line", "attach", "other"),
               lambda r, o, e, by: record(r, e["key"], e["line"], o["kind"], o["slug"], o, author=by)),
    "note": (("entry", "text"), ("line", "kind", "slug", "attach", "other") + DOC_PARTS, lambda r, o, e, by: note(r, e["key"], e["line"], o["text"], o, author=by)),
    "supersede": (("entry", "text", "today"), ("line",), lambda r, o, e, by: supersede(r, e["key"], e["line"], o["text"], o["today"], author=by)),
    "done": (("entry",), ("line", "reason", "today"), lambda r, o, e, by: done(r, e["key"], e["line"], o.get("reason"), o.get("today"), author=by)),
    "remove": (("entry",), ("line",), lambda r, o, e, by: remove(r, e["key"], e["line"], author=by)),
    "promote": (("entry", "lane", "feature"), ("line",), lambda r, o, e, by: promote(r, e["key"], e["line"], o["lane"], o["feature"], author=by)),
    "set-priority": (("letter",), ENTRY + ("lane", "record"),
                     lambda r, o, e, by: set_priority(r, o["letter"], key=e and e["key"], line=e and e["line"], lane=o.get("lane"), record=o.get("record"), author=by)),
    "move": (("entry",), ("line", "lane", "to", "before"),
             lambda r, o, e, by: move_entry(r, e["key"], e["line"], lane=o.get("lane"), to=o.get("to"), before=o.get("before"), author=by)),
    "migrate": (("target",), ("lane", "file", "full", "plan"),
                lambda r, o, e, by: migrate(r, o["target"], lane=o.get("lane"), file=o.get("file"), full=o.get("full") is True, plan=o["plan"], author=by)),
}
OPERATIONS_CAP = 50


def _operations(ops, plan):
    """The list of operations, each with its known fields only and none missing."""
    if not isinstance(ops, list) or not ops or not all(isinstance(o, dict) for o in ops):
        raise Refused("the operations must be a JSON list of objects, each with its `op`")
    if len(ops) > OPERATIONS_CAP:
        raise Refused("%d operations; a call takes at most %d" % (len(ops), OPERATIONS_CAP))
    out = []
    for n, o in enumerate(ops, 1):
        name = o.get("op")
        if not isinstance(name, str) or name not in OPERATIONS:
            raise Refused("operation %d: `%s` is not one of %s" % (n, clean(str(name), 20), ", ".join(OPERATIONS)))
        needs, may, _ = OPERATIONS[name]
        lost, odd = [k for k in needs if o.get(k) is None], [k for k in o if k not in needs + may + ("op",) or k == "plan"]
        if lost or odd:
            raise Refused("operation %d (%s): %s" % (n, name, "no `%s`" % lost[0] if lost else "no such field `%s`" % clean(str(odd[0]), 20)))
        if o.get("entry") is not None and o.get("record") is not None:
            raise Refused("operation %d (%s): name the entry or the record folder, not both" % (n, name))
        if name == "add" and o.get("section") is None and o.get("after") is None:
            raise Refused("operation %d (add): no `section`, and no `after` that names the entry it goes under" % n)
        if name == "remove" and len(ops) > 1:
            raise Refused("operation %d (remove): a removal stands alone in its call, one entry a message" % n)
        if o.get("notes") is not None and not isinstance(o["notes"], list):
            raise Refused("operation %d (%s): `notes` must be a list" % (n, name))
        out.append(dict({k: v for k, v in o.items() if v is not None}, **({"plan": plan} if name == "migrate" else {})))
    return out


@_writer()
def write(root, ops, asked=None, basis=None, *, plan=False):
    """Run a list of operations as one write: all or none, on the operator's words `asked`, each message used once.
    `basis` says what the words are: `ask`, his message itself asks for this; `yes`, it approves what he was shown, and
    then everything the call writes must stand in that text or in his own words.
    `entry` names an entry by its id or key, or by the number of an earlier operation of the list. With `plan` it shows
    what would be written, writes nothing and uses nothing. (ok, message)."""
    ops, step = _operations(ops, plan), _step()
    used, said, touched, by, writes, words = {} if plan else _used_ids(root), [], {}, None, [], {}
    cites = [] if plan else _cite(root, asked, basis, [x for ids in used.values() for x in ids])
    lane_of = [o.get("lane") if o["op"] in ("move", "set-priority") else None for o in ops]

    def at_fault(n, e):
        return Refused("operation %d (%s): %s" % (n, ops[n - 1]["op"], e)) if len(ops) > 1 else e

    named = {}
    for n, o in enumerate(ops, 1):  # every entry is looked up, at the line given, before the first operation moves a line
        if isinstance(o.get("entry"), str):
            try:
                named[n] = _id_or_key(_pick(_open_list(root, lane_of[n - 1])[2], o["entry"], o.get("line")))
            except Refused as e:
                raise at_fault(n, e)
    for n, (o, lane) in enumerate(zip(ops, lane_of), 1):
        still = all(b["op"] in ("done", "set-priority", "supersede") for b in ops[:n - 1])  # no line has moved yet
        try:
            at = None
            if "entry" in o:
                who = named.get(n) or (touched.get(o["entry"]) if isinstance(o["entry"], int) and not isinstance(o["entry"], bool) else None)
                if not who or who[0] != lane and n not in named:
                    raise Refused("`entry` is an id, a key, or the number of an earlier operation on an entry")
                at = _pick(_open_list(root, lane)[2], who if n in named else who[1], o.get("line") if still else None)
            author = None if "record" in o else by or operator_name(root)  # a record's head names no author
            by = author or by
            out = OPERATIONS[o["op"]][2](root, o, at, author)
        except Refused as e:
            raise at_fault(n, e)
        said.append(out[1])
        if at or o["op"] == "add":
            entries = _open_list(root, lane)[2]
            line = at["line"] if o["op"] == "supersede" else out[2]["line"] if o["op"] == "add" else None
            touched[n] = (lane, _id_or_key(next(e for e in entries if e["line"] == line) if line else at))
        made = isinstance(o.get("entry"), int) or o["op"] == "add"
        words[n] = o["text"] if o["op"] == "add" else words[o["entry"]] if made else at and at["text"]
        names = [o["record"], o["record"].split("-", 2)[-1]] if "record" in o else [x for x in (words[n], at and at["id"]) if x]
        writes.append((o, names, made, out))
        words[n] = o["text"] if o["op"] == "supersede" else words[n]
    changed = bool(step.todo)
    cited = lost = None
    for cited, seen in cites:
        lost = _unshown(root, writes, seen, cited["text"]) if basis == "yes" else None
        if not lost:
            break
    if cited:
        if lost and not seen.strip():
            raise _no_ask("nothing was shown to him before this yes in its session")
        if lost and "listed" in cited:
            raise _no_ask("the question he answered does not show %s" % lost)
        if lost:
            raise _no_ask("the text he saw before his yes does not show %s" % lost,
                          "write what was shown; or show him the draft with it, each entry on a line of its own with its place and `priority A`, and write after his yes")
        said.append("basis: %s, his words: %s" % (basis, " ".join(asked.split())))
    if changed and cited:
        _mark_used(root, used, cited["ids"])
    text = "\n".join(said + _shown(root, list(dict.fromkeys(touched.values()))))
    if plan:
        text = "\n".join("plan: " + ln[len("wrote "):] if ln.startswith("wrote ") else ln for ln in text.split("\n"))
        if changed:
            text += "\n" + CONFIRM
    return True, text


def _shown(root, touched):
    """Each entry the call touched as it stands in the file: its place, its line, its notes, and the path of its document."""
    out = []
    for lane, who in touched:
        path, _, entries, containers = _open_list(root, lane)
        lines = _read_raw(path)[1]
        for at in [e for e in entries if who in (e["id"], e["key"])]:  # old lines with no id may share their words: all of them
            last = max([at["line"]] + [b["line"] for b in at["sub_bullets"]])
            out.append("%s:%d in %s" % (rel(path, root), at["line"], _container_of(containers, at)[0]))
            out += [ln.rstrip("\r") for ln in lines[at["line"] - 1:last] if ln.strip()]
            if at.get("record"):
                out.append("document: %s" % rel(os.path.join(os.path.dirname(path), "backlog", at["record"], "idea.md"), root))
    return out


def main(argv=None):
    try:
        return _main(argv)
    except OSError as e:  # an unreadable file is a refusal, never a traceback
        print("refused: cannot read %s: %s" % (clean(os.path.basename(e.filename or "a file"), 80), clean(e.strerror or type(e).__name__, 80)))
        return 2


CONFIRM = "confirm: nothing is written yet; run the same command without --plan"
CONFIRM_FILE = "confirm: nothing is written yet; write the same operations into the file again and run the command without --plan"
OPS_CAP = 1000000  # bytes of a file with operations


def _ops_text(root, path):
    """(the text of the file `path` with the operations, a note when it could not be taken away). The file is read once and
    removed at once, so none is left whatever becomes of the call. Only a file made for this goes: `backlog-ops.json` or
    `backlog-ops-<number>.json`, plain, the user's own, in the workspace or in the machine's temp folder, wherever the links of its path lead."""
    name = os.path.basename(path)
    shown = clean(path.encode("utf-8", "replace").decode(), 200)
    number = name[len("backlog-ops-"):-len(".json")]
    if name != "backlog-ops.json" and not (name.startswith("backlog-ops-") and number.isascii() and number.isdigit()):
        raise Refused("the operations stand in `%s`; put them into a new file `backlog-ops.json` in the working folder, the engine removes it" % shown)
    home = os.path.realpath(os.path.dirname(path) or ".")
    full = os.path.join(home, name)
    if not any(home == h or home.startswith(h.rstrip(os.sep) + os.sep) for h in [os.path.realpath(d) for d in (root, tempfile.gettempdir(), "/tmp")]):
        raise Refused("the file `%s` stands outside the workspace and the temp folder; put it into the working folder" % shown)
    if not os.path.lexists(full):
        raise Refused("no file `%s`; write the operations into it first, a file is read once and removed" % shown)
    at = os.lstat(full)
    if not stat.S_ISREG(at.st_mode) or at.st_nlink > 1 or hasattr(os, "getuid") and at.st_uid != os.getuid():
        raise Refused("`%s` is a link, no plain file or another user's; write the operations into a new file" % shown)
    raw, bad, note = b"", "", ""
    try:
        with os.fdopen(os.open(full, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)), "rb") as fh:
            raw = fh.read(OPS_CAP + 1)
    except OSError as e:
        bad = "cannot read `%s`: %s" % (shown, clean(e.strerror or type(e).__name__, 80))
    try:
        os.unlink(full)
    except OSError as e:
        note = "\nnote: `%s` could not be removed (%s); remove it" % (shown, clean(e.strerror or type(e).__name__, 80))
    if len(raw) > OPS_CAP:
        bad = "`%s` is over %d bytes" % (shown, OPS_CAP)
    if bad:
        raise Refused(bad + note)
    return raw.decode("utf-8-sig", "replace"), note


WRITE_HELP = "one write: a list of operations, all or none, on the operator's words"


def _write_epilog():
    rows = ["operations (a JSON list of objects; `?` marks a field that may be left out):"]
    for name, (needs, may, _) in OPERATIONS.items():
        rows.append('  {"op": "%s"} with %s' % (name, ", ".join(list(needs) + [k + "?" for k in may if k != "plan"])))
    rows.append("`entry` is an entry's id or key (from --json), or the number of an earlier operation of the list; `line` is checked when given.")
    return "\n".join(rows)


def _main(argv=None):
    ap = argparse.ArgumentParser(description="read the backlog file and the registry lanes' todo files by their grammars; "
                                 "`lint` checks the backlog; `write` writes")
    ap.add_argument("--root", default=".", help="the root whose <docs-root>backlog.md is read (default: the current directory)")
    ap.add_argument("--json", action="store_true", help="print the data as JSON")
    ap.add_argument("--board", choices=["backlog", "todo"], help="print a board's view model (the page's numbers): `backlog`, by stage and by priority; `todo`, one tab per lane with a todo file")
    sub = ap.add_subparsers(dest="cmd")
    li = sub.add_parser("lint", help="check the backlog against its frontmatter grammar plus the priority grammar; writes nothing")
    li.add_argument("--json", action="store_true", dest="lint_json", help="print the findings as JSON")
    wr = sub.add_parser("write", help=WRITE_HELP, description=WRITE_HELP, epilog=_write_epilog(), formatter_class=argparse.RawDescriptionHelpFormatter)
    wr.add_argument("--ops", required=True, help="the file with the operations, `backlog-ops.json` in the working folder: read once and removed; or `-` for standard input, or the JSON itself")
    wr.add_argument("--asked", help="words of his latest message, word for word; `yes` alone is enough when that is what he wrote")
    wr.add_argument("--basis", help="what the words are: `ask` when his message itself asks for this, `yes` when it approves what you showed him just before it")
    wr.add_argument("--plan", action="store_true", help="show what would be written; writes nothing and uses no message")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if a.cmd == "write":
        note, filed = "", a.ops.endswith(".json")
        try:
            text, note = _ops_text(a.root, a.ops) if filed else (sys.stdin.read() if a.ops == "-" else a.ops, "")
            ops = json.loads(text)
        except Refused as e:
            print("refused: %s" % e)
            return 2
        except (ValueError, RecursionError) as e:
            print("refused: the operations are not JSON: %s%s" % (clean(str(e), 120), note))
            return 2
        ok, msg = write(a.root, ops, asked=a.asked, basis=a.basis, plan=a.plan)
        print((msg.replace(CONFIRM, CONFIRM_FILE) if filed else msg) + note)
        return 0 if ok else 2 if msg.startswith("refused:") else 3
    if a.cmd == "lint":
        data, code = lint(a.root)
        print(json.dumps(data, indent=1, ensure_ascii=True) if (a.json or a.lint_json) else render_lint(data))
        return code
    data = read_all(a.root)
    if a.board == "backlog":
        view = board_view(data)
        print(json.dumps(view, indent=1, ensure_ascii=True) if a.json else render_board_text(view))
        return 0
    if a.board == "todo":
        view = todo_view(data)
        print(json.dumps(view, indent=1, ensure_ascii=True) if a.json else render_todo_text(view))
        return 0
    if a.json:
        print(json.dumps(data, indent=1, ensure_ascii=True))
    else:
        print(render_text(data))
    return 0

if __name__ == "__main__":
    sys.exit(main())
