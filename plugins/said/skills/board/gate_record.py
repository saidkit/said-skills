#!/usr/bin/env python3
"""The feature's gate record, the Inspect record: its store identity, its rows, its rounds and its sign-off.

  gate_record.py check    --root <lane-root> --record <record> --reads <read>[,<read>...]
  gate_record.py round    --root <lane-root> --record <record> --matrix-from <file> [--set <key>=<value>]...
  gate_record.py report   --root <lane-root> --record <record>
  gate_record.py store    --root <lane-root> --record <record>
  gate_record.py stands   --root <lane-root> --record <record> --report <review-qa report>

Line grammar, one kind per line, read by a line parser:
  store: tree <sha256> [dirty <sha256>] | store: content <sha256>   first line; the store identity
  gate-recompute: <unit> exit=<n> <PASS|EXPECTED|FAIL> [ids]   rows of the current store (gate_recompute.sh)
  skill-doctor: <file> open-P1=<n> reviewer=<id> [base=<sha>] [file=<sha1>]  holds while its file has these bytes (gate_record_row.py)
  feature-review: <row>                                         the feature read's rows, kept across stores
  fr-target: <sha> <sha1> <PASS|FAIL> [<docs sha>]              the last filed feature read: its target commit, its verdict file digest and its verdict, kept across stores; on a lane whose docs root is a git repo of its own, the docs repo's HEAD at the filing (a `closes=<n>` at the end of an older line is read past)
  round: n=<k>, store=<identity>, <key>=<value>, ...            one per round, kept across stores
  matrix@<k>: <task> | covers: <c> | rules-applied: <r> | reviewer: <v>   round k's snapshot, kept across stores
An old first line `head: <sha>` reads as `git <sha>`, a form no current store has (the record reads gate owed once),
and is rewritten as `store:` at the next write; `head: none` matches no store. At a moved store the next write drops the gate-recompute rows and a skill-doctor row whose own file changed (or that names no digest); the feature read's rows, round and matrix lines stay. A line of a kind the record no longer has is read past and dropped at the next write.

identity: `tree <sha256>` where the physical lane root is in git (see identity()), else `content <sha256>` over every file under
  the lane's `SAID.mounts:` (the lane root when `none` or absent), by relative path and bytes, leaving out the
  `SAID.working:` tree, the record itself, feature specs and task logs, `.git` and `__pycache__`; a mount that is a file counts as that file; a
  symlink counts by its target text and is never followed. A mount that is missing, leaves the lane root or lies
  inside the working tree is a lane error.
  The dirty part counts every uncommitted file of those, whoever changed it: a verdict is never read past a change of
  the code it ran on. Whose file it is (whose()) only decides the `left out:` remark, never whether a recheck is owed.
feature read: its state is `owed` (no sound rows), `FAIL` (a FAIL row), else `current`; no commit, store, log, later
  task, spec or rule moves it.
check: `current` (exit 0); `gate owed` (exit 1) when the record is absent, or its store is not the current one (see release) and a
  read other than feature-review is named (an unreadable record is a read error, never overwritten);
  `Inspect owed: <read>, ...` (exit 1) when a named read has no well-formed rows at the current store. Reads:
  gate-recompute (its rows: `<unit> exit=<n> <status> ...`, `<unit> skip (<reason>)` or `<unit> skipped (not selected)`), matrix (the current store's round and its snapshot, every cell non-empty),
  feature-review (the state of the feature read is `current`; a FAIL state is `Inspect owed: feature-review FAIL`).
  A lane outside git has no diff to read: with no feature read on record it is a `remark:` line after `current`, never owed.
round: writes this store's round row and the snapshot from the `matrix: ` lines of --matrix-from (covers-read.py
  output; `-` reads stdin). The same store replaces its own round; a moved store appends round n+1. Keys:
  decisions, leaks, look, operator-min, rework-min, elapsed-min, tokens; a value is one token of printable ASCII
  without a comma or a space; a key not given is `-`.
report: the Inspect report, derived from the record and the lane's store, never written: the store, the check line
  over every read, each owed line, then each read and the skill-doctor rows with a status and their rows. A read the
  check names, a run that left a unit out, a FAIL row, an open P1 or a moved store reads owed, never current. Exit 0
  nothing owed, 1 something owed.
store: the `store: ` line of the lane as it stands now, for a report to keep; writes nothing.
stands: whether a report's checks ran on the lane as it stands: its last `store: ` line against the current store, read
  as check reads the record's (a release, a spec, a task log or the working dir moves nothing). `current` (exit 0) or
  `gate owed: <why>` (exit 1), also when the report holds no such line.
release: a record's store reads as the lane's current one over a release (version_only()): when every file the store
  counts that changed since the commit of the record's store, one of the last 20, is CHANGELOG.md with only `## [`
  headings, `[<label>]: <url>` link lines or blank lines changed, or a manifest or lock file of OWN_VERSION with only
  the version of the lane's own packages changed, the `## Lane` block is unchanged and the tree is clean. A moved file
  counts at both its paths.
A refused round value prints `refused: <why>` and writes nothing (exit 1); exit 2 = a usage, read or lane error
(`error: <why>`).
"""
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata

sys.dont_write_bytecode = True
ROW_KINDS = ("gate-recompute: ", "skill-doctor: ", "feature-review: ")  # a line of a removed kind is read past
ROUND_KEYS = ("decisions", "leaks", "look", "operator-min", "rework-min", "elapsed-min", "tokens")
READS = ("gate-recompute", "matrix", "feature-review")
STATUSES = ("PASS", "EXPECTED", "FAIL")


FR_MARKERS = ("reviewer-gate:", "verdict:", "goal:", "feature-review:", "feature review owed", "gate owed",
              "inspect owed", "store:", "gate-recompute:", "skill-doctor:", "round:", "matrix@", "operator-question-held")
FR_LINE_CAP = 300  # the validator's longest row is under 200 characters


FR_DECISIONS = "Uncovered decisions"  # group 2: the decisions no Covers line names
FR_GROUPS = (  # the six groups of a feature-review verdict and their table columns, in order; read by said_status too
    ("Covers", ("id", "requirement", "where built", "verdict")),
    (FR_DECISIONS, ("decision", "requirement", "where built", "verdict")),
    ("Uncovered requirements", ("requirement", "where built", "verdict")),
    ("Earned rules", ("rule", "evidence", "verdict")),
    ("Captures", ("item", "where built", "verdict")),
    ("Other defects", ("defect", "path:line", "verdict")),
)
FR_EDITORIAL = ("Editorial", ("attack or checklist row", "path:line", "finding", "fix shape", "verdict"))  # doc lane only


def fr_groups(doc=False):
    """The groups of a verdict, in order: the six on every lane, Editorial seventh on a doc lane."""
    return FR_GROUPS + ((FR_EDITORIAL,) if doc else ())


def fr_doc_lane(root):
    """True when the lane's `SAID.surface:` is doc: its verdict is review-doc-editorial-<id>.md with seven groups."""
    import said_status  # the engine's one lane-block reader; lazy: said_status imports this module
    return (said_status.lane_block_key(root, "surface") or "").strip().strip("`'\"") == "doc"


def fr_target(history):
    """(commit, verdict-file digest) on the record's `fr-target:` line (the last filed feature read), (None, None)
    without one."""
    for ln in history:
        m = re.fullmatch(r"fr-target: ([0-9a-f]{40}) ([0-9a-f]{40})( (?:PASS|FAIL)( [0-9a-f]{40})?)?( closes=\d+)?", ln)
        if m:
            return m.group(1), m.group(2)
    return None, None


def fr_verdict(history):
    """PASS or FAIL as the `fr-target:` line names it, None on a line written before the verdict was kept there."""
    for ln in history:
        m = re.fullmatch(r"fr-target: [0-9a-f]{40} [0-9a-f]{40} (PASS|FAIL)( [0-9a-f]{40})?( closes=\d+)?", ln)
        if m:
            return m.group(1)
    return None


def fr_docs(history):
    """The docs repo's commit the `fr-target:` line names, None on a line written without one."""
    for ln in history:
        m = re.fullmatch(r"fr-target: [0-9a-f]{40} [0-9a-f]{40} (?:PASS|FAIL) ([0-9a-f]{40})( closes=\d+)?", ln)
        if m:
            return m.group(1)
    return None


def file_digest(path):
    """The sha1 of a file's bytes, None when it does not open."""
    try:
        with open(path, "rb") as fh:
            return hashlib.sha1(fh.read()).hexdigest()
    except OSError:
        return None


