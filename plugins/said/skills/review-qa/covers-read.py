#!/usr/bin/env python3
"""Read every task's `**Covers:**` line, resolve each id. Read-only: it writes no file.

  covers-read.py --task-file <tasks.md> --root <lane-root> [--working <feature working dir>]
                 [--rulings <rulings.md>] [--todo <todo.md>]... [--backlog <backlog.md>]...
                 [--ledger <ledger.md>]... [--reviewer <feature-review verdict.md>] [--base <rev>]...

A task is a `## <id>: <title>` heading outside a code fence, the id letters, digits and hyphens in two or more
segments, the last all digits; its Covers line is the first `**Covers:**` line
before its first `### ` heading; its ids are separated by `, ` (`none` names none; an empty line is `malformed`). Each id resolves as:
  REQ-..., R<digits>  a bullet of the feature spec's `## Requirements` that opens with the id, the whole id compared
  WR-<10 digits>[-<digits>]  a line of --rulings: live (pending, landed), superseded, rejected, or missing
  @<digits>           an entry id of a --todo or --backlog file (read with the board's todo-md reader)
  DL-<id>, CL-<id>    a --ledger line whose first word is the id (after list, heading and bold marks)
  <file>#<fragment>   the file under --root has a heading (indented at most 3 spaces) whose slug is the fragment
                      (lowercase, spaces to hyphens, other punctuation dropped) or a line whose first word is the
                      fragment. A file at the root shadows a same-named file in --working. A bare file name not at
                      the root names the one file of that name in --working, the declared `SAID.working:` folder of
                      the feature named by --working's last part, the `SAID.feature-spec:` folder (direct children)
                      or a `SAID.mounts:` folder (any depth); with none or two it is `missing`.
                      Without --working the root and the mounts are searched, and a bare name found in neither
                      is `missing`. A path is read from the root as written, `..` or absolute included, links
                      followed; a file that opens counts
A store whose flag is not given, or a --rulings path that is not a file, leaves its ids `unchecked`. A bare `R-` id, a control character or a space inside an id is `malformed`.
Output, one line each, every text shown as printable ASCII and capped:
  id: <task> <id> <resolution> [<detail>]
  matrix: <task> | covers: <id>=<resolution>, ... | rules-applied: <line> | reviewer: <id>=<verdict>, ...
  summary: <n> tasks, <n> ids, <n> live, <n> stale, <n> unchecked
  id: <file>:<line> <id> unknown nearest <defined id>   (before the summary, only with --base)
With --base, the commit before the feature in the lane's repo or in the docs repo (one each), every full id
`REQ-<origin>-<NN>-<words>` in the files changed since (uncommitted and untracked too) that no spec defines gets an
`unknown` line. Defined: it opens a requirement bullet of a file of the `SAID.feature-spec:` folder (not a task log, not
a template) or of <docs-root>specs/; a `dead-` or `retired-` one, where a spec names it. Silent: an id of an origin no
spec has that is like no defined one, a file under `runs/`, the working folder, a lane whose specs hold no full id.
A stale id (superseded, rejected, missing, malformed) is reported by its `id:` line and refuses nothing.
Exit: 0, or 2 on a usage or read error.
"""
import difflib
import glob
import importlib.util
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True  # read-only: no bytecode cache beside the scripts
HERE = os.path.dirname(os.path.abspath(__file__))
LABEL = "**Covers:**"
STALE = ("superseded", "rejected", "missing", "malformed")
LIVE_RULING = ("pending", "landed")
REQUIREMENT = re.compile(r"(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?[*_`\[]{0,3}"
                         r"(R\d+(?!\.?[A-Za-z0-9])|REQ(?:-[A-Za-z0-9]+)+(?![A-Za-z0-9-]|\.[A-Za-z0-9]))", re.ASCII)  # a bullet at the margin
NAMED = re.compile(r"(?<![\w-])REQ(?:-[A-Za-z0-9]+)+", re.ASCII)
FULL = re.compile(r"REQ-(.+?)-\d+-([A-Za-z].*)")  # origin, words
LIKE = 0.85  # how near an id of an unknown origin is to a defined one to be a slip


class ReadError(Exception):
    pass