def feature_review_problem(lines, doc=False):
    """Why these lines are not the validator's output (`said_status.py --feature-review`), or None: one verdict line
    `feature-review: verdict | PASS|FAIL | not-read=<n>` first, then for each group of fr_groups(doc) in order either one
    `feature-review: <group> | none` line or rows `feature-review: <group> | <id> | <PASS|FAIL|REMARK|NOT-READ|N/A> | <text>`,
    no control characters, and a verdict and a not-read count that agree with the rows."""
    if not lines or any(any(unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp") for c in ln) for ln in lines):
        return "no lines, or a control, format or line-break character in one"
    if any(len(ln) > FR_LINE_CAP for ln in lines):
        return "a line is longer than %d characters" % FR_LINE_CAP
    names = tuple(g for g, _cols in fr_groups(doc))
    if any(m in ln[len("feature-review: "):].lower() for ln in lines for m in FR_MARKERS):
        return "an authoritative marker in a row"
    head = lines[0].split(" | ")
    if len(head) != 3 or head[0] != "feature-review: verdict" or head[1] not in ("PASS", "FAIL") \
            or not head[2].startswith("not-read=") or not (head[2][9:].isascii() and head[2][9:].isdigit()):
        return "the first line is not a verdict line"
    fails = nots = 0
    seen = []
    for ln in lines[1:]:
        if not ln.startswith("feature-review: "):
            return "a line is not a feature-review line"
        cells = ln[len("feature-review: "):].split(" | ")
        if len(cells) == 2 and cells[1] == "none" and cells[0] in names:
            group = cells[0]
        elif len(cells) == 4 and cells[1].strip().lower() == "none":  # `none` is a line, not a row
            return "a `none` row in a group"
        elif len(cells) == 4 and cells[0] in names and cells[1] and cells[3] and cells[2] in (
                ("PASS", "FAIL", "REMARK", "NOT-READ", "N/A") if cells[0] == "Earned rules" else ("PASS", "FAIL", "REMARK", "NOT-READ")):
            group = cells[0]
            fails += cells[2] == "FAIL"
            nots += cells[2] == "NOT-READ"
        else:
            return "a line is not a group row"
        if not seen or seen[-1] != group:
            seen.append(group)
        elif group in [s for s in seen[:-1]]:
            return "group rows out of order"
    if tuple(seen) != names:
        return "the %d groups are not each present once, in order" % len(names)
    if head[1] == "PASS" and fails or head[1] == "FAIL" and not fails or int(head[2][9:]) != nots:
        return "the verdict or the not-read count disagrees with the rows"
    return None


class Error(Exception):
    pass


class Refused(Error):
    """A value the record does not take: exit 1, nothing written."""


class Moved(Refused):
    """The lane's store changed after the caller validated what it writes: nothing is written, the step is owed."""


def lane_key(root, name):
    """The value of `SAID.<name>:` in the lane's `## Lane` block, or None."""
    try:
        with open(os.path.join(root, "CLAUDE.md"), encoding="utf-8-sig") as fh:
            text = fh.read()
    except (OSError, UnicodeDecodeError):
        return None
    in_lane = False
    for line in text.split("\n"):
        if line.startswith("## "):
            in_lane = line[3:].strip().startswith("Lane")
            continue
        s = line.strip().lstrip("-* ").strip()
        if in_lane and s.startswith("SAID.%s:" % name):
            return s[len("SAID.%s:" % name):].strip()
    return None


def mount_list(value):
    """The `SAID.mounts:` list, read whole: `[a/, b/]`, `none` or absent (None) -> paths."""
    if value is None or value == "none":
        return []
    v = value.strip()
    if v.startswith("[") and v.endswith("]"):
        v = v[1:-1]
    return [m.strip() for m in v.split(",") if m.strip()]


def git_sha(phys):
    try:
        r = subprocess.run(["git", "-C", phys, "rev-parse", "HEAD"], capture_output=True, text=True)
    except OSError:
        return None
    sha = r.stdout.strip()
    return sha if r.returncode == 0 and sha else None


def inside(path, top):
    return path == top or path.startswith(top + os.sep)


def entry(p, phys):
    if os.path.islink(p):
        digest = "link:" + os.readlink(p)
    else:
        with open(p, "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest() + (" x" if os.stat(p).st_mode & 0o100 else "")
    return "%s\0%s\n" % (os.path.relpath(p, phys), digest)


def git_dirty(phys, mounts, skip, own, leave=lambda rel: False):
    """Sorted entries of the mount paths that differ from HEAD (staged, unstaged, untracked, deleted)."""
    spec = [m.strip("`'\"") or "." for m in mounts]
    try:
        top = subprocess.run(["git", "-C", phys, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        st = subprocess.run(["git", "--literal-pathspecs", "-C", phys, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames",
                             "--"] + spec, capture_output=True)
    except OSError as e:
        raise Error("git status failed: %s" % e)
    if top.returncode != 0 or st.returncode != 0:
        raise Error("git status failed in %s" % phys)
    top = os.path.realpath(top.stdout.strip())
    entries = []
    for rec in st.stdout.split(b"\0"):
        if len(rec) < 4:
            continue
        p = os.path.join(top, os.fsdecode(rec[3:]))
        real = os.path.join(os.path.realpath(os.path.dirname(p)), os.path.basename(p))  # a link is its own path, as in tree_entries
        if real in own or (skip and inside(real, skip)) or not inside(os.path.abspath(p), phys):
            continue
        if leave(os.path.relpath(os.path.abspath(p), phys)):
            continue
        if os.path.islink(p) or (os.path.lexists(p) and not os.path.isdir(p)):
            entries.append(entry(p, phys))
        elif os.path.isdir(p):  # a git repo of its own under a mount: git lists the folder alone
            r = subprocess.run(["git", "-C", p, "ls-files", "-c", "-o", "--exclude-standard", "-z"], capture_output=True)
            files = [os.path.join(p, os.fsdecode(n)) for n in r.stdout.split(b"\0") if n]
            entries += [entry(f, phys) for f in files if os.path.islink(f) or os.path.isfile(f)]
            entries.append("%s\0folder\n" % os.path.relpath(p, phys))
        else:
            entries.append("%s\0deleted\n" % os.path.relpath(p, phys))
    return sorted(set(entries))


def task_logs(root):
    """{feature id: path} of every task log of the lane at root."""
    import glob
    value = (lane_key(root, "task-log") or "").strip().strip("`'\"")
    if "<id>" not in value:
        return {}
    head, tail = os.path.join(root, value).split("<id>", 1)
    return {p[len(head):len(p) - len(tail)]: p for p in sorted(glob.glob(glob.escape(head) + "*" + glob.escape(tail)))}


def log_ids(root):
    """{id: feature id}: every feature with a task log in the lane, by its own id and by the ids of its tasks less the
    counter."""
    out = {}
    for fid, path in task_logs(root).items():
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                ids = {m.group(1) for m in TASK_HEAD.finditer(fh.read())}
        except OSError:
            continue
        out.update({i: fid for i in ids if i not in out})
        out[fid] = fid
    return out


TASK_HEAD = re.compile(r"(?m)^## ([A-Z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*)-\d+:")
ANY_ID = re.compile(r"(?<![A-Za-z0-9-])[A-Z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*-?\d+(?:-[A-Za-z0-9]+)*(?![A-Za-z0-9])")


def feature_of(token, known):
    """The feature an id in a commit message belongs to: the longest known id it is or starts with, else itself."""
    best = max((i for i in known if token == i or token.startswith((i + "-", i + "."))), key=len, default=None)
    return known[best] if best else token


def commits_of(phys, known):
    """{repo folder relative to the lane: [(sha, its features, mentioned, paths, message, day)] newest first} for the lane's repo, each mount
    that is its own repo and a docs repo beside it. A commit belongs to the features its subject names in the scope
    `type(<id>):` or at its start, else to the first known id of the subject; every other id of its message is only mentioned. A git that fails
    names none."""
    docs = [(lane_key(phys, "docs-root") or "").strip().strip("`'\"")] if docs_repo(phys) else []
    out = {}
    for m in [""] + [m.strip("`'\"") for m in mount_list(lane_key(phys, "mounts")) if mount_repo(phys, m.strip("`'\""))] + docs:
        here = os.path.realpath(os.path.join(phys, m))
        r = subprocess.run(["git", "-C", here if os.path.isdir(here) else os.path.dirname(here), "log", "--format=%x01%H%x02%cs%x02%B%x02",
                            "--name-only", "--no-renames", "--relative", "-z"], capture_output=True)
        rows = out.setdefault(m, [])
        for chunk in (r.stdout if r.returncode == 0 else b"").split(b"\x01")[1:]:
            sha, _, rest = chunk.partition(b"\x02")
            day, _, rest = rest.partition(b"\x02")
            text, _, names = rest.partition(b"\x02")
            text = text.decode("utf-8", "replace")
            subject = text.lstrip().split("\n", 1)[0]
            scope = re.search(r"\(([^()]*)\)", subject.split(":", 1)[0]) if ":" in subject else None
            lead = ANY_ID.match(subject)
            tokens = [t.group(0) for t in ANY_ID.finditer(scope.group(1) if scope else lead.group(0) if lead else "")]
            tokens = tokens or [t.group(0) for t in ANY_ID.finditer(subject) if feature_of(t.group(0), known) in known][:1]
            doers = {feature_of(t, known) for t in tokens}
            rows.append((sha.decode(), doers, {feature_of(t.group(0), known) for t in ANY_ID.finditer(text)} - doers,
                         {os.path.normpath(os.path.join(m, os.fsdecode(x.lstrip(b"\n")))) for x in names.split(b"\0") if x.strip(b"\n")},
                         text, day.decode()))
    return out


def whose(root, fid, changed=(), since=()):
    """A test on a path: None for a file of feature fid alone, else why it is not: `shared with <id>`, `only mentioned`
    or "" (nothing ties it to the feature). Its own: its spec, a file a commit that belongs to it changed
    (commits_of()), a path in changed (its committed diff), one its task log names (by its last two parts, by its bare
    name, by a folder above it, or by a `{a,b}` or `*` pattern). Shared: such a file that a commit of another feature
    changed too, since the feature began: since, the base commits of its diff, else its own first commit. With no log to
    read every file is its own."""
    try:
        with open(os.path.join(root, (lane_key(root, "task-log") or "").strip().strip("`'\"").replace("<id>", fid or "")),
                  encoding="utf-8", errors="replace") as fh:
            log = fh.read()
    except OSError:
        return lambda rel: None
    spec = os.path.normpath((lane_key(root, "feature-spec") or "").strip().strip("`'\"").replace("<id>", fid))

    patterns = set()
    for tok in set(re.findall(r"[^\s`'\";()]*[{*][^\s`'\";()]*", log)):
        todo = [tok.rstrip(",.:")]
        while todo:  # each `{a,b}` spelled out
            t = todo.pop()
            m = re.search(r"\{([^{}]*)\}", t)
            if m:
                todo += [t[:m.start()] + x.strip() + t[m.end():] for x in m.group(1).split(",")]
            elif "/" in t or "." in t:
                patterns.add(t)

    def in_log(rel):
        parts = rel.split(os.sep)
        named = [r"(?<![\w.-])%s(?![\w-])" % re.escape("/".join(parts[-2:])), r"(?<![\w./-])%s(?![\w-])" % re.escape(parts[-1])]
        for i in range(1, len(parts)):  # a folder above it: `a/`, `a/b/`, and from the third level down `a/b` too
            tail = re.escape("/".join(parts[max(0, i - 2):i]))
            named.append(r"(?<![\w.-])%s(?:/(?![\w.{*])%s)" % (tail, r"|(?![\w./-])" if i > 2 else ""))
        return any(re.search(n, log) for n in named) or any(
            fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(rel, "*/" + p.lstrip("./")) for p in patterns)

    found = []

    def by_commits():
        """(own, mentioned, {path: the other features that changed it since the feature began})"""
        own, mentioned, others = set(), set(), {}
        known = dict(log_ids(root))
        known.update({i: fid for i in {fid} | {m.group(1) for m in TASK_HEAD.finditer(log)}})
        for rows in commits_of(os.path.realpath(root), known).values():
            first = next((n for n, row in enumerate(rows) if row[0] in since), None)
            if first is None:
                first = max((n + 1 for n, row in enumerate(rows) if fid in row[1]), default=0)
            for n, (_sha, doers, named, paths, _text, _day) in enumerate(rows):
                own |= paths if fid in doers else set()
                mentioned |= paths if fid in named else set()
                for other in (doers - {fid} if n < first else ()):
                    for p in paths:
                        others.setdefault(p, set()).add(other)
        return own, mentioned, others

    def test(rel):
        if rel == spec:
            return None
        if not found:  # read once, and only when a file asks
            found.append(by_commits())
        own, mentioned, others = found[0]
        mine = rel in own or rel in changed or in_log(rel)
        if mine and rel in others:
            return "shared with " + ", ".join(sorted(others[rel])[:3])
        return None if mine else "only mentioned" if rel in mentioned else ""
    return test


def own_dirty(root, workdir, fid, changed=(), since=()):
    """The lane-relative uncommitted files of feature fid alone (whose()), outside its working dir, a nested lane and a
    mount repo."""
    return [r for r, why in _dirty(root, workdir, fid, changed, since) if why is None]


def left_out(root, workdir, fid, changed=(), since=()):
    """The `left out:` line naming the other uncommitted files, with why each is not the feature's alone, or None. It
    refuses nothing, and no session commits a file on it."""
    other = [r + (" (%s)" % why if why else "") for r, why in _dirty(root, workdir, fid, changed, since) if why is not None]
    return "left out: %d uncommitted file(s) not the feature's own, leave them: %s" % (
        len(other), ", ".join(other[:5]) + (", ..." if len(other) > 5 else "")) if other else None


def _dirty(root, workdir, fid, changed, since):
    phys = os.path.realpath(os.path.abspath(root))
    test = whose(phys, fid, changed, since)
    rels = [e.split("\0")[0] for e in git_dirty(phys, ["."], os.path.realpath(workdir), set(), lane_leave(lane_scope(phys)))]
    return [(r, test(r)) for r in rels]


def record_feature(record):
    """The feature id of a record named gate-<id>.md, or None."""
    m = re.fullmatch(r"gate-(.+?)\.md", os.path.basename(record or ""))
    return m.group(1) if m else None


def digest(entries):
    h = hashlib.sha256()
    for e in sorted(set(entries)):
        h.update(e.encode("utf-8", "surrogateescape"))
    return h.hexdigest()


def feature_file(phys):
    """A test on a lane-relative path: True for a feature spec or task log the lane's keys name."""
    shapes = []
    for key in ("feature-spec", "task-log"):
        value = (lane_key(phys, key) or "").strip().strip("`'\"")
        if value:
            shapes.append(re.compile("[^/]+".join(re.escape(p) for p in os.path.normpath(value).split("<id>"))))
    return lambda rel: any(m.fullmatch(rel) for m in shapes)


def claude_sections(phys, names, text=None):
    """The lines of the `## ` sections of the lane CLAUDE.md (or of text) whose heading starts with one of names."""
    if text is None:
        try:
            with open(os.path.join(phys, "CLAUDE.md"), encoding="utf-8-sig", errors="surrogateescape") as fh:
                text = fh.read()
        except OSError:
            return ""
    out, on = [], False
    for ln in text.split("\n"):
        if ln.startswith("## "):
            on = ln[3:].strip().startswith(names)
        if on:
            out.append(ln.rstrip())
    return "\n".join(out).rstrip()


def mount_repo(phys, m):
    """The mount's physical folder when it is in a git repo other than the lane's, else None."""
    joined = os.path.join(phys, m)
    if m in ("", ".") or not os.path.isdir(joined):
        return None
    if os.path.realpath(joined) != os.path.normpath(joined):  # git pathspecs do not pass through a link, at any level
        return os.path.realpath(joined)
    other, lane_top = git_top(joined), git_top(phys)
    return os.path.realpath(joined) if other and other != lane_top else None


def other_case(phys, m):
    """True when a mount exists only by a file system that folds case: git would find no file under it."""
    d = phys
    for part in os.path.normpath(m or ".").split(os.sep):
        if part not in (".", "..") and os.path.lexists(os.path.join(d, part)) and part not in os.listdir(d):
            return True
        d = os.path.normpath(os.path.join(d, part))
        if not os.path.isdir(d):
            return False
    return False


def tree_entries(phys, mounts, skip, own, leave, rev="HEAD"):
    """One entry per file at rev under the lane's own mounts; the working dir and the files in own never count."""
    spec = [m.strip("`'\"") or "." for m in mounts]
    r = subprocess.run(["git", "--literal-pathspecs", "-C", phys, "ls-tree", "-r", "-z", "--full-name", rev, "--"] + spec,
                       capture_output=True)
    if r.returncode != 0:
        raise Error("git ls-tree failed in %s" % phys)
    top, entries = git_top(phys), []
    for rec in r.stdout.split(b"\0"):
        if not rec:
            continue
        meta, _, name = rec.partition(b"\t")
        p = os.path.join(top, os.fsdecode(name))
        real = os.path.join(os.path.realpath(os.path.dirname(p)), os.path.basename(p))
        if real in own or (skip and inside(real, skip)) or leave(os.path.relpath(real, phys)):
            continue
        entries.append("%s\0%s\n" % (os.fsdecode(name), meta.decode("ascii", "replace")))
    return entries


def identity(root, record=None, rev="HEAD"):
    """The store identity of the lane at root. In git it is `tree <sha256>` over the files of each `SAID.mounts:` path
    at HEAD (a linked mount or one that is its own repo by its HEAD tree), the `## Lane` block and CHANGELOG.md, plus
    `dirty <sha256>` when any of them differs from HEAD. The record, the working dir, feature specs and task logs and any other commit
    never count. With rev, the same over that commit, with no dirty part."""
    phys = os.path.realpath(os.path.abspath(root))
    sha = git_sha(phys)
    working = (lane_key(phys, "working") or "").strip().strip("`'\"")
    work_top = working.split("<", 1)[0].strip().strip("/")
    skip = os.path.realpath(os.path.join(phys, work_top)) if work_top else None
    own = {os.path.realpath(record)} if record else set()
    mounts = mount_list(lane_key(phys, "mounts")) or ["."]
    if sha:
        counted = own | {os.path.join(phys, "CLAUDE.md")}  # the lane block counts, not the whole file
        leave = feature_file(phys)
        for m in mounts:
            if other_case(phys, m.strip("`'\"")):
                raise Error("mount %s is written in another case than its folder" % m)
        repos = {m: mount_repo(phys, m.strip("`'\"")) for m in mounts}
        mine = [m for m in mounts if not repos[m]]
        held = os.path.realpath(os.path.join(phys, "CLAUDE.md"))  # a linked file is read at its own repo's HEAD
        at = rev if git_top(os.path.dirname(held)) == git_top(phys) else "HEAD"  # a linked block: its own repo's HEAD
        shown = subprocess.run(["git", "-C", os.path.dirname(held), "show", at + ":./" + os.path.basename(held)],
                               capture_output=True)
        at_head = claude_sections(phys, ("Lane",), shown.stdout.decode("utf-8-sig", "surrogateescape") if shown.returncode == 0 else "")
        now = claude_sections(phys, ("Lane",)) if rev == "HEAD" else at_head
        tree = ["lane\0%s\n" % at_head]
        dirty = [] if now == at_head else ["lane\0%s\n" % now]
        own_paths = mine + ["CHANGELOG.md"]  # skill text outside the mounts
        tree += tree_entries(phys, own_paths, skip, counted, leave, rev)
        dirty += git_dirty(phys, own_paths, skip, counted, leave) if rev == "HEAD" else []
        for m, repo in repos.items():
            if repo:
                head = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD:./"], capture_output=True, text=True)
                tree.append("mount\0%s\0%s\n" % (m, head.stdout.strip() if head.returncode == 0 else "no-head"))
                dirty += ["%s\0%s" % (m, e) for e in git_dirty(repo, ["."], skip, counted)] if rev == "HEAD" else []
        return "tree %s dirty %s" % (digest(tree), digest(dirty)) if dirty else "tree " + digest(tree)
    entries, leave = [], feature_file(phys)
    for m in mounts:
        m = m.strip("`'\"")
        joined = os.path.join(phys, m)
        top = os.path.realpath(joined)
        if not inside(top, phys):
            raise Error("mount %s leaves the lane root" % m)
        if not os.path.lexists(joined):
            raise Error("mount %s does not exist" % m)
        if skip and inside(top, skip):
            raise Error("mount %s lies inside the SAID.working: tree" % m)
        if not os.path.isdir(joined):
            if os.path.realpath(joined) not in own:
                entries.append(entry(joined.rstrip("/"), phys))
            continue
        for dp, dn, fn in os.walk(top):
            linked = [d for d in dn if os.path.islink(os.path.join(dp, d))]
            dn[:] = sorted(d for d in dn if d not in (".git", "__pycache__") and d not in linked
                           and os.path.join(dp, d) != skip)
            for f in sorted(fn) + sorted(linked):
                p = os.path.join(dp, f)
                if p not in own and not leave(os.path.relpath(p, phys)):
                    entries.append(entry(p, phys))
    return "content " + digest(entries)




def git_top(phys):
    try:
        r = subprocess.run(["git", "-C", phys, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    except OSError:
        return None
    return os.path.realpath(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None


def lane_scope(root):
    """Sorted lane-relative paths left out of the lane's own diff: each registered lane root nested under the lane root
    (the SAID.lanes: registries of the lane root and each folder above it up to the git top), each declared mount that
    is its own git repo, and the SAID.working: root. An Error when a registry line is refused."""
    import said_status  # the one registry reader; lazy: said_status imports this module
    phys = os.path.realpath(os.path.abspath(root))
    top = git_top(phys) or phys
    out, d = set(), phys
    while True:
        try:
            rows, _ = said_status.read_lane_registry(d)
        except said_status.RegistryRefused as e:
            raise Error("the SAID.lanes: line of %s is refused: %s" % (os.path.join(d, "CLAUDE.md"), e))
        for _tok, r in rows:
            p = os.path.realpath(os.path.join(d, r.strip()))
            if p != phys and inside(p, phys):
                out.add(os.path.relpath(p, phys))
        parent = os.path.dirname(d)  # walk up to the git top
        if d == top or parent == d or not inside(d, top):
            break
        d = parent
    for m in mount_list(lane_key(phys, "mounts")):
        p = os.path.realpath(os.path.join(phys, m.strip("`'\"").rstrip("/")))
        mine = git_top(p) if os.path.isdir(p) else None
        if mine and mine != top and p != phys and inside(p, phys):  # a mount repo is read as its own mount diff
            out.add(os.path.relpath(p, phys))
    work = (lane_key(phys, "working") or "").strip("`'\"").split("<", 1)[0].rstrip("/")  # `<id>` or a named token
    p = os.path.realpath(os.path.join(phys, work)) if work else phys
    if p != phys and inside(p, phys):
        out.add(os.path.relpath(p, phys))
    bad = [x for x in out if any(unicodedata.category(c)[0] == "C" for c in x)]
    if bad:  # a path that would split the brief's command line
        raise Error("a path left out of the lane diff holds a control character: %r" % bad[0])
    return sorted(out)


def lane_pathspec(scope):
    """The git pathspec of the lane's own paths, relative to the lane root."""
    return ["."] + [":(exclude,literal)%s" % x for x in scope]


def lane_leave(scope):
    """The git_dirty `leave` test of a lane-relative path outside the lane's own paths."""
    return lambda rel: any(rel == x or rel.startswith(x + os.sep) for x in scope)


DOCS_DIFF = ("-c", "diff.renames=false", "-c", "diff.noprefix=false", "-c", "diff.mnemonicPrefix=false", "diff",
             "--no-ext-diff", "--no-textconv", "--no-color")  # the same bytes under any git config


def docs_repo(phys):
    """The physical docs root when the lane's SAID.docs-root: is a git repo other than the lane repo, else None."""
    phys = os.path.realpath(os.path.abspath(phys))
    value = (lane_key(phys, "docs-root") or "").strip().strip("`'\"")
    if not value:
        return None
    path = os.path.realpath(os.path.join(phys, value))
    if not os.path.isdir(path):
        return None
    top = git_top(path)
    return path if top and top != git_top(phys) else None


def docs_rel(phys, docs, key, fid):
    """The docs-relative path of a lane path key (`<id>` filled, the working key cut at its `<`), or None outside docs."""
    value = (lane_key(phys, key) or "").strip().strip("`'\"")
    if not value:
        return None
    value = value.split("<", 1)[0] if key == "working" else value.replace("<id>", fid)
    full = os.path.realpath(os.path.join(phys, value))
    return os.path.relpath(full, docs) if inside(full, docs) and full != docs else None


def docs_pathspec(phys, docs, fid):
    """The docs diff's pathspec: the docs root minus the SAID.working: root and the feature's own task log."""
    out = ["."]
    for key in ("working", "task-log"):
        rel = docs_rel(phys, docs, key, fid)
        if rel:
            out.append(":(exclude,literal)%s" % rel.rstrip(os.sep))
    return out


def outside_git(root):
    """True when neither the lane root nor a declared mount or docs root lies in a git repo: there is no diff to read.
    Read from the folders, so a git that fails, or a repo with no commit, is not taken for one."""
    phys = os.path.realpath(os.path.abspath(root))
    tops = [phys] + [os.path.realpath(os.path.join(phys, m.strip("`'\"")))
                     for m in mount_list(lane_key(phys, "mounts")) + mount_list(lane_key(phys, "docs-root"))]
    for d in tops:
        while True:
            if os.path.lexists(os.path.join(d, ".git")):
                return False
            if os.path.dirname(d) == d:
                break
            d = os.path.dirname(d)
    return git_sha(phys) is None


NO_DIFF = ("the lane is outside git, so there is no diff to read and nobody read the feature against its sources; for a "
           "read on the next feature run `git init` in the lane root and commit before its first task")


def no_read(root, rec):
    """True when no feature read is on the record and none can be made (outside_git)."""
    return not any(ln.startswith("feature-review: ") for ln in (rec[1] if rec else [])) and outside_git(root)


def fr_state(root, path, rec=None):
    """The state of the feature read on the record: `owed` (no sound rows), `FAIL` (a FAIL row is open), else
    `current`. No commit, store, log, later task, spec or rule moves it."""
    rec = load(path) if rec is None else rec
    mine = [ln for ln in rec[1] if ln.startswith("feature-review: ")] if rec else []
    if not mine or feature_review_problem(mine, fr_doc_lane(root)) is not None:
        return "owed"
    return "FAIL" if mine[0].startswith("feature-review: verdict | FAIL | ") else "current"


def fr_committed(repo, since, own):
    """True when a commit of `repo` after `since` changed a file other than `own` (absolute paths), or git cannot say."""
    if git_sha(repo) == since:
        return False
    top, names = (subprocess.run(["git", "-C", repo] + a, capture_output=True, text=True) for a in (
        ["rev-parse", "--show-toplevel"], ["diff", "--name-only", "--no-renames", "-z", since, "HEAD"]))
    if top.returncode or names.returncode:
        return True
    return any(os.path.realpath(os.path.join(top.stdout.strip(), p)) not in own for p in names.stdout.split("\0") if p)


def fr_moved(root, path, rec=None):
    """True when something is committed since the last filed read, in the lane's repo or in the docs repo, beside the
    read's own verdict file and gate record; or the lane declares a mount that is its own git repo."""
    rec = load(path) if rec is None else rec
    target, _ = fr_target(rec[2]) if rec else (None, None)
    phys = os.path.realpath(os.path.abspath(root))
    fid = os.path.basename(path)[len("gate-"):-len(".md")]
    own = {os.path.realpath(os.path.join(os.path.dirname(path), n)) for n in (
        os.path.basename(path), "review-feature-%s.md" % fid, "review-doc-editorial-%s.md" % fid)}
    if not target or fr_committed(phys, target, own):
        return True
    docs = docs_repo(phys)
    if docs and (not fr_docs(rec[2]) or fr_committed(docs, fr_docs(rec[2]), own)):
        return True
    return any(mount_repo(phys, m.strip("`'\"")) for m in (mount_list(lane_key(phys, "mounts")) or []))


HOST_FIELDS = ("turnOrigin", "entrypoint")  # a turn counts whatever host it came through
OPEN_CITE, CLOSE_CITE = "<assistant_citations>", "</assistant_citations>"


NOT_TYPED = ("<cross-session-message", "<agent-message", "<task-notification", "<system-reminder")
PROGRAM_OUTPUT = ("<bash-stdout>", "<bash-stderr>", "<local-command-stdout>", "<local-command-stderr>", "<local-command-caveat>")


def _typed_text(rec):
    """The text of one transcript record when the operator typed it, else None: a tool result, a meta, peer,
    notification or summary record, a scripted or accepted-suggestion prompt and anything an assistant wrote never count."""
    if (not isinstance(rec, dict) or rec.get("type") != "user" or rec.get("isMeta") or rec.get("isSidechain")
            or rec.get("isCompactSummary") or rec.get("toolUseResult") is not None):
        return None
    if "sdk" in (str(rec.get("promptSource")), str(rec.get("turnOrigin"))) or str(rec.get("entrypoint", "")).startswith("sdk"):
        return None  # a scripted prompt
    if rec.get("promptSource") == "suggestion_accepted":
        return None  # model words the operator accepted, not typed
    origin = rec.get("origin")
    if origin is not None and (not isinstance(origin, dict) or origin.get("kind") != "human"):
        return None
    c = (rec.get("message") or {}).get("content")
    if isinstance(c, list):
        if not c or any(not isinstance(b, dict) or b.get("type") == "tool_result" for b in c):
            return None
        c = "\n".join(str(b.get("text", "")) for b in c if b.get("type") == "text")  # an attached image is no words
    if not isinstance(c, str):
        return None
    while "<system-reminder>" in c and "</system-reminder>" in c.split("<system-reminder>", 1)[1]:  # a hook's note is not typed
        head, rest = c.split("<system-reminder>", 1)
        c = head + " " + rest.split("</system-reminder>", 1)[1]
    if any(m in c for m in NOT_TYPED) or c.lstrip().startswith(PROGRAM_OUTPUT):
        return None
    return c


def _operator_text(rec, cites=None):
    """The text the operator typed in one transcript record, else None: the typed-turn reading with no rule
    by host, a host's report left out, and pasted blocks and assistant words quoted into the turn removed. His comments
    on them stand in the text, or, when a list `cites` is given, go there with the words: (the client's id of the quote,
    the words, his comment)."""
    if isinstance(rec, dict):
        rec = {k: v for k, v in rec.items() if k not in HOST_FIELDS}
        if rec.get("promptSource") == "sdk":  # the host's mark; an accepted suggestion keeps its refusal
            rec.pop("promptSource")
    text = _typed_text(rec)
    if text is not None:
        import said_backlog
        if text.lstrip().startswith(tuple(opening for opening, _what in said_backlog.OPENINGS)):
            return None  # a report or a note the host stored as a turn of the operator's
        text = said_backlog.outside_pastes(text).replace("\0", "")
    while text is not None and OPEN_CITE in text:  # quoted assistant words are not typed
        head, rest = text.split(OPEN_CITE, 1)
        found, tail = _citations(rest)
        if cites is not None:
            cites += found
        text = head + " " + " ".join(c for _i, _w, c in found if c and cites is None) + " " + tail
    return text


def _citations(rest):
    """([(id, the assistant's words, the operator's comment or "")], the text after the block) for the text after an opening
    citation tag. The block is one JSON list of {id, citation: {text, comment}} then the closing tag; anything else ends
    the turn there (fails closed)."""
    import json
    at = rest.find("\n[")  # the list starts a line; a preface line before it is not the operator's
    body = rest.lstrip() if rest.lstrip().startswith("[") else (rest[at + 1:] if at >= 0 else "")
    try:
        items, used = json.JSONDecoder().raw_decode(body)
    except (ValueError, RecursionError):
        return [], ""
    after = body[used:].lstrip()
    if not isinstance(items, list) or not after.startswith(CLOSE_CITE):
        return [], ""
    out = []
    for it in items:
        c = it.get("citation") if isinstance(it, dict) else None
        if isinstance(c, dict):
            out.append(tuple(v if isinstance(v, str) else "" for v in (it.get("id"), c.get("text"), c.get("comment"))))
    return out, after[len(CLOSE_CITE):]


def _outside_text(rec, cites=None):
    """The words of one transcript record that came into the session from outside the agent doing the work, else
    None: a turn the operator typed, a message another session sent (the host's copy of its body), or either one
    delivered while a turn ran. A sidechain, a tool result, a notification and anything an assistant wrote never count.
    `cites`: `_operator_text`."""
    if not isinstance(rec, dict) or rec.get("isSidechain"):
        return None
    if rec.get("type") == "attachment":
        att = rec.get("attachment")
        if not isinstance(att, dict) or att.get("type") != "queued_command" or att.get("commandMode") != "prompt":
            return None
        origin = att.get("origin")
        if isinstance(origin, dict) and origin.get("kind") == "peer":
            return _peer_body(origin, cites)
        if origin is not None and (not isinstance(origin, dict) or origin.get("kind") != "human"):
            return None
        return _operator_text({"type": "user", "message": {"role": "user", "content": att.get("prompt")}}, cites)
    origin = rec.get("origin")
    if rec.get("type") == "user" and isinstance(origin, dict) and origin.get("kind") == "peer":
        return None if rec.get("toolUseResult") is not None else _peer_body(origin, cites)
    return _operator_text(rec, cites)


def _peer_body(origin, cites=None):
    """The body of a message another session sent, as the host recorded it, assistant words quoted into it removed;
    None for a message of the agent's own subagent (a hand-back or a background agent's message), which the host
    marks with the task that sent it."""
    body = origin.get("body")
    pid = origin.get("verifiedPeerPid")
    if not isinstance(body, str) or not isinstance(pid, int) or pid <= 0 or "senderTaskId" in origin or "handback" in origin:
        return None
    return _operator_text({"type": "user", "message": {"role": "user", "content": body}}, cites)


def _session_files(root, session):
    """The session's transcript files: the root's own store folders first, then every project folder of the store."""
    import glob
    import said_backlog
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    out = [os.path.join(base, "projects", said_backlog._slug(d), session + ".jsonl") for d in said_backlog._store_folders(root)]
    out += sorted(glob.glob(os.path.join(glob.escape(os.path.join(base, "projects")), "*", glob.escape(session) + ".jsonl")))
    seen = set()
    return [f for f in out if not (f in seen or seen.add(f))]


def _from_peer(rec):
    """True for a record of a message another session sent."""
    origin = (rec.get("attachment") if rec.get("type") == "attachment" else rec).get("origin")
    return isinstance(origin, dict) and origin.get("kind") == "peer"


def _told(rec, peer):
    """What the agent wrote in one transcript record to who answers: its text and tool messages to the operator, or, with `peer`, its
    message to another session; empty for any other record."""
    if not isinstance(rec, dict) or rec.get("type") != "assistant" or rec.get("isSidechain"):
        return ""
    parts = [b for b in (rec.get("message") or {}).get("content") or [] if isinstance(b, dict)]
    if peer:
        return "\n".join(str((b.get("input") or {}).get("message") or "") for b in parts if b.get("name") == "SendMessage")
    return "\n".join(str(b.get("text") or (b.get("input") or {}).get("message") or "") for b in parts
                     if b.get("type") == "text" or str(b.get("name")).endswith("send_to_user"))


def _parts(text, cites):
    """An outside turn as [([the agent's words it quotes], its own words on them)], in order; the first part may quote none. A
    quote is a passage marked in the client, a `>` line or a fenced one."""
    said, out, fence = {i: (w, c) for i, w, c in cites if i}, [[[], ""]], False

    def add(quote, own=""):
        if out[-1][1].strip() or not out[-1][0]:  # quotes with nothing between them share the words that follow
            out.append([[], ""])
        out[-1][0].append(quote)
        out[-1][1] += own
    pieces = re.split(r"\[(assistant-quote-\d+)\]", text)
    for i, piece in enumerate(pieces):
        if i % 2:
            add(*said.pop(piece, ("", "")))
            continue
        for line in piece.split("\n"):
            if line.lstrip().startswith(">"):
                add(line.lstrip(" \t>"))
            elif line.lstrip().startswith("```"):
                fence = not fence
            elif fence:
                add(line)
            else:
                out[-1][1] += "\n" + line
    for _i, words, comment in [c for c in cites if not c[0] or c[0] in said]:
        add(words, comment)
    return [([q for q in quotes if q], own) for quotes, own in out]


ITEM = re.compile(r"[\s>|#*-]*(\d{1,2})(?:[.):]|\s*\||\*\*)(?!\d)")  # `1.`, `**1.**`, `### 1)`, `| 1 |` at a line's start
OPTION = re.compile(r"^[^\w\n]*((?=[\w-]*\d)[A-Za-z0-9][\w-]*)-[A-Z]\W{0,3}:", re.M)  # `- <id>-A: ...` as shown; `Option-A:` is no id
YES = r"yes|no|ok|okay|sure|agreed?|take|recommended|да|нет|ок|окей|беру|берём|согласен|согласна|рекоменд\w*"
TO = r"(?:to|on|for|with|на|по|со?)"
LEAD = re.compile(r"[\s*(#-]*(?:(?:%s)\b[\s,:]*(?:%s\s+)?)?(?=[(#]?\d|(?:(?:по|the)\s+)?(?:first|second|third|перв|втор|трет))" % (YES, TO), re.I)
# an item's number, or a range of them, in an answer: what stands before it, what parts it from the next word, that word
NUMBER = re.compile(r"(^|[,;.&/+]\s*|\b(?:and|и|but|но)\s+|\s|[,;.]\s*(?:%s)\s+%s\s+)"
                    r"[(#]?(?:(\d{1,2})(?:\s*[-\u2013]\s*(\d{1,2}))?|(?:по\s+|the\s+)?(first|second|third|перв|втор|трет)"
                    r"\w*)(?!\d|\.\d)(?=(\W*)([^\W\d]*)(.?))" % (YES, TO), re.I)
ORDINAL = {"first": 1, "перв": 1, "second": 2, "втор": 2, "third": 3, "трет": 3}
# after a number: a count or a doubt, no answer
COUNT = re.compile(r"\W*(?:(?:a\s+)?(?:second|minute|hour|day|week|month|year|time)s?|maybe|perhaps|or|или|может|возможно|"
                   r"минут\w*|часа?|часов|дн\w+|день|недел\w*|раза?)\b|[hmkswxчм]\b|\s*\?", re.I)
# quote marks: the closing ones a pattern passes over, then the marks that open and that close (`_unmarked`)
CLOSE = r"[\"'\u201d\u2019\u00bb]"
OPENS, CLOSES = "\"'\u201c\u2018\u201e\u201a\u00ab\u2039", "\"'\u201d\u2019\u201c\u2018\u00bb\u203a"
ALL = re.compile(r"^[ \t*-]*(?:(?:%s)\b[^\w\n]*){0,2}(?:%s\s+)?(both|all|everything|оба|обе|все|всё|всем)\b"
                 r"(?:\s+(?:of\s+them|\d|two|three|два|две|три|(?:the\s+)?questions|"
                 r"вопрос\w*|пункт\w*))*(?:\s+(?:as\s+(?:you\s+)?(?:recommend\w*|advised?)|recommended|(?:как|по)\s+\w*рекоменд\w*))?"
                 r"(?:\s+(?:%s|[a-hа-е]))?%s*\s*(?=[,.;:!()\n-]|$|\b(?:but|except|besides|кроме|но)\b)" % (YES, TO, YES, CLOSE), re.I | re.M)
NO = re.compile(r"\b(?:no|нет)\b", re.I)  # in a match of ALL: a no to all, which picks no option
BETWEEN = re.compile(r"[\s,/&+(#]*(?:(?:and|и)\s+)?[(#]?", re.I)
EXCEPT = re.compile(r"but\b|\W*(?:but\s+not|но\s+не)\b|.*?\b(?:except|besides|кроме)\b", re.I)
# a question named in the words round a yes to all (`_Shown.left_out`): an ordinal, a time and no question, the words that may
# lead up to it, a no or a yes to it, words that put it off
NTH = re.compile(r"(?<![\w-])(?<!\ba\s)(?:the\s+(first)|(first)(?=\s+(?:one|question|later|can|no|not)\b)|(перв)(?!ым\b)\w*|(second|third)\b|(втор)(?!ник)\w*|(трет)\w*)", re.I)
UNIT = re.compile(r"\s*(?:(?:second|minute|hour|day|week|month|year|time)s?|минут\w*|часа?|часов|дн\w+|день|недел\w*|раза?)\b|[hmkswxчм]\b", re.I)
TOWARD = re.compile(r"[\W_]*(?:(?:and|but|и|а|но|on|for|to|на|по|the|question|вопрос\w*|пункт\w*)\b[\W_]*)*", re.I)
YES_TO = re.compile(r"\b(?:(?:%s)\s+%s|including|включая)\s+(?:the\s+|вопрос\w*\s+)?[(#]?$" % (YES, TO), re.I)
PUT_OFF = re.compile(r"\?|\b(?:not|never|\w+n['\u2019]t|wait|hold|later|skip|defer|postpone|maybe|perhaps|if|unless|until|or|open|unsure|think|discuss|decide|except|"
                     r"apart|other|minus|without|не|ни|если|или|может|пока|потом|позже|стой|погоди|подожди|держи|без|кроме|помимо|наверное?|"
                     r"(?:отлож|подума|дума|реш|обсуд|исключ)\w*)\b", re.I)
# `a, b`, or one `yes` a line: one answer a question, in the order shown
IN_ORDER = re.compile(r"\W*[a-hа-е](?:[\s,;/]+[a-hа-е])+\W*|\s*(?:%s|[a-hа-е])[.,;]?(?:\s*\n\s*(?:%s|[a-hа-е])[.,;]?)+\s*" % (YES, YES), re.I)

# the option an answer names (`_Shown.choice`): a yes, a word that decides nothing, a word that leaves the answer open
SURE = re.compile(r"(?:yes|yep|yeah|ok|okay|sure|fine|agreed?|take|go\s+ahead|recommend(?:ed)?|да|ага|ок|окей|хорошо|беру|бер[её]м|согласен|согласна|"
                  r"давай(?:те)?|рекоменд\w*)\b", re.I)
FILLER = re.compile(r"(?:i['\u2019](?:ll|d)|i|we|let['\u2019]?s|do|proceed|go|with|choose|pick|want|prefer|use|option|variant|choice|answer|my|is|it|then|and|"
                    r"please|thanks|to|on|for|as|you|advised?|на|по|со?|и|вариант\w*|выбираю|выбор|хочу|пусть|будет|мой|ответ|как|"
                    r"пожалуйста|спасибо|вопрос\w*|пункт\w*|бери(?:те)?|возьми(?:те)?|делай(?:те)?)\b", re.I)
LEAD_IN = re.compile(r"(?:(?:%s|%s)[\s,:]*)*" % (SURE.pattern, FILLER.pattern), re.I)
DOUBT = (r"\b(?:no|not|none|neither|never|dont|\w+n['\u2019]t|wait|if|unless|maybe|perhaps|or|нет|не|ни|если|или|может|стой|погоди|"
         r"подожди)\b")
# what may follow the option's name: the end, a mark, a word of courtesy, or the number of the question it answers
ENDS = re.compile(CLOSE + r"*(?:\s*[(\[]\s*(?:recommended|рекоменд\w*)\s*[)\]])?(?:\s*(?:$|[,;!)\n]|[.:](?:\s|$))|\s+[-\u2013\u2014]\s|\s+(?:is\s+)?(?:ok|yes|good|fine|please|instead|then|да|ок|пожалуйста)\W*(?:$|\n)|"
                  r"\s+(?:to|for|on|на|по|для)\s*[(#]?\d{0,2}\W*$)", re.I)
BACK = re.compile(r"\b(?:actually|scratch|cancel\w*|reject\w*|rather|nah|nope|only|except|until|forget|disregard|kidding|later|hmm+|хотя|забудь|подумал\w*|потом|позже|отмен\w*|передум\w*|наоборот|только|кроме)\b|"
                  r"(?:^|[.!\n])\W*(?:\w+\W+)?(?:no|wait|нет|стой|погоди|подожди)\b", re.I)  # words that take an answer back or bound it
OTHER = re.compile(r"\b(?:other|another|second|former|latter|лучше|втор\w*|друг\w*)\b", re.I)
MARKED = re.compile(r"[(\[]\s*(?:recommended|рекоменд\w*)\s*[)\]]", re.I)
NO_OPTION = "names none of the question's options"
NO_MARK = ", and the text it answers does not mark one option as recommended"
ALIKE = {"а": "a", "б": "b"}  # `в` may be the look-alike of B or the third letter: it names nothing


def _label(text):
    """The words of an option's text: its mark and a leading article dropped."""
    words = re.findall(r"\w+|[^\w\s.,;:!\"'`*()\[\]\u2013\u2014-]", MARKED.sub(" ", text).lower())
    return tuple(words[1:] if words[:1] in (["a"], ["an"], ["the"]) else words)


def _labels(text):
    """The names an option's text gives it: the whole of it and what stands before its first mark; a name of answer words alone is none."""
    text = MARKED.sub(" ", text).strip()
    both = {_label(text), _label(re.split(r"[,;:.(]|\s[-\u2013\u2014]\s", text, maxsplit=1)[0])}
    return {w for w in both if w and not all(SURE.fullmatch(x) or FILLER.fullmatch(x) or re.fullmatch(DOUBT, x, re.I) for x in w)}


def _label_re(words):
    """A pattern for these words in a text, a leading article allowed."""
    out = "".join((r"\W+" if i and w[0].isalnum() and words[i - 1][-1].isalnum() else r"\W*" if i else "") + re.escape(w)
                  for i, w in enumerate(words))
    return re.compile(r"(?<!\w)(?:(?:a|an|the)\s+)?%s(?!\w)" % out, re.I)


def _unmarked(text):
    """An answer's words without each closing quote mark that no mark before it on its line opens: it says nothing."""
    out = []
    for line in text.split("\n"):
        keep, open_ = "", 0
        for i, c in enumerate(line):
            before, after = line[i - 1:i].strip(), line[i + 1:i + 2]
            inside = re.match(r"\w" if re.match(r"\w", before) else r"[\w*`(\[\u00ab\u201c\u201e]", after)  # `don't`; `ok,"all"`
            if c in CLOSES and before and not inside:
                pair = not open_ and not re.match(r"\w", before) and any(x in CLOSES for x in line[i + 1:])  # `ok," all"`
                if not open_ and not pair:
                    continue
                open_ += 1 if pair else -1
            elif c in OPENS and not re.match(r"\w", before):
                open_ += 1
            keep += c
        out.append(keep)
    return "\n".join(out)


def _plain(text):
    import said_backlog
    return said_backlog._fold(re.sub(r"[*`]", "", text))


class _Shown:
    """The questions in what the agent wrote before an outside turn: `text`, all of it since the turn before, and `older`, each
    of its earlier messages. `ids`: the log's questions; a `Q-<n>`, and an id shown with its options, is one too. `closed`:
    those that no longer wait, whose mention asks nothing."""

    def __init__(self, text, older, ids, closed=()):
        self.known = sorted({*ids, *OPTION.findall(text)}, key=len, reverse=True)
        lower = {k.lower() for k in self.known}
        self.bare = {k.lower().replace("-", ""): k.lower() for k in self.known if re.fullmatch(r"[A-Za-z]+-\d+", k)}
        self.bare = {b: k for b, k in self.bare.items() if b not in lower}  # `Q1` for `Q-1`, where no question is called `Q1`
        self.lines = text.split("\n")
        self.closed, self.older = {c.lower() for c in closed}, older
        self.blocks = self.read(text)
        self.open = {i for i, _a, _b in self.ids(text) if i not in self.closed}
        self.items = {b[0]: b[1] for b in self.blocks if b[0] is not None and b[1]}  # of two lists the last is the one he counts by

    def ids(self, text, answer=False):
        """[(question, start, end)] of the ids in a text; in an `answer` the dash may be missing."""
        names = [*self.known, *(self.bare if answer else ())]
        found = re.finditer(r"(?<![\w-])(%s)(?!\w|-\d)" % "|".join([*map(re.escape, names), r"q-\d+"]), text, re.I)
        return [(self.bare.get(m[0].lower(), m[0].lower()), m.start(), m.end()) for m in found]

    def read(self, text, older=False):
        """[[item number, the question the block names, its question or the one before it, its text, its indent]]; in an `older`
        message a paragraph after a question is no part of it."""
        blocks, gap = [], False
        for line in text.split("\n"):
            item, got = ITEM.match(line), [i for i, _a, _b in self.ids(line)]
            got = [i for i in got if i not in self.closed] or got
            last, indent = blocks[-1] if blocks else None, len(line) - len(line.lstrip())
            if last is None or item or got and got[0] != last[1] and (last[1] or last[0] is not None and indent <= last[4]):
                last = [int(item.group(1)) if item else None, None, last and last[2], "", indent]
                blocks.append(last)
            elif older and gap and line.strip() and not indent and line[0] not in "-*|" and not got:
                last = [None, None, None, "", 0]
                blocks.append(last)
            if got and not last[1]:
                last[1] = last[2] = got[0]
            last[3] += " " + line
            gap = not line.strip()
        return blocks

    def quoted(self, quote):
        """The questions some quoted words name: by an id in them, else by the one question whose text they stand in, in the text
        just shown or, when it does not hold them, in an older message."""
        out = {i for i, _a, _b in self.ids(quote)}
        for line in {_plain(q) for q in quote.split("\n")} if not out else ():
            here = [b[2] for b in self.blocks if len(line) > 5 and line in _plain(b[3])]
            if not here and len(line) > 5:
                here = [b[1] for t in self.older if line in _plain(t) for b in self.read(t, True) if line in _plain(b[3])]
            out |= set(here) - {None} if len(set(here)) == 1 else set()
        return out

    def numbers(self, text):
        """[(questions, start, end)] of the item numbers an answer names; a line counts when it starts with one, or with a yes."""
        out, at = [], 0
        for line in text.split("\n"):
            lead, every = LEAD.match(line), ALL.match(line)
            mark, skip = re.match(r"\W*\d{1,2}([.):])", line), (lead or every).end() if lead or every else len(line)
            for m in NUMBER.finditer(line[skip:]):
                sep, first, last, nth, gap, word, after = m.groups()
                answer = re.fullmatch(YES + r"|and|[^\W\d]", word, re.I) and not (len(word) == 1 and after.isdigit())
                if COUNT.match(line, skip + m.end()) or nth and (not answer or len(word) == 1 and after.isspace()):
                    continue
                n = ORDINAL[nth.lower()] if nth else int(first)
                known = [re.findall(r"\w+", _plain(b[3])) for b in self.blocks if b[0] == n and b[1]][-1:]
                own = known and len(word) > 1 and word.lower() in known[0]  # `2 blue`, never `2 days`
                if sep.isspace() and not answer and not (mark and gap[:1] == mark[1] and gap[1:2].isspace()) and not (
                        own and re.match(r"\W*\w+\s*(?:$|[\d,;.])", line[skip + m.end():])):  # `1 yes 2 blue`, never `2 colour sets`
                    continue
                if last:  # `1-3 ok` or `ok 1-3`, never `2 - 3 days`
                    yes = answer or not word and lead and re.search(r"\w", lead[0])
                    named = {self.items.get(i) for i in range(n, int(last) + 1)} if yes else set()
                else:
                    named = {self.items.get(n)} if gap.strip() or answer or not word or own else set()
                if named - {None}:
                    out.append((named - {None}, at + skip + m.end(1), at + skip + m.end()))
            at += len(line) + 1
        return out

    def mentions(self, line):
        """[(questions, start, end)] of every id, item number, range of them and ordinal in a line, answered or not."""
        out = [({i}, a, b) for i, a, b in self.ids(line, True)]
        for m in re.finditer(r"(?<![\w.-])(\d{1,2})(?:\s*[-\u2013]\s*(\d{1,2}))?(?!\w|\.\d)", line):
            if not UNIT.match(line, m.end()):
                out.append(({self.items.get(n) for n in range(int(m[1]), int(m[2] or m[1]) + 1)}, m.start(), m.end()))
        out += [({self.items.get(ORDINAL[next(filter(None, m.groups())).lower()])}, m.start(), m.end()) for m in NTH.finditer(line)]
        return sorted(((q - {None}, a, b) for q, a, b in out if q - {None}), key=lambda c: c[1:])

    def left_out(self, line):
        """The questions a line beside a yes to all names and does not answer: `2 later`, `not 2`, `hold 2`; `2 blue`, `no to 2`
        and `2: <words>` answer it."""
        groups, out = [], set()
        for q, a, b in self.mentions(line):  # `2 and 3 later` is one group
            if groups and BETWEEN.fullmatch(line[groups[-1][2]:a]):
                groups[-1] = (groups[-1][0] | q, groups[-1][1], b)
            else:
                groups.append((q, a, b))
        if len(groups) == 1 and groups[0][0] >= self.open and not re.search(r"\w", line[:groups[0][1]] + line[groups[0][2]:]):
            return out  # `yes to all: 1, 2, 3`
        for q, a, b in groups:
            before, after = re.split(r"[,;.!?()\n]", line[:a])[-1], line[b:]
            mark = re.match(r"\s*[.):=\u2013\u2014-]+\s*(?=[^\W\d])", after)
            after = re.split(r"[,;!()\n]|\.(?=\s|$)", after[mark.end():] if mark else after, maxsplit=1)[0]
            words = re.findall(r"\w+", after)
            shown = {w for block in self.blocks if block[1] in q for w in re.findall(r"\w+", _plain(block[3]))} | {"the"}
            clear = lambda t: all(w.lower() in shown or re.fullmatch(YES, w, re.I) or FILLER.fullmatch(w) for w in t)
            answered = YES_TO.search(before) or words and (
                mark and TOWARD.fullmatch(before) or re.fullmatch(YES, words[0], re.I) or re.fullmatch("[B-H]", words[0])
                or (re.fullmatch("[a-hа-е]", words[0], re.I) or words[0].lower() in shown) and clear(words[1:]))
            if not answered or PUT_OFF.search(before) or PUT_OFF.search(after):
                out |= q
        return out

    def claims(self, own):
        """[(questions, start, end)] an answer's own words name, in order: by id, number, a quote in quote marks, or `both` and
        `all` for every open question shown, those it excepts left out."""
        void = lambda a, b: re.match(r"\s*\?", own[b:]) or not re.match(r"-[a-z]\b", own[b:], re.I) and re.search(
            r"\b(?:not|не)\s+$", own[max(0, a - 9):a], re.I)  # `Q-2?` and `not Q-2` answer nothing, `not Q-2-A` speaks of Q-2
        out = [(set() if void(a, b) else {i}, a, b) for i, a, b in self.ids(own, True)] + self.numbers(own)
        out += [(q, m.start(), m.end()) for m in re.finditer(r'"([^"\n]+)"|\u201c([^\u201d\n]+)\u201d|\u00ab([^\u00bb\n]+)\u00bb', own)
                for q in [self.quoted(m[1] or m[2] or m[3])] if q]
        for m in ALL.finditer(own) if len(self.open) > 1 else ():
            word, rest = m[1].lower(), own[m.end():].split("\n")[0]
            # `да, всё` may say "that is all"
            if word in ("both", "оба", "обе") and len(self.open) != 2 or word.startswith("вс") and not re.search(
                    r"(?:на|по|со?|беру|берём)\s+вс|рекоменд", m[0], re.I) and not re.fullmatch(
                    r"\W*вс[её]\s+(?:ок|да|yes|ok)\W*", own, re.I):
                continue
            named, cut, end = set(self.open), EXCEPT.match(rest), m.end() + len(rest)  # `all but 2`, never `all, but keep it short`
            here = lambda c: m.end() <= c[1] <= end
            if cut:
                left = {i for i, _a, _b in self.ids(rest, True)} | {self.items.get(int(n)) for n in re.findall(r"(?<![\w-])\d{1,2}(?!\w)", rest)}
                left = left.union(*(q for q, _a, _b in self.mentions(rest))) if left - {None} else set()
                out = [c for c in out if not here(c)]
                named = named - left if left - {None} else set()  # what is excepted is not clear: none
            else:
                left, but = self.left_out(rest), re.match(r"\W*(?:but|но)\s+", rest, re.I)
                bare = but and re.match(r"(?:[(#]?\d{1,2}(?!\w)|[\w-]*-\d+(?![\w-])|[\s,&+/]|and\b|и\b)+(?=\W*$|[.,;!)])", rest[but.end():], re.I)
                if bare:  # `all, but 2`
                    left = left.union(*(q for q, x, _b in self.mentions(rest) if x < but.end() + bare.end()))
                if re.match(r"\W*(?:but|но)\b", rest, re.I) and (not any(map(here, out)) or left and not bare):
                    named = set()
                out = [(q - left, x, y) if here((q, x, y)) else (q, x, y) for q, x, y in out]
                named = named - left
            at = 0
            for line in own.split("\n"):  # `2 later` on a line of its own
                first = self.mentions(line)[:1] if not at <= m.start() <= at + len(line) and not at <= m.end() <= at + len(line) and not ALL.match(line) else ()
                if first and (TOWARD.fullmatch(line[:first[0][1]]) or PUT_OFF.match(line.lstrip(" \t*-"))):
                    left = self.left_out(line)
                    named, out = named - left, [(q - left, x, y) if at <= x <= at + len(line) else (q, x, y) for q, x, y in out]
                at += len(line) + 1
            out.append((named.difference(*(q for q, _a, _b in out)), m.start(), m.end()))
        each = list(re.finditer(r"\w+", own)) if not out and len(own) < 300 and IN_ORDER.fullmatch(own) else ()
        order = [q for _n, q in sorted(self.items.items())] or [b[1] for b in self.blocks if b[1] and re.match(r"\W*" + re.escape(b[1]), b[3], re.I)]
        order = [q for q in order if q in self.open]
        first, last = list(dict.fromkeys(order)), list(dict.fromkeys(order[::-1]))[::-1]
        order = first if first == last else []  # two orders shown: which one he answers is not clear
        if each and len(each) == len(order) and set(order) == self.open:
            out = [({q}, m.start(), m.end()) for q, m in zip(order, each)]
        return sorted(out, key=lambda c: c[1:])

    def answers(self, parts):
        """[(questions, the words that answer them)] of an outside turn; empty when it names none."""
        out, free = [], ""
        for quotes, own in ((q, _unmarked(own)) for q, own in parts):
            groups = []
            for q, a, b in self.claims(own):  # `1, 2: ok` is one group
                if groups and not (len(own) < 300 and IN_ORDER.fullmatch(own)) and (
                        a <= groups[-1][2] or not ALL.match(own, groups[-1][1]) and BETWEEN.fullmatch(own[groups[-1][2]:a])):
                    groups[-1] = (groups[-1][0] | q, groups[-1][1], max(b, groups[-1][2]))
                else:
                    groups.append((q, a, b))
            head = own[:groups[0][1]] if groups else own
            back = len(groups) > 1 and re.search(r"\w\s+%s\s*$" % TO, head, re.I)  # `yes to 1, no to 2`
            for i, (q, a, b) in enumerate(groups):
                end = groups[i + 1][1] if i + 1 < len(groups) else len(own)
                if back:
                    a, end = groups[i - 1][2] if i else 0, b if i + 1 < len(groups) else end
                out.append((q, own[a:end], re.search(r"\w", own[b:end]) or back))
            marked = set().union(*map(self.quoted, quotes))
            if marked:
                out.append((marked, head, re.search(r"\w", head)))
            elif not back:
                free += "\n" + head
        return [(q, words if full else free + words) for q, words, full in out]  # `ok, 1 and 2`

    def refusal(self, parts, words, about):
        """None when the turn, which holds `words`, answers the question `about`: it names it,
        and where it names others too, the words are the whole turn, stand in what it says of this one or name it themselves;
        or it names none and the text shown names `about` alone. Else why not."""
        import said_backlog
        about, answers = about.lower(), self.answers(parts)
        part = re.compile(r"(?<!\w)(?:%s)(?!\w)" % "|".join(re.escape(said_backlog._fold(w)) for w in (words, _unmarked(words))))
        turn = set().union(*(q for q, _w in answers))
        if not answers and self.open == {about}:
            return None
        if about in turn:
            whole = said_backlog._fold("\n".join(own for _q, own in parts)).strip() == said_backlog._fold(words).strip()
            if len(turn) == 1 or whole or any(about in q and part.search(said_backlog._fold(w)) for q, w in answers) or any(
                    about in q for q, _w in self.answers([([], words)])):
                return None
            return "they stand in the answer to another question: quote what the message says of %s" % self.name(about)
        numbers = {q: str(n) for n, q in self.items.items()}
        ask = sorted({q for q in self.open if any(k.lower() == q for k in self.known)} | {about}, key=lambda q: (int(numbers.get(q, 99)), q))
        by_number = all(q in numbers for q in ask)
        return "ask again, answer as: %s -- %s" % (
            ", ".join("%s <option>" % (numbers[q] if by_number else self.name(q)) for q in ask),
            "their message names %s, not %s" % (", ".join(map(self.name, sorted(turn))), self.name(about)) if turn
            else "their message names none, the text before it shows %s" % (", ".join(map(self.name, sorted(self.open))) or "none"))

    def asks(self, question):
        """True for a dialog's text whose first line begins with `<id>:` of `question`, or else each option with an id of its
        own, and that names no other."""
        first, *labels = self.lines
        at = [re.match(r"\W*%s\W*?(?:\([^)]*\)\s*)?[:.\u2013\u2014-]" % re.escape(question), t, re.I) for t in (first, *labels)]
        return (bool(at[0]) or len(labels) > 0 and all(at[1:])) and {i for i, _a, _b in self.ids(first)} <= {question.lower()}

    def listed(self, text, about, options, dialog=False):
        """How a text shows the options of `about`: {letter: id}, {number: id}, {id its text gives: the name's words}, the ids marked
        as recommended, the numbers its questions carry, and whether it gives an option the text of another. `options`: {id: its
        text in the task}."""
        q, known = re.escape(about), {o.lower(): o for o in options}
        read_as = lambda t: {o for o, own in options.items() if _labels(t) & _labels(own)}
        lines, now = [], about if dialog else None
        for line in text.split("\n"):  # options written on one line are read as a list
            cuts = [m.start() for m in re.finditer(r"(?<![\w-])%s-\w+\s*(?:\([^)\n]*\)\s*)?\W{0,3}:" % q, line, re.I)
                    if re.search(r"[^\W\d]", line[:m.start()])]
            lines += [line[a:b] for a, b in zip([0, *cuts], [*cuts, len(line)])]
        letters, numbers, texts, marked, asked, wrong = {}, {}, {}, set(), set(), False
        for line in lines:
            m = re.match(r"\W*(?:(\d{1,2})[.)]\W+)?(%s-[\w-]*\w)(?![\w-])(.*)" % q, line, re.I)
            got = [i for i, _a, _b in self.ids(line)]
            if m:
                now, n, opt, said = about, m[1], known.get(m[2].lower(), m[2]), re.sub(r"^\s*\([^)]*\)", "", m[3])
                wrong |= opt in options and bool(read_as(said)) and opt not in read_as(said)
            elif got:
                now, item = self.name(got[0]), ITEM.match(line)
                asked |= {int(item[1])} if item else set()
                continue
            elif now is None or now.lower() != about.lower():
                continue
            else:
                m = re.match(r"\W*(?:(\d{1,2})[.)]\W+)?(?:(?:(?:option|variant|вариант)\s+)?([^\W\d_])\W{0,3}[.):]\s)?(.*)", line, re.I)
                n, said, own = m[1], m[3], read_as(m[3])
                if len(own) != 1 or m[2] and known.get("%s-%s" % (about.lower(), ALIKE.get(m[2].lower(), m[2].lower()))) not in own:
                    wrong |= bool(m[2] and own)
                    continue
                opt = own.pop()
                if not m[2]:  # shown with no letter: a letter would name nothing he saw
                    texts.setdefault(opt, set()).update(_labels(said))
                    numbers.update({int(n): opt} if n else {})
                    marked |= {opt} if MARKED.search(line) else set()
                    continue
            letters[opt[len(about) + 1:].lower()] = opt
            numbers.update({int(n): opt} if n else {})
            texts.setdefault(opt, set()).update(_labels(said))
            marked |= {opt} if MARKED.search(line) else set()
        return letters, numbers, texts, marked, asked, wrong

    def choice(self, parts, about, options, dialog=False):
        """(the option of `about` an outside turn names, "") or (None, why it names no one option), for a turn that answers
        `about`: by the option's id, its letter, its number or its text as shown, or by a yes when the text just shown marks one
        option as recommended. Only these forms are read; any other words name nothing."""
        none, more = (None, NO_OPTION), (None, "names more than one of the question's options")
        letters, numbers, texts, marked, asked, wrong = self.listed("\n".join(self.lines), about, options, dialog)
        if not texts:  # the letters of an older message still count, its mark does not
            for old in reversed(self.older):
                letters, numbers, texts, _marked, _asked, wrong = self.listed(old, about, options)
                if texts:
                    break
        if wrong:
            return None, "was given to a question whose options read otherwise than in the task: it names none of them"
        names = {}
        for opt, text in options.items():
            for words in _labels(text) | texts.get(opt, set()):
                names.setdefault(words, set()).add(opt)
        names = {_label_re(w): (next(iter(o)), len(w)) for w, o in sorted(names.items(), key=lambda kv: -len(kv[0])) if len(o) == 1}
        whole = re.sub(r"[*`]", "", "\n".join(own if dialog else _unmarked(own) for _q, own in parts)).strip()
        if dialog and whole in [re.sub(r"[*`]", "", x).strip() for x in self.lines[1:]]:  # he picked a label: it is read as a line of the list
            _l, _n, one, _m, _a, _w = self.listed(whole, about, options, True)
            return (next(iter(one)), "") if len(one) == 1 and set(one) <= set(options) else none
        ref = "|".join([re.escape(about), *(re.escape(b) for b, k in self.bare.items() if k == about.lower())])
        ids = {o: re.compile(r"(?<![\w-])(?:%s)-%s(?![\w-])" % (ref, re.escape(o[len(about) + 1:])),
                             re.I if sum(x.lower() == o.lower() for x in options) == 1 else 0) for o in options}
        answers = self.answers(parts)
        turn = set().union(*(q for q, _w in answers))
        said = [whole] if turn <= {about.lower()} else [re.sub(r"[*`]", "", w).strip() for q, w in answers if about.lower() in q]
        if sum(bool(p.search(whole)) for p in ids.values()) > 1:
            return more
        if re.search(DOUBT + r"[^,;.\n]*(?<![\w-])(?:%s)(?![\w]|-\d)" % ref, whole, re.I):
            return none

        def option(text, at):
            """(the option that stands at a place of a text, its end)."""
            for o, pat in ids.items():
                m = pat.match(text, at)
                if m:
                    return o, m.end()
            for pat, (o, _n) in names.items():
                m = pat.match(text, at)
                if m and ENDS.match(text, m.end()):
                    return o, m.end()
            m = re.compile(r"(\d{1,2})(?!\d)|([^\W\d_][\w]*)").match(text, at)
            o = m and (numbers.get(int(m[1])) if m[1] and int(m[1]) not in asked else letters.get(ALIKE.get(m[2].lower(), m[2].lower())) if m[2] else None)
            if o not in options:
                return None
            own = [e.end() for pat, (x, _n) in names.items() if x == o for e in [pat.match(text, m.end() + len(re.match(r"\W*", text[m.end():])[0]))] if e]
            end = max([m.end(), *own])
            return (o, end) if ENDS.match(text, end) else None

        def one(text):
            """The option one answer names, `None` for a yes that names none, else `none` or `more`."""
            at, sure = 0, False
            stop = re.search(DOUBT + r"|\?", text, re.I)
            starts = [m.end() for m in re.finditer(r"[.!\n]\s*", text[:stop.start()] if stop else text)]
            starts = [a for a in starts if any(p.match(text, LEAD_IN.match(text, a).end()) for p in ids.values())]  # a sentence before `Q-1-A` says nothing of it
            if starts and not any(p.search(text[:starts[0]]) for p in ids.values()):
                text = text[starts[0]:]
            while True:
                at += len(re.match(r"[\s,.:;=!()#\"'\u201c\u201d\u2019\u00ab\u00bb\u2013\u2014-]*", text[at:])[0])
                if at >= len(text):
                    return None if sure else none
                got = option(text, at)
                if got:
                    break
                every = ALL.match(text[at:]) if len(self.open) > 1 else None
                m = (SURE.match(text, at) or FILLER.match(text, at) or re.compile(r"(?:%s)(?![\w-])" % ref, re.I).match(text, at)
                     or re.compile(r'"[^"\n]+"|\u201c[^\u201d\n]+\u201d|\u00ab[^\u00bb\n]+\u00bb').match(text, at - 1 if at else 0))
                if every and not m:
                    if NO.search(every[0]):
                        return none
                    sure, at = True, at + every.end(1)
                    at += len(re.match(CLOSE + "*", text[at:])[0])
                    if EXCEPT.match(text, at) or EXCEPT.match(text[at:].lstrip()):
                        return None
                    at += len(re.match(r"(?:\s+(?:of\s+them|two|three|два|две|три|the|questions|вопрос\w*|пункт\w*))*", text[at:], re.I)[0])
                    continue
                if m:
                    sure, at = sure or bool(SURE.match(text, at)), m.end()
                    continue
                m = re.compile(r"(\d{1,2})(?:\s*[-\u2013]\s*(\d{1,2}))?(?!\d)").match(text, at)
                nth = None if m else re.compile(r"(first|second|third|перв|втор|трет)\w*", re.I).match(text, at)
                n = int(m[1]) if m else ORDINAL[nth[1].lower()] if nth else None
                if n is None or n in numbers or not (n in asked and (m or len(asked) > 1) or m and n == 1 and not asked):
                    return none  # a number of a shown question says which one he answers; any other says nothing clear
                at = (m or nth).end()
            opt, end = got
            tail = text[end:]
            if others(tail, opt, True):
                return more
            first = re.split(r"[.!;\n]", tail, maxsplit=1)[0]
            own = {w for ws in _labels(options[opt]) | texts.get(opt, set()) for w in ws}
            near = {w for o in options if o != opt for ws in _labels(options[o]) for w in ws if len(w) > 3} - own  # `the table one`
            known = lambda t: all(w.lower() in own or SURE.fullmatch(w) or FILLER.fullmatch(w) or re.fullmatch(r"\d|good|great|instead|continue|поехали|продолжай", w, re.I) for w in re.findall(r"\w+", t))
            by_id = any(p.search(text[max(0, at - len(about) - 1):end]) for p in ids.values())
            if not known(first if by_id else tail) or BACK.search(tail) or OTHER.search(tail) or near & set(re.findall(r"\w+", tail.lower())):
                return none  # only the option's id may be followed by sentences on other things
            if "?" in first or re.match(r"[^,;.\n]*%s|\W*(?:(?:but|но)\W+)?%s" % (DOUBT, DOUBT), tail, re.I):
                return none
            return opt

        def others(text, opt, near):
            """True when a text names an option other than `opt`; `near`, the words right after the answer, also by a letter."""
            for pat, (o, _n) in names.items():
                text = pat.sub(" ", text) if o == opt else text
            if any(p.search(text) for o, p in ids.items() if o != opt) or any(
                    pat.search(text) for pat, (o, n) in names.items() if o != opt and (near or n > 1)):
                return True
            for m in re.finditer(r"(?<![\w'\u2019-])\w+(?![\w'\u2019-])", text) if near else ():
                o = letters.get(ALIKE.get(m[0].lower(), m[0].lower()))
                article = m[0] in "aAаА" and re.match(r"\s+\w", text[m.end():]) and (m[0] in "aа" or re.search(r"(?:^|[.!?\n])\s*$", text[max(0, m.start() - 3):m.start()]))
                if o and o != opt and not article:
                    return True
            return False
        cited = {o for quotes, _own in parts for t in quotes for o in options if ids[o].search(t) or any(
            x == o and pat.search(t) for pat, (x, _n) in names.items())}
        found = [next(iter(cited)) if len(cited) == 1 and f is None else f for f in map(one, said)]  # `> the option`, then a yes
        bad = next((f for f in found if isinstance(f, tuple)), none if not found else None)
        if bad:
            return bad
        if None in found and len(marked) != 1:
            return None, NO_OPTION + NO_MARK
        found = {next(iter(marked)) if f is None else f for f in found}
        if len(cited) == 1 and found != cited or len(said) and len(turn) > 1 and re.search(r"\b(?:actually|scratch|cancel|передум\w*|отмен\w*)\b", whole, re.I):
            return none
        by_id = any(ids[o].search(whole) for o in found if o in ids)
        last = max((i for i, (q, _w) in enumerate(answers) if about.lower() in q), default=0)
        for _q, words in answers[last + 1:]:  # what follows the answer to another question may speak of this one
            after = re.split(r"^[^,;.\n]*(?:[,;.\n]|$)", re.sub(r"^\d{1,2}[.):]*", "", words.strip(" \t\n(#*-")).strip(), maxsplit=1)[-1]
            if after and (BACK.search(after) or re.match(r"[^,;.\n]*" + DOUBT, after, re.I) or not by_id and not all(
                    len(w) == 1 or SURE.fullmatch(w) or FILLER.fullmatch(w) for w in re.findall(r"\w+", after))):
                return none
        if len(found) != 1 or others(whole, next(iter(found)), False):
            return more
        return (next(iter(found)), "") if found <= set(options) else none

    def name(self, question):
        return next((k for k in self.known if k.lower() == question), question.upper())


def _dialogs(rec):
    """{call id: {question: its text and its options' labels}} of the dialogs one transcript record of the agent opens."""
    if rec.get("type") != "assistant" or rec.get("isSidechain"):
        return {}
    calls = [b for b in (rec.get("message") or {}).get("content") or [] if isinstance(b, dict) and b.get("name") == "AskUserQuestion"]
    return {b["id"]: {q["question"]: "\n".join([" ".join(q["question"].split()), *(str(o.get("label")) for o in q.get("options") or [])])
                      for q in b["input"]["questions"]} for b in calls if "answers" not in b["input"]}  # an answer in the call is the agent's


def _picks(rec, asked):
    """[(the dialog's question as `_dialogs` gives it, the operator's answer)] of the host's result of a dialog in `asked`."""
    res = rec.get("toolUseResult")
    if rec.get("type") != "user" or rec.get("isSidechain") or not isinstance(res, dict) or not isinstance(res.get("answers"), dict):
        return []
    calls = [b.get("tool_use_id") for b in (rec.get("message") or {}).get("content") or []
             if isinstance(b, dict) and b.get("type") == "tool_result" and not b.get("is_error")]
    return [(asked[c][q], a) for c in calls if c in asked for q, a in res["answers"].items() if q in asked[c] and isinstance(a, str)]


def _day(rec):
    """The local day of a transcript record, or "" when it carries no time."""
    import datetime
    try:
        return datetime.datetime.fromisoformat(str(rec.get("timestamp")).replace("Z", "+00:00")).astimezone().date().isoformat()
    except ValueError:
        return ""


def operator_words(root, words, session, about=None, closed=(), lifts=None, past=None, typed=False, turns=None):
    """None when `words` (one line, of any length) stand as whole words in a turn that came in from outside the agent
    in `session`, whose transcript file is found by its id in the root's store folders or any project folder of the store,
    else (the option it fails on, the reason). Words of the agent the turn quotes are not its own. With `about`, a question's
    id, that turn answers it (`_Shown.refusal`). `closed`: other questions that no longer wait; `lifts`: for each other
    question of the log, the words of its lift in this session, or "": once a turn gave them, it no longer waits; `past`: {question:
    the day of its lift by a record or in another session}: it no longer waits after that day, or once this
    session wrote the line. With `typed`, a message of another session does not count, nor does a pick: the operator's pick in the
    agent's own dialog answers the one question that dialog names. `turns`: a list that takes every turn that answers `about`, in
    order, as (what was shown, the turn's parts, whether it is a pick), and None where the agent then wrote the lift line."""
    import json
    import said_backlog  # the backlog engine's store and folding; lazy
    if not (words or "").strip() or "\n" in words or "\r" in words:
        return "--words", "the principal's words, one line, are needed"
    if not session or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*", session, re.ASCII):
        return "--session", "the session id of the principal's words (letters, digits, dashes) is needed"

    def whole(w):  # whole words: `ok` is not in `token`
        return re.compile(r"(?<!\w)%s(?!\w)" % re.escape(said_backlog._fold(w)))
    want, lifts, past = whole(words), {q: w and (whole(w), w) for q, w in (lifts or {}).items()}, past or {}
    ids, why = {about or "", *lifts} - {""}, "not words from outside the agent in session %s" % session
    for path in _session_files(os.path.realpath(os.path.abspath(root)), session):
        told, start, answered, settled = {False: [], True: []}, {False: 0, True: 0}, {False: False, True: False}, set(closed)
        asked = {}
        before = {}  # each short turn, by its words alone: the text it answered
        try:
            with open(path, encoding="utf-8", errors="replace") as h:
                for line in h:
                    cites = []
                    try:
                        rec = json.loads(line)
                        text = _outside_text(rec, cites)
                        for peer in (False, True) if about and text is None else ():
                            new = _told(rec, peer)
                            if new.strip():  # the text just before an answer: all since the answer before it
                                start[peer] = len(told[peer]) if answered[peer] else start[peer]
                                told[peer].append(new)
                                answered[peer] = False
                        if text is None:
                            asked.update(_dialogs(rec))
                            for question, pick in _picks(rec, asked) if not typed else ():
                                shown, own, folded = _Shown(question, [], ids, settled), [([], pick)], said_backlog._fold(pick)
                                if want.search(folded):
                                    if not about or shown.asks(about) and not shown.refusal(own, words, about):
                                        if turns is None:
                                            return None
                                        turns.append((shown, own, True))
                                    why = "a pick answers only the question whose id its dialog begins with: ask again, `%s: ...`" % about
                                settled |= {q for q, w in lifts.items() if w and w[0].search(folded) and shown.asks(q)}
                            if turns and rec.get("type") == "assistant" and re.search(r"(?<![\w-])%s lifted-by:" % re.escape(about), line):
                                turns.append(None)
                            if past and rec.get("type") == "assistant" and "lifted-by:" in line:
                                settled |= {q for q in past if re.search(r"(?<![\w-])%s lifted-by:" % re.escape(q), line)}
                            continue
                        parts = _parts(text, cites)
                        peer, folded = _from_peer(rec), said_backlog._fold("\n".join(own for _q, own in parts))
                    except (ValueError, RecursionError, AttributeError, TypeError):  # a record of another shape does not count
                        continue
                    hit, same = want.search(folded), " ".join(re.findall(r"\w+", folded))
                    if hit and typed and peer:
                        why, hit = "sent by another session, not typed by the operator in session %s" % session, None
                    if hit and not about:
                        return None
                    if not hit and any(want.search(said_backlog._fold(q)) for quotes, _own in parts for q in quotes):
                        why = "words of the agent that the message quotes, not its own"
                    if hit or any(w and w[0].search(folded) for w in lifts.values()):
                        settled |= {q for q, day in past.items() if day < _day(rec)}
                        shown = _Shown("\n".join(told[peer][start[peer]:]), told[peer][:start[peer]], ids, settled)
                        bad = hit and shown.refusal(parts, words, about)
                        if hit and not bad:
                            if turns is None:
                                return None
                            turns.append((shown, parts, False))
                        elif hit:
                            again = bad.startswith("ask again") and any(
                                about.lower() == q for q, _a, _b in shown.ids(before.get(same, "")))
                            why = bad.replace(" -- ", " -- the same answer was refused before, say so; ", 1) if again else bad
                        settled |= {q for q, w in lifts.items() if w and w[0].search(folded) and not shown.refusal(parts, w[1], q)}
                    if about and len(same) < 200:
                        before[same] = before.get(same, "") + "\n" + "\n".join(told[peer][start[peer]:])
                    answered[peer] = True
        except OSError:
            continue
    return None if any(turns or ()) else ("--words", why)


def chosen(root, words, session, about, options, done=False, **how):
    """(the option of question `about` the operator's answer names, "") or (None, why): of the turns that hold `words` and answer
    `about`, the last one that speaks of its option decides. `options`: {id: its text}; `done`: the task is closed, what was said
    after its lift line was written is about other things; `how`: `operator_words`."""
    turns = []
    if operator_words(root, words, session, about=about, turns=turns, **how):
        return None, NO_OPTION
    if done and None in turns:
        turns = turns[:len(turns) - turns[::-1].index(None)]
    read = [(shown, shown.choice(parts, about, options, pick)) for shown, parts, pick in filter(None, turns)]
    if not read:
        return None, NO_OPTION
    # an `ok` to a text that shows no option (`Q-1 is lifted. Shall I go on?`) takes nothing back
    spoke = [r for shown, r in read if r[0] or not r[1].endswith(NO_MARK) or shown.listed("\n".join(shown.lines), about, options)[2]]
    return spoke[-1] if spoke else read[-1][1]


def record_quotes(root, cite, words):
    """None when line `<path>:<line>`, the path from the lane root, quotes `words`: in quote marks or on a `>` line; else why
    not. Words shorter than 12 characters decide nothing away from their question."""
    path, _, n = cite.rpartition(":")
    try:
        with open(os.path.join(root, path), encoding="utf-8", errors="replace") as h:
            text = h.read()
        line = text.split("\n")[int(n) - 1] if int(n) > 0 else ""
    except (OSError, ValueError, IndexError):
        line = ""
    if not line.strip():
        return "no such line"
    if "lifted-by:" in line or re.search(r"\[record:\s*%s\s*\]" % re.escape(cite), text):
        return "a lift line, or a line of the log it lifts, is no record"
    if path.endswith(".jsonl"):
        return "a transcript is no record"
    if re.search(r"\b(?:superseded|withdrawn|revoked)(?:\s*[:.)\]*-]|\W+by\b|\s*$)|~~", line, re.I):
        return "that line no longer stands"
    if len(_plain(words)) < 12:
        return "words this short decide nothing away from their question"
    spans = [line] if line.lstrip().startswith(">") else [
        s for found in re.findall(r'"([^"]+)"|\u201c([^\u201d]+)\u201d|\u00ab([^\u00bb]+)\u00bb', line) for s in found]
    if not any(re.search(r"(?<!\w)%s(?!\w)" % re.escape(_plain(words)), _plain(s)) for s in spans):
        return "it does not quote these words"
    return None


RELEASE_DEPTH = 20
CHANGELOG_LINE = re.compile(r"[-+](## \[.*|\[[^\]]+\]: \S+|\s*)$")
VERSION_LINE = re.compile(r'[-+]\s*("version"\s*:\s*"[^"]*",?|version\s*=\s*"[^"]*"\s*(?:#.*)?)\s*$')
TOML_OWN = ("package", "workspace.package", "project", "tool.poetry")
NPM_LOCK = ("package-lock.json", "npm-shrinkwrap.json")
TOML_LOCK = ("Cargo.lock", "uv.lock")
LOCAL_PACKAGE = re.compile(r"""\[\[package\]\]\r?\n(?![\s\S]*^source = (?!\{ (?:editable|virtual) = "(?!\.\.)))""", re.M)
# the files whose version is the package's own; a version in any other file is a change of what runs
OWN_VERSION = ("package.json", "plugin.json", "marketplace.json", "manifest.json", "composer.json", "deno.json", "jsr.json",
               "pyproject.toml", "Cargo.toml") + NPM_LOCK + TOML_LOCK


def without_own_version(name, text, crates=()):
    """The file's text or data without the version of the lane's own packages: a dependency's version stays in it. None
    when it cannot be read. crates: the package names the lane's own Cargo.toml files give; a Cargo.lock does not say
    whether a package with no source is the lane's."""
    base = os.path.basename(name)
    if base.endswith(".json"):
        try:
            data = json.loads(text)
        except (ValueError, RecursionError):
            return None
        if not isinstance(data, dict):
            return data
        mine = [data]
        if base == "marketplace.json":  # it names the version of each plugin; one it ships has a `./` source
            plugins = data.get("plugins")
            meta = data.get("metadata")
            based = isinstance(meta, dict) and str(meta.get("pluginRoot", "")).startswith("./")  # then a bare name is a folder in it
            mine += [meta] + [p for p in (plugins if isinstance(plugins, list) else []) if isinstance(p, dict)
                              and isinstance(p.get("source"), str) and ".." not in p["source"].split("/")
                              and (p["source"].startswith("./") or based and re.fullmatch(r"[\w.-]+(/[\w.-]+)*/?", p["source"]))]
        if base in NPM_LOCK and isinstance(data.get("packages"), dict):  # the root and the workspaces
            mine += [p for k, p in data["packages"].items() if not {"node_modules", ".."} & set(k.split("/"))]
        for d in mine:
            if isinstance(d, dict):
                d.pop("version", None)
        return data
    if base in TOML_LOCK:  # one block a package: a local one has no source, or the folder itself as its source
        blocks = re.split(r"(?m)^(?=\[)", text)
        def own(b):
            named = re.search(r'(?m)^name = "([^"]*)"', b)
            return LOCAL_PACKAGE.match(b) and named and (base != "Cargo.lock" or named.group(1) in crates)
        return [re.sub(r"(?m)^version = .*$", "", b) if own(b) else b for b in blocks]
    out, table = [], ""
    for ln in text.split("\n"):
        m = re.match(r"\s*\[+\s*([^\]]+?)\s*\]+", ln)
        table = m.group(1) if m else table
        if not (table in TOML_OWN and re.match(r"\s*version\s*=", ln)):
            out.append(ln)
    return out


def version_only(root, path, old, now):
    """True when only own version fields and CHANGELOG headings changed between the record's store `old` and the lane's
    store `now`: such a release leaves the tests and the reads of the record standing. Reads only."""
    if not old or " dirty " in now or not now.startswith("tree "):
        return False
    phys = os.path.realpath(os.path.abspath(root))

    def lane_block(rev):
        b = subprocess.run(["git", "-C", phys, "show", rev + ":./CLAUDE.md"], capture_output=True)
        return claude_sections(phys, ("Lane",), b.stdout.decode("utf-8-sig", "surrogateescape") if b.returncode == 0 else "")

    held = os.path.realpath(os.path.join(phys, "CLAUDE.md"))
    lane_in_git = git_top(os.path.dirname(held)) == git_top(phys)
    lane = claude_sections(phys, ("Lane",))
    working = (lane_key(phys, "working") or "").strip().strip("`'\"").split("<", 1)[0].strip().strip("/")
    skip = os.path.realpath(os.path.join(phys, working)) if working else None
    leave = feature_file(phys)
    spec = [m.strip("`'\"") or "." for m in (mount_list(lane_key(phys, "mounts")) or ["."])
            if not mount_repo(phys, m.strip("`'\""))] + ["CHANGELOG.md"]

    def git_out(*args):
        r = subprocess.run(["git", "--literal-pathspecs", "-C", phys] + list(args), capture_output=True)
        return r.stdout if r.returncode == 0 else None

    # no rename pairs (a moved file is a removed one too), and no git config that hides a change
    plain = ("diff", "--no-renames", "--no-relative", "--no-ext-diff", "--no-textconv", "--no-color", "--ignore-submodules=none")
    top = git_top(phys)

    def crates():
        """The package names of the lane's own Cargo.toml files at HEAD."""
        out = set()
        for n in (git_out("ls-tree", "-r", "-z", "--name-only", "HEAD", "--", *spec) or b"").split(b"\0"):
            if os.path.basename(os.fsdecode(n)) == "Cargo.toml":
                text = (git_out("show", "HEAD:./" + os.fsdecode(n)) or b"").decode("utf-8", "replace")
                m = re.search(r"(?ms)^\[package\]\s*$(.*?)(?=^\[|\Z)", text)
                m = m and re.search(r'(?m)^\s*name\s*=\s*"([^"]+)"', m.group(1))
                out |= {m.group(1)} if m else set()
        return out

    def bump(rev):
        names = git_out(*plain, "--name-only", "-z", rev, "HEAD", "--", *spec)
        if names is None or top is None:
            return False
        for name in [os.path.relpath(os.path.join(top, os.fsdecode(n)), phys) for n in names.split(b"\0") if n]:
            full = os.path.join(phys, name)
            real = os.path.join(os.path.realpath(os.path.dirname(full)), os.path.basename(full))  # as tree_entries reads it
            if real == os.path.realpath(path) or (skip and inside(real, skip)) or leave(name) or name == "CLAUDE.md":
                continue
            base = os.path.basename(name)
            shape = CHANGELOG_LINE if base == "CHANGELOG.md" else VERSION_LINE if base in OWN_VERSION else None
            body = git_out(*plain, "-U0", rev, "HEAD", "--", name)
            if shape is None or body is None:
                return False
            head, _, hunks = ("\n" + body.decode("utf-8", "replace")).partition("\n@@")
            changed = [ln for ln in hunks.split("\n") if ln[:1] in ("+", "-")]
            if "\nnew mode " in head or not changed or any(not shape.match(ln) for ln in changed):
                return False
            if shape is VERSION_LINE:
                mine = crates() if base == "Cargo.lock" else ()
                was, new = [without_own_version(name, (git_out("show", r + ":./" + name) or b"").decode("utf-8", "replace"), mine)
                            for r in (rev, "HEAD")]
                if was is None or was != new:
                    return False
        return not lane_in_git or lane_block(rev) == lane_block("HEAD") == lane

    revs = subprocess.run(["git", "-C", phys, "rev-list", "--max-count=%d" % RELEASE_DEPTH, "HEAD"],
                          capture_output=True, text=True).stdout.split()
    for rev in revs:  # newest first: the first commit with another change behind it ends the search
        if not bump(rev):
            return False
        if identity(phys, path, rev) == old:
            return True
    return False


def load(path):
    """(store identity or None, rows, history) of a record; None when the record is absent."""
    try:
        with open(path, encoding="utf-8-sig") as fh:
            lines = [ln.rstrip("\r") for ln in fh.read().split("\n")]
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as e:
        raise Error("cannot read the record %s (left as it is): %s" % (path, e))
    first = lines[0] if lines else ""
    if first.startswith("store: "):
        store = first[len("store: "):].partition(" sources ")[0].strip()  # an older record's sources part is read past
    elif first.startswith("head: "):
        old = first[len("head: "):].strip()
        store = None if old in ("", "none") else "git " + old
    else:
        store = None
    rows = [ln for ln in lines[1:] if ln.startswith(ROW_KINDS)]
    history = [ln for ln in lines[1:] if ln.startswith(("round: ", "fr-target: ")) or (ln.startswith("matrix@") and ": " in ln)]
    return store, rows, history


def write(path, store, rows, history):
    """Write the whole record atomically: a fresh temp file in its folder, flushed to disk, then renamed over it."""
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".gate-record-", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write("store: %s\n" % store)
            for ln in rows + history:
                fh.write(ln + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        mask = os.umask(0)
        os.umask(mask)
        os.chmod(tmp, 0o666 & ~mask)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def update(path, root, mutate, expect=None):
    """Rewrite the record at the current store: of another store's rows only the feature read's and a skill-doctor row
    whose file is unchanged stay (sd_holds), history kept,
    mutate(store, rows, history). With `expect` (the identity the caller validated its rows at), a store that differs
    now is Moved: nothing is written."""
    store = identity(root, path)
    if expect is not None and store != expect:
        raise Moved("the lane's store changed while the rows were validated (%s, now %s)" % (expect, store))
    prior = load(path)
    rows, history = [], []
    if prior is not None:
        rows = prior[1] if prior[0] == store or version_only(root, path, prior[0], store) else [
            ln for ln in prior[1] if ln.startswith("feature-review: ") or sd_holds(root, ln)]
        history = prior[2]
    rows, history = mutate(store, rows, history)
    write(path, store, rows, history)
    return store


SD_ROW = re.compile(r"skill-doctor: (\S+) open-P1=([0-9]+) reviewer=(\S+)(?: base=([0-9a-f]{40}))?(?: file=([0-9a-f]{40}))?")


def sd_holds(root, line):
    """True when a skill-doctor row names the digest its file has now; a row of an older form names none."""
    m = SD_ROW.fullmatch(line)
    return bool(m and m.group(5)) and file_digest(os.path.join(root, m.group(1))) == m.group(5)


def round_fields(line):
    """{key: value} of a `round: ` line."""
    out = {}
    for pair in line[len("round: "):].split(", "):
        k, sep, v = pair.partition("=")
        if sep:
            out[k] = v
    return out


def matrix_ok(line):
    body = line.split(": ", 1)[1] if ": " in line else ""
    cells = body.split(" | ")
    if len(cells) != 4 or not cells[0].strip():
        return False
    for cell, label in zip(cells[1:], ("covers:", "rules-applied:", "reviewer:")):
        if not cell.startswith(label) or not cell[len(label):].strip():
            return False
    return True


def gate_row_ok(line):
    """`<unit> exit=<n> <status> [ids]` (the unit may hold spaces), a declared `<unit> skip (<reason>)`, or a unit left
    out of a selected run, `<unit> skipped (not selected)`."""
    body = line[len("gate-recompute: "):]
    left_out = " skipped (not selected)"
    if body.endswith(left_out):
        return bool(body[:-len(left_out)].strip())
    unit, sep, reason = body.partition(" skip (")
    if sep:
        return bool(unit.strip()) and reason.endswith(")") and bool(reason[:-1].strip())
    parts = body.split()
    for i, p in enumerate(parts):
        if p.startswith("exit="):
            return i > 0 and p[5:].lstrip("-").isdigit() and i + 1 < len(parts) and parts[i + 1] in STATUSES
    return False


def check(root, path, reads, ident=None):
    for r in reads:
        if r not in READS:
            raise Error("unknown read %s" % r)
    rec = load(path)
    if rec is None:
        return 1, "gate owed"
    if not reads or any(r != "feature-review" for r in reads):  # the feature read alone does not compare the store
        lane = ident or identity(root, path)
        if rec[0] != lane and not version_only(root, path, rec[0], lane):
            return 1, "gate owed"
    store, rows, history = rec
    owed = []
    for r in reads:
        if r == "gate-recompute":
            mine = [ln for ln in rows if ln.startswith("gate-recompute: ")]
            ok = bool(mine) and all(gate_row_ok(ln) for ln in mine)
        elif r == "feature-review":
            state = fr_state(root, path, rec)
            ok = state == "current" or no_read(root, rec)
            if state == "FAIL":
                r = "feature-review FAIL"  # its own owed line: the FAIL rows go to tasks, then a recheck
        else:
            rounds = [round_fields(ln) for ln in history if ln.startswith("round: ")]
            last = rounds[-1] if rounds else {}
            snap = [ln for ln in history if ln.startswith("matrix@%s: " % last.get("n", "?"))]
            ok = (last.get("store") == store or version_only(root, path, last.get("store"), lane)) and bool(snap) and all(matrix_ok(ln) for ln in snap)
        if not ok:
            owed.append(r)
    if owed:
        return 1, "Inspect owed: " + ", ".join(owed)
    return 0, "current"


STORE_LINE = re.compile(r"(?mi)^[-*\s]*\**store:[ *`]*(?:store: )?((?:tree|content) [0-9a-f]{64}(?: dirty [0-9a-f]{64})?)(?![0-9a-f])")
OLD_STORE_ROW = re.compile(r"(?m)^\|.*gate_recompute\.sh.*\bstore: ((?:tree|content) [0-9a-f]{64}(?: dirty [0-9a-f]{64})?)(?![0-9a-f])")


def stands(root, path, qa_report):
    """(exit, line): `current` when the checks of the review-qa report ran on the lane as it stands, else `gate owed: <why>`."""
    try:
        with open(qa_report, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError as e:
        raise Error("cannot read the report %s: %s" % (qa_report, e))
    found = STORE_LINE.findall(text) or OLD_STORE_ROW.findall(text)  # the report's own line, never one quoted in a remark
    if not found:
        return 1, "gate owed: the report names no store it ran on"
    lane = identity(root, path)
    if found[-1] == lane or version_only(root, path, found[-1], lane):
        return 0, "current"
    return 1, "gate owed: the report ran on %s, the lane is at %s" % (found[-1], lane)


def report(root, path):
    """The Inspect report of the record at path, derived from the record and the lane's store on every call and never
    written: {record, store, lane, state, owed, sections}. state is the check line over every read; each section (the
    three reads, then the skill-doctor rows) carries a status and its rows. A read the check line names, a run that
    left a unit out, a FAIL row, an open P1 or a moved store reads owed; no read is current that the check line does not
    name current; a skill-doctor row is judged by its own file."""
    rec = load(path)
    lane = identity(root, path)
    rep = {"record": path, "store": None, "lane": lane, "moved": True, "state": "gate owed", "owed": [], "sections": []}
    if rec is None:
        rep["owed"].append("gate owed: no record")
        return rep
    store, rows, history = rec
    rep["store"] = store
    moved = store != lane and not version_only(root, path, store, lane)
    rep["moved"] = moved
    if moved:
        rep["owed"].append("gate owed: the record is at %s, the lane at %s" % (store or "no store", lane))
        named = set(READS)
    else:
        rep["state"] = check(root, path, READS, ident=lane)[1]
        named = set(rep["state"][len("Inspect owed: "):].split(", ")) if rep["state"].startswith("Inspect owed: ") else set()
        if named:
            rep["owed"].append(rep["state"])
    stale = "not current (store %s)" % (store or "none")

    def mine(prefix):
        return [ln[len(prefix):] for ln in rows if ln.startswith(prefix)]

    gr = mine("gate-recompute: ")
    left = [r for r in gr if r.endswith(" skipped (not selected)")]
    failed = [r.split(" exit=")[0] for r in gr if " exit=" in r and r.split(" exit=")[1].split()[1:2] == ["FAIL"]]
    if moved:
        st = stale
    elif "gate-recompute" in named:
        st = "owed"
    elif left:
        st = "owed: %d unit(s) not selected, a full run owed" % len(left)
        rep["owed"].append("gate-recompute owed: a full run (%d unit(s) not selected)" % len(left))
    elif failed:
        st = "FAIL: %d unit(s)" % len(failed)
        rep["owed"].append("gate-recompute FAIL: " + ", ".join(failed))
    else:
        st = "current, %d row(s)" % len(gr)
    rep["sections"].append(("gate-recompute", st, gr))

    rounds = [ln for ln in history if ln.startswith("round: ")]
    last = round_fields(rounds[-1]) if rounds else {}
    snap = [ln for ln in history if ln.startswith("matrix@%s: " % last.get("n", "?"))]
    st = stale if moved else ("owed" if "matrix" in named else "current, round %s" % last.get("n"))
    rep["sections"].append(("matrix", st, rounds[-1:] + snap))

    fr = mine("feature-review: ")
    state = fr_state(root, path, rec)
    if state == "FAIL":
        st = "owed: verdict FAIL, each FAIL row goes to a new task, then a recheck"
    elif state == "owed":
        st = "not read: " + NO_DIFF if no_read(root, rec) else "owed"
    else:
        st = "current, verdict PASS"
    rep["sections"].append(("feature-review", st, fr))

    held = [ln for ln in rows if ln.startswith("skill-doctor: ") and (
        sd_holds(root, ln) if " file=" in ln else not moved)]  # a row belongs to its file, not to the store
    fallen = [ln.split(" ")[1] for ln in rows if ln.startswith("skill-doctor: ") and ln not in held]
    sd = [ln[len("skill-doctor: "):] for ln in held]
    open_p1 = [r.split(" ")[0] for r in sd if not re.search(r" open-P1=0( |$)", r)]  # no count reads open
    if fallen:
        rep["owed"].append("skill-doctor owed: changed since its review: " + ", ".join(fallen))
    if open_p1:
        st = "owed: open P1 in %d file(s)" % len(open_p1)
        rep["owed"].append("skill-doctor owed: open P1 in " + ", ".join(open_p1))
    elif fallen:
        st = "owed: %d file(s) changed since the review" % len(fallen)
    else:
        st = "%d row(s), open-P1=0" % len(sd)
    rep["sections"].append(("skill-doctor", st, sd))
    return rep


def report_text(rep, root=None):
    """The report as lines, the record path shown relative to root when given."""
    rel = os.path.relpath(rep["record"], root) if root else rep["record"]
    out = ["Inspect record  %s" % rel,
           "  store   %s" % ("%s (current)" % rep["store"] if rep["store"] and not rep["moved"]
                             else "%s, the lane is at %s" % (rep["store"] or "none", rep["lane"])),
           "  state   %s" % rep["state"]]
    out += ["  owed    %s" % o for o in rep["owed"]]
    for name, status, rows in rep["sections"]:
        out.append("  %s  %s" % (name, status))
        out += ["    %s" % r for r in rows]
    return out


def read_matrix(src):
    try:
        if src == "-":
            text = sys.stdin.read()
        else:
            with open(src, encoding="utf-8") as fh:
                text = fh.read()
    except (OSError, UnicodeDecodeError) as e:
        raise Error("cannot read --matrix-from %s: %s" % (src, e))
    return [ln.rstrip("\r")[len("matrix: "):] for ln in text.split("\n") if ln.startswith("matrix: ")]


def value_ok(v):
    return bool(v) and v.isascii() and v.isprintable() and not any(c in v for c in ", ")


def do_round(root, path, src, sets):
    given = {}
    for s in sets:
        k, sep, v = s.partition("=")
        if not sep or k not in ROUND_KEYS:
            raise Refused("unknown round key %s (keys: %s)" % (k, ", ".join(ROUND_KEYS)))
        if not value_ok(v):
            raise Refused("value of %s is not one token without a comma or a space" % k)
        given[k] = v
    snapshot = read_matrix(src)

    def mutate(store, rows, history):
        rounds = [round_fields(ln) for ln in history if ln.startswith("round: ")]
        last = rounds[-1] if rounds else None
        if last and last.get("store") == store and last.get("n", "").isdigit():
            n = int(last["n"])
            history = [ln for ln in history if not (ln.startswith("matrix@%d: " % n)
                       or (ln.startswith("round: ") and round_fields(ln).get("n") == str(n)))]
        else:
            n = max([int(r["n"]) for r in rounds if r.get("n", "").isdigit()] or [0]) + 1
        pairs = ["n=%d" % n, "store=%s" % store] + ["%s=%s" % (k, given.get(k, "-")) for k in ROUND_KEYS]
        history = history + ["round: " + ", ".join(pairs)] + ["matrix@%d: %s" % (n, m) for m in snapshot]
        return rows, history

    update(path, root, mutate)


def parse(argv):
    if not argv or argv[0] not in ("check", "round", "report", "store", "stands"):
        raise Error("usage: " + __doc__.strip().splitlines()[2].strip() + " | round ... | report ... | store ... | stands ...")
    cmd, opts, sets, i = argv[0], {}, [], 1
    while i < len(argv):
        k = argv[i]
        if i + 1 >= len(argv) or k not in ("--root", "--record", "--reads", "--matrix-from", "--set", "--report"):
            raise Error("usage: unknown or incomplete option %s" % k)
        if k == "--set":
            sets.append(argv[i + 1])
        else:
            opts[k[2:]] = argv[i + 1]
        i += 2
    need = {"check": ("root", "record", "reads"), "round": ("root", "record", "matrix-from"),
            "report": ("root", "record"), "store": ("root", "record"), "stands": ("root", "record", "report")}[cmd]
    for k in need:
        if k not in opts:
            raise Error("usage: %s needs --%s" % (cmd, k))
    if not os.path.isdir(opts["root"]):
        raise Error("not a directory: --root %s" % opts["root"])
    opts["root"] = os.path.realpath(os.path.abspath(opts["root"]))
    if "record" in opts:
        opts["record"] = os.path.abspath(opts["record"])
    return cmd, opts, sets


def main(argv):
    try:
        cmd, o, sets = parse(argv)
        if cmd == "check":
            reads = [r for r in o["reads"].split(",") if r]
            code, text = check(o["root"], o["record"], reads)
            print(text)
            fid = record_feature(o["record"])
            if text == "gate owed" and fid and git_sha(o["root"]):
                try:
                    left = left_out(o["root"], os.path.dirname(o["record"]), fid)
                except Error:  # a remark never changes the answer
                    left = None
                if left:  # these files move the verdict too, and are not this session's to commit
                    print("remark: " + left)
            if "feature-review" in reads and no_read(o["root"], load(o["record"])):
                print("remark: feature-review: " + NO_DIFF)
            return code
        if cmd == "store":
            print("store: " + identity(o["root"], o["record"]))
            return 0
        if cmd == "stands":
            code, text = stands(o["root"], o["record"], o["report"])
            print(text)
            return code
        if cmd == "report":
            rep = report(o["root"], o["record"])
            print("\n".join(report_text(rep, o["root"])))
            return 1 if rep["owed"] else 0
        do_round(o["root"], o["record"], o["matrix-from"], sets)
        return 0
    except Refused as e:
        print("refused: %s" % e)
        return 1
    except (Error, OSError) as e:
        print("error: %s" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