def _rulings():
    spec = importlib.util.spec_from_file_location(
        "said_rulings_read", os.path.join(HERE, "..", "debrief", "rulings-read.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RULINGS = _rulings()  # the one reader of a rulings list's lines
shown = RULINGS.shown


def _board():
    board = os.path.normpath(os.path.join(HERE, "..", "board"))
    if board not in sys.path:
        sys.path.insert(0, board)


def _sibling(name):
    """A board module; a broken one is a read error."""
    _board()
    try:
        return importlib.import_module(name)
    except Exception as e:
        raise ReadError("cannot load %s: %s" % (name, shown(e, 120)))


def _said_todo():
    return _sibling("said_todo")


def read_lines(path):
    try:
        with open(path, encoding="utf-8-sig", newline="") as fh:
            text = fh.read()
    except (OSError, UnicodeDecodeError) as e:
        raise ReadError("cannot read %s: %s" % (shown(path, 200), shown(e, 120)))
    return [ln[:-1] if ln.endswith("\r") else ln for ln in text.split("\n")]


def fence(line):
    """(char, length, rest) of a fence line indented at most 3 spaces, else None."""
    s = line.lstrip(" ")
    if len(line) - len(s) > 3 or s[:3] not in ("```", "~~~"):
        return None
    n = len(s) - len(s.lstrip(s[0]))
    return s[0], n, s[n:].strip()


class Fences(object):
    """Tracks whether a line is inside a fenced code block; a fence closes on the same char, as long or longer."""

    def __init__(self):
        self.open = None

    def skip(self, line):
        f = fence(line)
        if self.open is None:
            if f:
                self.open = f[:2]
                return True
            return False
        if f and f[0] == self.open[0] and f[1] >= self.open[1] and not f[2]:
            self.open = None
        return True


def task_id(head):
    """The id of a `<id>: <title>` heading text, else None."""
    if ":" not in head:
        return None
    tid = head.split(":", 1)[0].strip()
    parts = tid.split("-")
    if len(parts) < 2 or not tid.isascii() or not all(p.isalnum() for p in parts) or not parts[-1].isdigit():
        return None
    return tid


def tasks(lines):
    """[(task_id, covers_value or None, rules_applied_line or None)] in file order."""
    out, cur, fences, in_fields, in_fix = [], None, Fences(), False, False
    for line in lines:
        if fences.skip(line):
            continue
        if line.startswith("## "):
            tid = task_id(line[3:].strip())
            if tid:
                cur = {"id": tid, "covers": None, "rules": None}
                out.append(cur)
                in_fields, in_fix = True, False
            else:
                cur = None
            continue
        if cur is None:
            continue
        if line.startswith("### "):
            in_fields = False
            in_fix = line[4:].strip() == "Fix"
            continue
        if in_fields and cur["covers"] is None and line.startswith(LABEL):
            cur["covers"] = line[len(LABEL):].strip()
        if in_fix and cur["rules"] is None:
            s = line.strip().lstrip("-* ").lstrip("`").strip()
            if s.startswith("Rules applied:"):
                cur["rules"] = s.rstrip("`").strip()[len("Rules applied:"):].strip()
    return [(t["id"], t["covers"], t["rules"]) for t in out]


def split_ids(value):
    if value is None or value == "none":
        return []
    return value.split(", ")


def slug(text):
    keep = []
    for c in text.strip().lower():
        if c.isalnum() or c == "-":
            keep.append(c)
        elif c == " ":
            keep.append("-")
    return "".join(keep)


def first_word(line):
    s = line.strip()
    while s and s[0] in "#|-*>`+ ":
        s = s[1:]
    for i, c in enumerate(s):
        if c in " |`*,:":
            return s[:i]
    return s


def requirement_ids(lines):
    """The ids that open a bullet under a `## Requirements` heading, fences and comments skipped."""
    ids, under, fences, comment = set(), False, Fences(), False
    for ln in lines:
        if comment:
            comment = "-->" not in ln
            continue
        if fences.skip(ln):
            continue
        if ln.lstrip().startswith("<!--"):
            comment = "-->" not in ln
            continue
        if ln.startswith("## "):
            under = "requirements" in ln.lower().replace(":", " ").split()
        m = under and REQUIREMENT.match(ln)
        if m:
            ids.add(m.group(1))
    return ids


def lane_key(root, name):
    return (_sibling("gate_record").lane_key(root, name) or "").split(" #")[0].strip().strip("`'\"")


def defined_ids(root):
    """The full ids the lane's specs define."""
    docs = os.path.join(root, lane_key(root, "docs-root") or "docs/")
    paths = glob.glob(os.path.join(glob.escape(docs), "specs", "**", "*.md"), recursive=True)
    key = lane_key(root, "feature-spec")
    if key:
        paths += glob.glob(os.path.join(glob.escape(root), key.replace("<id>", "*")))
    ids, retired = set(), set()
    for path in set(paths):
        if path.endswith(".tasks.md") or os.path.basename(path).startswith("template") or not os.path.isfile(path):
            continue
        lines = read_lines(path)
        ids.update(t for t in requirement_ids(lines) if FULL.fullmatch(t))
        for ln in lines:
            retired.update(t for t in NAMED.findall(ln) if FULL.fullmatch(t) and FULL.fullmatch(t).group(2).startswith(("dead-", "retired-")))
    return ids | retired if ids else ids


def git(tree, *args):
    try:
        return subprocess.run(["git", "-C", tree] + list(args), capture_output=True, stdin=subprocess.DEVNULL)
    except OSError as e:
        raise ReadError("cannot run git: %s" % shown(e, 120))


def changed_files(root, bases):
    """[(lane-relative name, path)] of the files changed since each base, in the repo that has it."""
    rel = (lane_key(root, "docs-root") or "docs/").rstrip("/")
    trees, seen = [], set()
    for prefix, tree in (("", root), (rel + "/", os.path.realpath(os.path.join(root, rel)))):
        top = git(tree, "rev-parse", "--show-toplevel").stdout.strip()
        if top and top not in seen:
            seen.add(top)
            trees.append((prefix, tree))
    out, found = [], set()
    for prefix, tree in trees:
        for base in bases:
            if git(tree, "rev-parse", "--verify", "--quiet", "--end-of-options", base + "^{commit}").returncode:
                continue
            found.add(base)
            for args in (("diff", "--name-only", "-z", "--relative", "--diff-filter=d", base, "--"),
                         ("ls-files", "-z", "--others", "--exclude-standard")):
                r = git(tree, *args)
                if r.returncode:
                    raise ReadError("git %s failed in %s" % (args[0], shown(tree, 200)))
                out += [(prefix + n, os.path.join(tree, n)) for n in map(os.fsdecode, r.stdout.split(b"\0")) if n]
    for base in bases:
        if base not in found:
            raise ReadError("--base %s is a commit of no repo of the lane" % shown(base, 60))
    return sorted(set(out))


def unknown_ids(root, working, bases):
    """One `id:` line for each place that names a full id no spec defines."""
    defined = defined_ids(root) if bases else set()
    if not defined:
        return []
    key = lane_key(root, "working").split("<id>")[0]
    skip = os.path.realpath(os.path.join(root, key)) if key else working
    origins, ordered, near, out = {FULL.fullmatch(t).group(1) for t in defined}, sorted(defined), {}, []
    for name, path in changed_files(root, bases):
        real = os.path.realpath(path)
        if os.path.islink(path) or not os.path.isfile(path) or "runs" in name.split("/")[:-1] \
                or skip and real.startswith(skip + os.sep):
            continue
        with open(path, "rb") as fh:
            data = fh.read()
        if b"\0" in data or b"REQ-" not in data:
            continue
        for n, line in enumerate(data.decode("utf-8", "replace").split("\n"), 1):
            for tok in dict.fromkeys(NAMED.findall(line)):
                m = FULL.fullmatch(tok)
                if not m or tok in defined:
                    continue
                if tok not in near:
                    near[tok] = difflib.get_close_matches(tok, ordered, 1, 0)[0]
                if m.group(1) in origins or difflib.SequenceMatcher(None, tok, near[tok]).ratio() >= LIKE:
                    out.append("id: %s:%d %s unknown nearest %s"
                               % (shown(name, 200), n, shown(tok, 120), shown(near[tok], 120)))
    return out


class Stores(object):
    def __init__(self, args):
        self.root = os.path.realpath(os.path.abspath(args["root"]))
        self.working = os.path.realpath(os.path.abspath(args["working"])) if args["working"] else None
        self.dirs = self._bare_dirs(args)
        self.rulings = self._rulings(args["rulings"])
        self.line_ids = self._line_ids(args["todo"], args["backlog"])
        self.ledger = self._ledger(args["ledger"])
        self.files = {}
        self.requirements = self._requirements(args)

    def _rulings(self, path):
        if path is None:
            return None
        path = os.path.abspath(path)
        if not os.path.isfile(path):
            return None
        try:
            entries, _broken = RULINGS.load_rulings([path])
        except RULINGS.ConfigError as e:
            raise ReadError(str(e))
        return {e["id"]: e for _p, _n, e in entries}

    def _requirements(self, args):
        """The `REQ-...` and `R<n>` ids of the spec's bullets under `## Requirements`, None with no spec. The spec is the file the
        `SAID.feature-spec:` key names for the feature (the last part of --working, else the log's stem), a slug
        after the id allowed when one file matches; without the key it is looked for beside the log."""
        log = os.path.abspath(args["task-file"])
        fid = os.path.basename(self.working) if self.working else os.path.basename(log).split(".")[0]
        key = lane_key(self.root, "feature-spec")
        spec = os.path.join(self.root, key.replace("<id>", fid)) if key else os.path.join(os.path.dirname(log), fid + ".md")
        if not os.path.isfile(spec):
            folder, stem = os.path.split(spec[:-len(".md")] if spec.endswith(".md") else spec)
            near = [n for n in (sorted(os.listdir(folder)) if os.path.isdir(folder) else [])
                    if n.startswith(stem + "-") and not n[len(stem) + 1].isdigit() and n.endswith(".md") and not n.endswith(".tasks.md")]
            if len(near) != 1:
                return None
            spec = os.path.join(folder, near[0])
        return requirement_ids(read_lines(spec))

    def _line_ids(self, todos, backlogs):
        if not todos and not backlogs:
            return None
        tm = _said_todo()

        class Ctx(object):
            lanes, token, rp = set(), "lane", ""

            def add(self, *a, **k):
                pass

        ids = set()
        for path, reader, at in [(p, tm.read_lane, 3) for p in todos] + [(p, tm.read_backlog, 4) for p in backlogs]:
            if not os.path.isfile(path):
                continue
            lines = [ln + "\n" for ln in read_lines(path)]
            ids.update(e["id"] for e in reader(lines, Ctx())[at] if e.get("id"))
        return ids

    def _ledger(self, paths):
        if not paths:
            return None
        words = set()
        for p in paths:
            if os.path.isfile(p):
                words.update(first_word(ln) for ln in read_lines(p))
        return words

    def _bare_dirs(self, args):
        """The folders a bare file name resolves in: the feature read's, plus --working (resolve() counts one file once)."""
        cite_check, said_status = _sibling("cite_check"), _sibling("said_status")
        if not self.working:
            return tuple(said_status._fr_cite_dirs(self.root))  # the mounts count without --working
        given = os.path.abspath(args["working"])
        dirs = list(said_status._fr_cite_dirs(self.root, os.path.basename(given)))
        for top, sub in ((os.path.abspath(args["root"]), given), (self.root, self.working)):
            rel = os.path.relpath(sub, top).replace(os.sep, "/")
            if rel != "." and cite_check.inside(rel):  # resolve() counts one physical file once
                dirs.append(rel)
        return tuple(dirs)

    def anchor_file(self, rel):
        """The real file a Covers path names (the feature read's rule), else (None, "missing")."""
        hit = _sibling("cite_check").resolve(self.root, rel, self.dirs)
        return (os.path.realpath(os.path.join(self.root, hit)), None) if hit else (None, "missing")

    def fragments(self, path):
        if path not in self.files:
            heads, words, fences = set(), set(), Fences()
            for ln in read_lines(path):
                if fences.skip(ln):
                    continue
                s = ln.lstrip(" ")
                if s.startswith("#") and len(ln) - len(s) <= 3:
                    level = len(s) - len(s.lstrip("#"))
                    if level <= 6 and s[level:level + 1] == " ":
                        heads.add(slug(s[level:]))
                words.add(first_word(ln))
            self.files[path] = (heads, words)
        return self.files[path]


def malformed(tok):
    if not tok:
        return "empty Covers line: write `none`"
    if tok.startswith("R-"):
        return "bare R- id: an earned rule, not a requirement"
    if not tok or any(ord(c) < 0x21 or ord(c) == 0x7f for c in tok) or "," in tok:
        return "control character, space or comma inside the id"
    return None


def resolve(tok, st):
    """(resolution, detail) of one Covers id."""
    why = malformed(tok)
    if why:
        return "malformed", why
    if RULINGS.ruling_id(tok):
        if st.rulings is None:
            return "unchecked", "no --rulings"
        e = st.rulings.get(tok)
        if e is None:
            return "missing", "no such ruling in the list"
        if e["status"] in LIVE_RULING:
            return "live", e["status"]
        if e["status"] == "superseded":
            return "superseded", "cite %s instead" % shown(e.get("arrow") or "its successor", 40)
        return "rejected", "the ruling was rejected"
    if tok[0] == "R" and tok[1:].isascii() and tok[1:].isdigit() or tok.startswith("REQ-") and "#" not in tok:
        if st.requirements is None:
            return "unchecked", "no spec found"
        return ("live", "") if tok in st.requirements else ("missing", "the spec has no such requirement")
    if tok.startswith("@") and tok[1:].isdigit() and tok[1:].isascii():
        if st.line_ids is None:
            return "unchecked", "no --todo or --backlog"
        return ("live", "") if tok in st.line_ids else ("missing", "no todo or backlog line has this id")
    if tok.startswith(("DL-", "CL-")) and len(tok) > 3:
        if st.ledger is None:
            return "unchecked", "no --ledger"
        return ("live", "") if tok in st.ledger else ("missing", "no ledger line has this id")
    if tok.count("#") == 1 and tok.split("#")[0] and tok.split("#")[1]:
        rel, frag = tok.split("#")
        path, _why = st.anchor_file(rel)
        if path is None:
            return "missing", "no such file"
        heads, words = st.fragments(path)
        if frag in heads or frag in words:
            return "live", ""
        return "missing", "no heading slug or line names this fragment"
    return "malformed", "unknown id class"


def reviewer_rows(path):
    """[(first-cell words, verdict word)] of the verdict file's table rows."""
    if path is None:
        return None
    rows = []
    for ln in read_lines(path):  # no row is closed by hand
        s = ln.strip()
        if not s.startswith("|") or set(s) <= set("|-: "):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 2:
            continue
        verdict = cells[-1].split(" ")[0] if cells[-1] else ""
        words = set(w.strip("`*,;:()") for w in cells[0].split(" "))
        rows.append((words, verdict))
    return rows


def parse_args(argv):
    args = {"task-file": None, "root": None, "working": None, "rulings": None, "reviewer": None,
            "todo": [], "backlog": [], "ledger": [], "base": []}
    i = 0
    while i < len(argv):
        k = argv[i]
        if not k.startswith("--") or k[2:] not in args or i + 1 >= len(argv):
            raise ReadError("usage: " + __doc__.strip().splitlines()[2].strip())
        v = argv[i + 1]
        if isinstance(args[k[2:]], list):
            args[k[2:]].append(v)
        else:
            args[k[2:]] = v
        i += 2
    if not args["task-file"] or not args["root"]:
        raise ReadError("usage: --task-file and --root are required")
    for k in ("task-file", "reviewer"):
        args[k] = os.path.abspath(args[k]) if args[k] else args[k]
    for k in ("todo", "backlog", "ledger"):
        args[k] = [os.path.abspath(p) for p in args[k]]
    return args


def main(argv):
    out = []  # buffered: a read error prints only the error line
    try:
        args = parse_args(argv)
        if not os.path.isdir(args["root"]):
            raise ReadError("not a directory: --root %s" % shown(args["root"], 200))
        st = Stores(args)
        found = tasks(read_lines(args["task-file"]))
        rev = reviewer_rows(args["reviewer"])
        n_ids = n_live = n_stale = n_unchecked = 0
        for task, covers, rules in found:
            cells, rcells = [], []
            for tok in split_ids(covers):
                res, detail = resolve(tok, st)
                label = shown(tok, 120) if tok else "(empty)"
                n_ids += 1
                n_live += res == "live"
                n_unchecked += res == "unchecked"
                out.append("id: %s %s %s%s" % (shown(task, 40), label, res, (" " + shown(detail)) if detail else ""))
                n_stale += res in STALE
                cells.append("%s=%s" % (label, res))
                if rev is not None:
                    hit = next((v for words, v in rev if tok and tok in words), "")
                    rcells.append("%s=%s" % (label, shown(hit, 40) if hit else "no row"))
            cov = "absent" if covers is None else (", ".join(cells) if cells else "none")
            reviewer = "not read" if rev is None else (", ".join(rcells) if rcells else "none")
            out.append("matrix: %s | covers: %s | rules-applied: %s | reviewer: %s"
                       % (shown(task, 40), cov, shown(rules, 200) if rules else "none", reviewer))
        out += unknown_ids(st.root, st.working, args["base"])
        out.append("summary: %d tasks, %d ids, %d live, %d stale, %d unchecked"
                   % (len(found), n_ids, n_live, n_stale, n_unchecked))
    except (ReadError, RULINGS.ConfigError, OSError) as e:
        print("error: %s" % shown(e, 300))
        return 2
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
