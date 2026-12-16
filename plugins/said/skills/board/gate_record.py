#!/usr/bin/env python3
"""The feature's gate record, the Inspect record: its store identity, its rows, its rounds and its sign-off.

  gate_record.py identity --root <lane-root> [--record <record>]
  gate_record.py check    --root <lane-root> --record <record> --reads <read>[,<read>...]
  gate_record.py round    --root <lane-root> --record <record> --matrix-from <file> [--set <key>=<value>]...
  gate_record.py report   --root <lane-root> --record <record>
  gate_record.py debrief-open --root <lane-root> --record <record>
  gate_record.py debrief-seal --root <lane-root> --record <record>
  gate_record.py debrief-window --root <lane-root> --record <record>
  gate_record.py carry    --root <lane-root> --record <record>
  gate_record.py close    --root <lane-root> --record <record> --row '<group> | <id>' --words '<words>' --session <id> [--date <YYYY-MM-DD>]

Line grammar, one kind per line, read by a line parser:
  store: tree <sha256> [dirty <sha256>] [sources <sha256>] | store: content <sha256>   first line; the store identity
  source: <lane-relative path>                                  one per file the feature read was briefed with
  gate-recompute: <unit> exit=<n> <PASS|EXPECTED|FAIL> [ids]   rows of the current store (gate_recompute.sh)
  skill-doctor: <file> open-P1=<n> reviewer=<id> [base=<sha>]  rows of the current store (gate_record_row.py)
  feature-review: <row>                                         rows of the current store
  fr-closed: <group> | <id> | <session> | <date> | <words>      the operator's close of one build FAIL row of the read
  fr-past-cap: <session> | <date> | <words>                     the operator's words that let the read through past the cap
  record-fail: <n>                                              reads with a record-class FAIL row at this store
  build-fail: <n>                                               filed reads in a row with a build FAIL row, kept across stores; a PASS clears it
  fr-target: <sha> <sha1> <PASS|FAIL> [<docs sha>]              the last filed feature read: its target commit, its verdict file digest and its verdict, kept across stores; on a lane whose docs root is a git repo of its own, the docs repo's HEAD at the filing
  round: n=<k>, store=<identity>, <key>=<value>, ...            one per round, kept across stores
  matrix@<k>: <task> | covers: <c> | rules-applied: <r> | reviewer: <v>   round k's snapshot, kept across stores
An old first line `head: <sha>` reads as `git <sha>`, a form no current store has (the record reads gate owed once),
and is rewritten as `store:` at the next write; `head: none` matches no store. Rows of a moved store are dropped at the next write; round and matrix lines never are.

identity: `tree <sha256>` where the physical lane root is in git (see identity()), else `content <sha256>` over every file under
  the lane's `SAID.mounts:` (the lane root when `none` or absent), by relative path and bytes, leaving out the
  `SAID.working:` tree, the record itself, `.git` and `__pycache__`; a mount that is a file counts as that file; a
  symlink counts by its target text and is never followed. A mount that is missing, leaves the lane root or lies
  inside the working tree is a lane error.
sources: the feature-review writer adds `sources <sha256>` to the store line, a digest over the path and bytes of each
  `source:` file (feature specs and task logs without debrief's sections, CLAUDE.md by its lane and rules). Only the feature-review read compares it: a record without it, or with a digest the
  files no longer give, reads that read owed, unless the task log's last `## Debrief close` footer has no task below
  it. At a write, feature-review rows whose sources moved are dropped; the other rows keep to the lane part.
check: `current` (exit 0); `gate owed` (exit 1) when the record is absent or its store is not the current one
  (an unreadable record is a read error, never overwritten);
  `Inspect owed: <read>, ...` (exit 1) when a named read has no well-formed rows at the current store. Reads:
  gate-recompute (its rows: `<unit> exit=<n> <status> ...`, `<unit> skip (<reason>)` or `<unit> skipped (not selected)`), matrix (the current store's round and its snapshot, every cell non-empty,
  and its leaks value naming each `fr-closed:` row's id in an item `<class>/<id>/<finder>`),
  feature-review (a `verdict | PASS` row, or a FAIL read whose build FAIL rows each have their `fr-closed:` row and
  that holds no record-class FAIL row).
round: writes this store's round row and the snapshot from the `matrix: ` lines of --matrix-from (covers-read.py
  output; `-` reads stdin). The same store replaces its own round; a moved store appends round n+1. Keys:
  decisions, leaks, look, operator-min, rework-min, elapsed-min, tokens; a value is one token of printable ASCII
  without a comma or a space; a key not given is `-`. A leaks value given while `fr-closed:` rows stand must name
  each closed row's id in an item `<class>/<id>/<finder>` (debrief's leak grammar), else it is refused.
report: the Inspect report, derived from the record and the lane's store, never written: the store, the check line
  over every read, each owed line, then each read and the skill-doctor rows with a status and their rows. A read the
  check names, a run that left a unit out, a FAIL row, an open P1 or a moved store reads owed, never current; a
  feature-review read whose build FAIL rows are all closed by the operator reads `current, verdict FAIL closed by the
  operator (<n> rows)`, as check reads it. Exit 0 nothing owed, 1 something owed.
debrief-open: before debrief's first edit, on a current feature-review read, opens a window row. debrief-seal: after its
  last edit, moves the sources part to the spec and task log as they now stand and closes the window; a change to any
  other source refuses (exit 1, nothing written).
  debrief-window: prints whether the record holds an open window (a read; a refused seal leaves one).
carry: after a release commit, moves a record to the current store when the commits since the record's store hold only
  version fields and CHANGELOG.md headings. It finds, among the last 20 commits, the one whose store is the record's;
  every file the store counts that changed since then must be CHANGELOG.md, whose changed lines are only `## [` headings,
  `[<label>]: <url>` link lines or blank, or a .json or .toml file whose changed lines are only a `version` field; the
  `## Lane` block must be unchanged and the tree clean. Then the record's store line and that store's round take the
  current store, every row kept: `carried: <sha>..HEAD ...` (exit 0). `current` (exit 0) when nothing moved;
  `refused: <why>` (exit 1, nothing written) otherwise.
close: the operator's close of one build FAIL row of the current feature-review read, for a past process miss no task
  can repair: writes `fr-closed: <group> | <id> | <session> | <date> | <words>` beside the reviewer's row, which stays
  as written (`closed: <group> | <id> by the operator (session <session>)`, exit 0). Only an `Earned rules` row closes, a build FAIL row or one of the record
  class.
  The words are the principal's, one line, as given; the session is the id of the session they came in, and the
  words, whitespace folded, must sit in a turn that came in from outside the agent (a turn the operator typed, or a
  message another session or thread sent, at a turn's end or mid-turn; never the agent's own subagent) in
  <config>/projects/<folder>/<session>.jsonl, the session found by its id in any project folder ($CLAUDE_CONFIG_DIR,
  else ~/.claude); no other record is read. Refused (exit 1, nothing written): no words or session, words holding a
  line break, a session that is not an id (letters, digits, dashes), words shorter than 12 characters, words that did
  not come in from outside the agent in that session, a doc lane, a lane whose Inspect run holds the lock, a record not at the current store, no FAIL read or its
  sources moved, another group, a row that is neither a build FAIL row nor of the record class, a row already closed. `fr-closed:` rows go with the feature-review
  rows: dropped when the sources move and by a new filing, kept by carry. The date is --date, else today.
  An `fr-past-cap:` row, written by the feature-review writer with the read it lets through past the cap, goes the
  same way.
A refused round value prints `refused: <why>` and writes nothing (exit 1); exit 2 = a usage, read or lane error
(`error: <why>`).
"""
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import unicodedata

sys.dont_write_bytecode = True
CLOSED = "fr-closed: "  # the operator's close of one build FAIL row
PAST_CAP = "fr-past-cap: "  # the operator's words that let a read through past the cap
ROW_KINDS = ("gate-recompute: ", "skill-doctor: ", "feature-review: ", CLOSED, PAST_CAP, "record-fail: ", "debrief-window: ")
FR_RECORD = "record: "  # the evidence prefix of a FAIL row whose cites sit in the feature's records only
ROUND_KEYS = ("decisions", "leaks", "look", "operator-min", "rework-min", "elapsed-min", "tokens")
READS = ("gate-recompute", "matrix", "feature-review")
STATUSES = ("PASS", "EXPECTED", "FAIL")


FR_MARKERS = ("reviewer-gate:", "verdict:", "goal:", "feature-review:", "feature review owed", "gate owed",
              "inspect owed", "store:", "fr-closed:", "fr-past-cap:", "gate-recompute:", "skill-doctor:", "round:", "matrix@", "operator-question-held")
FR_LINE_CAP = 300  # the validator's longest row is under 200 characters


FR_DECISIONS = "Uncovered decisions"  # group 2: the decisions no Covers line names
FR_GROUPS = (  # the six groups of a feature-review verdict and their table columns, in order; read by said_status too
    ("Covers", ("id", "requirement", "where built", "verdict")),
    (FR_DECISIONS, ("decision", "requirement", "where built", "verdict")),
    ("Uncovered requirements", ("requirement", "where built", "verdict")),
    ("Earned rules", ("rule", "evidence", "differs from Rules applied", "verdict")),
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


def fr_class_rows(rows):
    """The ids of the record-class FAIL rows among feature-review rows."""
    out = []
    for ln in rows:
        cells = ln[len("feature-review: "):].split(" | ") if ln.startswith("feature-review: ") else []
        if len(cells) == 4 and cells[0] != "verdict" and cells[2] == "FAIL" and cells[3].startswith(FR_RECORD):
            out.append(cells[1])
    return out


BUILD_FAIL_CAP = 3  # filed build-FAIL reads before the next read is the operator's call


def fr_target(history):
    """(commit, verdict-file digest) on the record's `fr-target:` line (the last filed feature read), (None, None)
    without one."""
    for ln in history:
        m = re.fullmatch(r"fr-target: ([0-9a-f]{40}) ([0-9a-f]{40})( (?:PASS|FAIL)( [0-9a-f]{40})?)?", ln)
        if m:
            return m.group(1), m.group(2)
    return None, None


def fr_verdict(history):
    """PASS or FAIL as the `fr-target:` line names it, None on a line written before the verdict was kept there."""
    for ln in history:
        m = re.fullmatch(r"fr-target: [0-9a-f]{40} [0-9a-f]{40} (PASS|FAIL)( [0-9a-f]{40})?", ln)
        if m:
            return m.group(1)
    return None


def fr_docs(history):
    """The docs repo's commit the `fr-target:` line names, None on a line written without one."""
    for ln in history:
        m = re.fullmatch(r"fr-target: [0-9a-f]{40} [0-9a-f]{40} (?:PASS|FAIL) ([0-9a-f]{40})", ln)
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


def build_fails(history):
    """The count on the record's `build-fail:` line, 0 without one."""
    for ln in history:
        if ln.startswith("build-fail: ") and ln[len("build-fail: "):].isdigit():
            return int(ln[len("build-fail: "):])
    return 0


def fr_build_rows(rows):
    """The ids of the build FAIL rows among feature-review rows: FAIL rows, the verdict aside, not of the record class."""
    fails = [ln for ln in rows if ln.startswith("feature-review: ") and " | FAIL | " in ln
             and not ln.startswith("feature-review: verdict")]
    klass = set(fr_class_rows(fails))
    return [ln[len("feature-review: "):].split(" | ")[1] for ln in fails
            if len(ln[len("feature-review: "):].split(" | ")) == 4 and ln[len("feature-review: "):].split(" | ")[1] not in klass]


def fr_build_pairs(rows):
    """(group, id) of each build FAIL row among feature-review rows."""
    ids = set(fr_build_rows(rows))
    out = []
    for ln in rows:
        cells = ln[len("feature-review: "):].split(" | ") if ln.startswith("feature-review: ") else []
        if len(cells) == 4 and cells[0] != "verdict" and cells[2] == "FAIL" and cells[1] in ids:
            out.append((cells[0], cells[1]))
    return out


def fr_rule_record_pairs(rows):
    """(group, id) of each Earned rules FAIL row of the record class: a past process miss the close also takes."""
    ids = set(fr_class_rows(rows))
    out = []
    for ln in rows:
        cells = ln[len("feature-review: "):].split(" | ") if ln.startswith("feature-review: ") else []
        if len(cells) == 4 and cells[0] == "Earned rules" and cells[2] == "FAIL" and cells[1] in ids:
            out.append((cells[0], cells[1]))
    return out


def fr_closed_pairs(rows):
    """(group, id) of each `fr-closed:` row."""
    out = []
    for ln in rows:
        cells = ln[len(CLOSED):].split(" | ", 4) if ln.startswith(CLOSED) else []
        if len(cells) == 5:
            out.append((cells[0], cells[1]))
    return out


def fr_closed_count(rows):
    """The number of closed rows when the read is FAIL, every build FAIL row has its `fr-closed:` row and no FAIL row
    is of the record class outside Earned rules; 0 otherwise."""
    if not any(ln.startswith("feature-review: verdict | FAIL | ") for ln in rows):
        return 0
    mine = [ln for ln in rows if ln.startswith("feature-review: ")]
    fails = [ln for ln in mine if " | FAIL | " in ln and not ln.startswith("feature-review: verdict")]
    build = fr_build_pairs(mine) + fr_rule_record_pairs(mine)
    if not build or len(fr_class_rows(fails)) != len(fr_rule_record_pairs(mine)) or not set(build) <= set(fr_closed_pairs(rows)):
        return 0
    return len(build)


def _leak_grammar():
    """(classes, finders) of debrief's leak item `<class>/<source>/<finder>`, read from its script."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("said_debrief_rows", os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "debrief", "debrief-rows.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.CLASSES, mod.FINDERS


def leaks_missing(rows, value):
    """The ids of the closed rows the round's leaks value names in no `<class>/<id>/<finder>` item."""
    ids = [i for _, i in fr_closed_pairs(rows)]
    if not ids:
        return []
    classes, finders = _leak_grammar()
    named = set()
    for item in (value or "-").split("+"):
        parts = item.split("/")
        if len(parts) == 3 and parts[0] in classes and parts[2] in finders:
            named.add(parts[1])
    return [i for i in ids if i not in named]


def fr_record_only(rows):
    """True when the feature-review rows hold a FAIL and every FAIL row is of the record class."""
    fails = [ln for ln in rows if ln.startswith("feature-review: ") and " | FAIL | " in ln
             and not ln.startswith("feature-review: verdict")]
    return bool(fails) and len(fr_class_rows(fails)) == len(fails)


def record_fails(rows):
    """The count on the record's `record-fail:` row, 0 without one."""
    for ln in rows:
        if ln.startswith("record-fail: ") and ln[len("record-fail: "):].isdigit():
            return int(ln[len("record-fail: "):])
    return 0


def feature_review_problem(lines, doc=False):
    """Why these lines are not the validator's output (`said_status.py --feature-review`), or None: one verdict line
    `feature-review: verdict | PASS|FAIL | not-read=<n>` first, then for each group of fr_groups(doc) in order either one
    `feature-review: <group> | none` line or rows `feature-review: <group> | <id> | <PASS|FAIL|NOT-READ|N/A> | <text>`,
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
                ("PASS", "FAIL", "NOT-READ", "N/A") if cells[0] == "Earned rules" else ("PASS", "FAIL", "NOT-READ")):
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
            digest = hashlib.sha256(fh.read()).hexdigest()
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
        real = os.path.realpath(p)
        if real in own or (skip and inside(real, skip)) or not inside(os.path.abspath(p), phys):
            continue
        if leave(os.path.relpath(os.path.abspath(p), phys)):
            continue
        if os.path.islink(p) or (os.path.lexists(p) and not os.path.isdir(p)):
            entries.append(entry(p, phys))
        else:
            entries.append("%s\0deleted\n" % os.path.relpath(p, phys))
    return sorted(set(entries))


def digest(entries):
    h = hashlib.sha256()
    for e in sorted(set(entries)):
        h.update(e.encode("utf-8", "surrogateescape"))
    return h.hexdigest()


def without_debrief(data):
    """The bytes of a feature file without the sections debrief writes: each `## Lessons`, `## Debrief close` and
    `## Account (<id>)` section, up to the next `## ` heading outside a code fence."""
    out, drop, fence = [], False, False
    for ln in data.split(b"\n"):
        mark = ln.lstrip()[:3]
        if mark in (b"```", b"~~~") and (not fence or fence == mark):
            fence = False if fence else mark
        elif not fence and ln.startswith(b"## "):
            drop = bool(re.match(rb"## +(Lessons *(\(|\r?$)|Debrief close\b|Account \()", ln, re.I))
        if not drop:
            out.append(ln)
    return b"\n".join(out).rstrip(b"\r\n")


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
    if os.path.islink(joined.rstrip("/")):  # git pathspecs do not pass through a link
        return os.path.realpath(joined)
    other, lane_top = git_top(joined), git_top(phys)
    return os.path.realpath(joined) if other and other != lane_top else None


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
    `dirty <sha256>` when any of them differs from HEAD. The record, the working dir, feature specs and task logs (the sources part) and any other commit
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
    entries = []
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
                if p not in own:
                    entries.append(entry(p, phys))
    return "content " + digest(entries)


SOURCES = " sources "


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


DOCS_TOKEN = "docs-diff:"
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


def docs_digest(phys, token):
    """sha256 of the docs diff a `docs-diff:<base>:<feature id>` source names, at the docs repo's HEAD."""
    base, _, fid = token[len(DOCS_TOKEN):].partition(":")
    docs = docs_repo(phys)
    if not docs or not base or not fid:
        return "missing"
    r = subprocess.run(["git", "-C", docs, *DOCS_DIFF, "%s..HEAD" % base, "--relative", "--"] + docs_pathspec(phys, docs, fid),
                       capture_output=True)
    return hashlib.sha256(r.stdout).hexdigest() if r.returncode == 0 else "missing"


def sources_digest(root, files):
    """sha256 over each source file's lane-relative path and bytes: a feature spec or task log without debrief's
    sections, the lane CLAUDE.md by its `## Lane` and `## Earned rules` sections; an unreadable file counts as missing."""
    phys = os.path.realpath(os.path.abspath(root))
    is_feature = feature_file(phys)
    entries = []
    for f in files:
        if f.startswith(DOCS_TOKEN):
            entries.append("%s\0%s\n" % (f, docs_digest(phys, f)))
            continue
        try:
            with open(os.path.join(phys, f), "rb") as fh:
                data = fh.read()
            rel = os.path.normpath(f)
            if rel == "CLAUDE.md":
                data = claude_sections(phys, ("Lane", "Earned rules")).encode("utf-8", "surrogateescape")
            elif is_feature(rel):
                data = without_debrief(data)
            h = hashlib.sha256(data).hexdigest()
        except OSError:
            h = "missing"
        entries.append("%s\0%s\n" % (f, h))
    return digest(entries)


def load_sources(path):
    """(sources digest or None, [source files]) of a record; (None, []) when it is absent or carries none."""
    try:
        with open(path, encoding="utf-8-sig") as fh:
            lines = [ln.rstrip("\r") for ln in fh.read().split("\n")]
    except FileNotFoundError:
        return None, []
    except (OSError, UnicodeDecodeError) as e:
        raise Error("cannot read the record %s (left as it is): %s" % (path, e))
    first = lines[0] if lines else ""
    _, sep, src = first.partition(SOURCES)
    return (src.strip() or None) if first.startswith("store: ") and sep else None, \
        [ln[len("source: "):] for ln in lines[1:] if ln.startswith("source: ")]


def closed(root, path):
    """True when the feature's task log has a `## Debrief close` footer and no task heading below the last one."""
    phys = os.path.realpath(os.path.abspath(root))
    name = re.fullmatch(r"gate-(.+)\.md", os.path.basename(path))
    shape = (lane_key(phys, "task-log") or "").strip().strip("`'\"")
    if not name or not shape:
        return False
    import said_status  # the board's one task-heading grammar; lazy: said_status imports this module
    footer, below, fence = False, False, False
    try:
        with open(os.path.join(phys, shape.replace("<id>", name.group(1))), encoding="utf-8") as fh:
            for ln in fh:
                mark = ln.lstrip()[:3]
                if mark in ("```", "~~~") and (not fence or fence == mark):
                    fence = False if fence else mark
                elif not fence and re.match(r"##\s+Debrief close\b", ln, re.I):
                    footer, below = True, False
                elif not fence and said_status.HEADER_RE.match(ln.rstrip("\r\n")):
                    below = True
    except (OSError, UnicodeDecodeError):
        return False
    return footer and not below


WINDOW = "debrief-window: "


HOST_FIELDS = ("turnOrigin", "entrypoint")  # a turn counts whatever host it came through
OPEN_CITE, CLOSE_CITE = "<assistant_citations>", "</assistant_citations>"


def _operator_text(rec):
    """The text the operator typed in one transcript record, else None: the backlog engine's typed-turn reading with
    no rule by host, and assistant words quoted into the turn removed."""
    import said_backlog
    if isinstance(rec, dict):
        rec = {k: v for k, v in rec.items() if k not in HOST_FIELDS}
        if rec.get("promptSource") == "sdk":  # the host's mark; an accepted suggestion keeps its refusal
            rec.pop("promptSource")
    text = said_backlog._typed_text(rec)
    while text is not None and OPEN_CITE in text:  # quoted assistant words are not typed
        head, rest = text.split(OPEN_CITE, 1)
        comments, tail = _citation_comments(rest)
        text = head + " " + " ".join(comments) + " " + tail
    return text


def _citation_comments(rest):
    """(the operator's comments, the text after the block) for the text after an opening citation tag: the block is
    one JSON list of {citation: {text, comment}} then the closing tag; anything else ends the turn there (fails closed)."""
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
        if isinstance(c, dict) and isinstance(c.get("comment"), str):
            out.append(c["comment"])
    return out, after[len(CLOSE_CITE):]


def _outside_text(rec):
    """The words of one transcript record that came into the session from outside the agent doing the work, else
    None: a turn the operator typed, a message another session sent (the host's copy of its body), or either one
    delivered while a turn ran. A sidechain, a tool result, a notification and anything an assistant wrote never count."""
    if not isinstance(rec, dict) or rec.get("isSidechain"):
        return None
    if rec.get("type") == "attachment":
        att = rec.get("attachment")
        if not isinstance(att, dict) or att.get("type") != "queued_command" or att.get("commandMode") != "prompt":
            return None
        origin = att.get("origin")
        if isinstance(origin, dict) and origin.get("kind") == "peer":
            return _peer_body(origin)
        if origin is not None and (not isinstance(origin, dict) or origin.get("kind") != "human"):
            return None
        return _operator_text({"type": "user", "message": {"role": "user", "content": att.get("prompt")}})
    origin = rec.get("origin")
    if rec.get("type") == "user" and isinstance(origin, dict) and origin.get("kind") == "peer":
        return None if rec.get("toolUseResult") is not None else _peer_body(origin)
    return _operator_text(rec)


def _peer_body(origin):
    """The body of a message another session sent, as the host recorded it, assistant words quoted into it removed;
    None for a message of the agent's own subagent (a hand-back or a background agent's message), which the host
    marks with the task that sent it."""
    body = origin.get("body")
    pid = origin.get("verifiedPeerPid")
    if not isinstance(body, str) or not isinstance(pid, int) or pid <= 0 or "senderTaskId" in origin or "handback" in origin:
        return None
    return _operator_text({"type": "user", "message": {"role": "user", "content": body}})


def _session_files(root, session):
    """The session's transcript files: the root's own store folders first, then every project folder of the store."""
    import glob
    import said_backlog
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    out = [os.path.join(base, "projects", said_backlog._slug(d), session + ".jsonl") for d in said_backlog._store_folders(root)]
    out += sorted(glob.glob(os.path.join(glob.escape(os.path.join(base, "projects")), "*", glob.escape(session) + ".jsonl")))
    seen = set()
    return [f for f in out if not (f in seen or seen.add(f))]


def _typed_in(root, words, session):
    """True when `words`, whitespace folded, sit in a turn that came in from outside the agent in the session's
    transcript file, found by its id in the root's store folders or any project folder of the store."""
    import json
    import said_backlog  # the backlog engine's store and folding; lazy
    want = said_backlog._fold(words)
    for path in _session_files(root, session):
        try:
            with open(path, encoding="utf-8", errors="replace") as h:
                for line in h:
                    try:
                        text = _outside_text(json.loads(line))
                    except (ValueError, RecursionError, AttributeError, TypeError):  # a record of another shape does not count
                        continue
                    if text is not None and want in said_backlog._fold(text):
                        return True
        except OSError:
            continue
    return False


def operator_words(root, words, session):
    """None when `words` (one line, at least the backlog engine's quote floor) sit in a turn that came in from outside
    the agent in `session` of the transcript store, else (the option it fails on, the reason)."""
    import said_backlog  # lazy: the backlog engine's quote floor and typed-turn reading
    if not (words or "").strip() or "\n" in words or "\r" in words:
        return "--words", "the principal's words, one line, are needed"
    if not session or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*", session, re.ASCII):
        return "--session", "the session id of the principal's words (letters, digits, dashes) is needed"
    if len(" ".join(words.split())) < said_backlog.ASK_MIN:
        return "--words", "a quote of at least %d characters of the principal's words is needed" % said_backlog.ASK_MIN
    if not _typed_in(os.path.realpath(os.path.abspath(root)), words, session):
        return "--words", "not words from outside the agent in session %s" % session
    return None


def _has_lane_block(root):
    try:
        with open(os.path.join(root, "CLAUDE.md"), encoding="utf-8-sig") as fh:
            return any(ln.startswith("## Lane") for ln in fh.read().split("\n"))
    except (OSError, UnicodeDecodeError):
        return False


def close(root, path, row, words, session, date=None):
    """(exit, line): the operator's close of one build FAIL row of the current feature-review read."""
    import datetime
    phys = os.path.realpath(os.path.abspath(root))
    group, sep, row_id = row.partition(" | ")
    group, row_id = group.strip(), row_id.strip()
    if not sep or not group or not row_id or " | " in row_id:
        raise Refused("--row is not `<group> | <id>`")
    if not (words or "").strip() or "\n" in words or "\r" in words:
        raise Refused("--words: the operator's words, one line, are needed")
    if not session or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*", session, re.ASCII):
        raise Refused("--session: the session id of the operator's words (letters, digits, dashes) is needed")
    if date is not None:
        try:
            ok = bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", date, re.ASCII)) and bool(datetime.date.fromisoformat(date))
        except ValueError:
            ok = False
        if not ok:
            raise Refused("--date is not YYYY-MM-DD")
    if fr_doc_lane(phys):
        raise Refused("a doc lane: its verdict file is a Checker verdict that must read PASS")
    bad = operator_words(phys, words, session)
    if bad:
        raise Refused("%s: %s" % bad)
    import inspect_run  # the one-command run's lane lock; lazy: it imports this module
    held = inspect_run.lock(phys)
    if held is None:
        raise Refused("an Inspect run holds the lane lock")
    try:
        rec = load(path)
        store = identity(phys, path)
        if rec is None or rec[0] != store:
            raise Refused("gate owed: the record is not at the lane's current store (root read: %s%s)"
                          % (phys, "" if _has_lane_block(phys) else ", not a lane root: its CLAUDE.md holds no ## Lane block"))
        rows = rec[1]
        mine = [ln for ln in rows if ln.startswith("feature-review: ")]
        if not mine or not mine[0].startswith("feature-review: verdict | FAIL") or not sources_current(phys, path):
            raise Refused("no FAIL feature-review read is current on the record")
        if group != "Earned rules":
            raise Refused("only an Earned rules row closes; a %s row is build work" % group)
        if (group, row_id) not in fr_build_pairs(mine) + fr_rule_record_pairs(mine):
            raise Refused("%s | %s is not a build FAIL row of the current read" % (group, row_id))
        if (group, row_id) in fr_closed_pairs(rows):
            raise Refused("%s | %s is already closed" % (group, row_id))
        line = "%s%s | %s | %s | %s | %s" % (CLOSED, group, row_id, session, date or datetime.date.today().isoformat(),
                                              words.strip())
        update(path, phys, lambda _store, rows_, history: (rows_ + [line], history), expect=store)
    finally:
        held.close()
    return 0, "closed: %s | %s by the operator (session %s)" % (group, row_id, session)


def _list_hash(items):
    return hashlib.sha256(repr(items).encode("utf-8", "surrogateescape")).hexdigest()


def _window_parts(root, path, files):
    """The digest of every source but this feature's spec, task log and the `rulings.md` an older record lists."""
    phys = os.path.realpath(os.path.abspath(root))
    name = re.fullmatch(r"gate-(.+)\.md", os.path.basename(path))
    own = set()
    for key in ("feature-spec", "task-log"):
        shape = (lane_key(phys, key) or "").strip().strip("`'\"")
        if name and shape:
            own.add(os.path.normpath(shape.replace("<id>", name.group(1))))
    mine = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(path)), "rulings.md"))
    older = [f for f in files if os.path.realpath(os.path.join(phys, f)) == mine]
    rest = [f for f in files if f not in older and os.path.normpath(f) not in own
            and not f.startswith(DOCS_TOKEN)]  # debrief edits the docs
    return sources_digest(root, rest)


def _task_ids(root, path):
    """A hash of the task-heading ids of this feature's task log."""
    import said_status  # the board's one task-heading grammar
    phys = os.path.realpath(os.path.abspath(root))
    name = re.fullmatch(r"gate-(.+)\.md", os.path.basename(path))
    shape = (lane_key(phys, "task-log") or "").strip().strip("`'\"")
    ids, fence = [], False
    try:
        with open(os.path.join(phys, shape.replace("<id>", name.group(1) if name else "")), encoding="utf-8") as fh:
            for ln in fh:
                mark = ln.lstrip()[:3]
                if mark in ("```", "~~~") and (not fence or fence == mark):
                    fence = False if fence else mark
                elif not fence:
                    m = said_status.HEADER_RE.match(ln.rstrip("\r\n"))
                    if m:
                        ids.append(m.group(1))
    except (OSError, UnicodeDecodeError):
        ids = ["unreadable"]
    return _list_hash(sorted(ids))


def _window_fields(row):
    """{sources, tasks, others} of a window row, or None for a row not of that form (the extra fields of an older row
    are read past)."""
    try:
        f = dict(p.split("=", 1) for p in row[len(WINDOW):].split())
        return f if all(f.get(k) for k in ("sources", "tasks", "others")) else None
    except ValueError:
        return None


def _window_holds(root, path, f):
    """True when a window's stamp is the record's sources part, no task was added and its other sources stand."""
    src, files = load_sources(path)
    if not src or f["sources"] != src or f["tasks"] != _task_ids(root, path):
        return False
    return _window_parts(root, path, files) == f["others"]


def _open_window(path):
    rec = load(path)
    win = [ln for ln in rec[1] if ln.startswith(WINDOW)] if rec else []
    return _window_fields(win[0]) if win else None


def debrief_open(root, path):
    rec = load(path)
    f = _open_window(path)
    if f and rec[0] == identity(root, path) and _window_holds(root, path, f):
        return 0, "debrief-open: open"  # a resumed run keeps its window
    code, text = check(root, path, ["feature-review"])
    if code:
        return 1, text
    src, files = load_sources(path)
    row = "%ssources=%s tasks=%s others=%s" % (WINDOW, src, _task_ids(root, path), _window_parts(root, path, files))
    update(path, root, lambda _store, rows, history: (
        [ln for ln in rows if not ln.startswith(WINDOW)] + [row], history))
    return 0, "debrief-open: open"


def debrief_window(path):
    rec = load(path)
    return 0, "debrief-window: " + ("open" if rec and any(ln.startswith(WINDOW) for ln in rec[1]) else "none")


def debrief_seal(root, path):
    rec = load(path)
    if rec is None or rec[0] is None or rec[0] != identity(root, path):
        return 1, "gate owed"
    store, rows, history = rec
    win = [ln for ln in rows if ln.startswith(WINDOW)]
    if not win:
        code, text = check(root, path, ["feature-review"])
        return code, "debrief-seal: current" if code == 0 else text
    f = _window_fields(win[0])
    if f is None:
        raise Error("the record's debrief window row is malformed (left as it is)")
    if not any(ln.startswith("feature-review: verdict | PASS") for ln in rows) and not fr_closed_count(rows):
        return 1, "Inspect owed: feature-review (no PASS read on the record)"
    if not _window_holds(root, path, f):
        return 1, "Inspect owed: feature-review (a source other than the spec and task log moved)"
    files = load_sources(path)[1]
    write(path, store, [ln for ln in rows if not ln.startswith(WINDOW)], history, (sources_digest(root, files), files))
    return 0, "debrief-seal: sealed"


def sources_current(root, path):
    """True when the record's sources part holds for the feature-review read: a closed feature, a digest its source
    files still give, or an open debrief window whose other sources stand."""
    if closed(root, path):
        return True
    src, files = load_sources(path)
    if bool(src) and src == sources_digest(root, files):
        return True
    f = _open_window(path)
    return bool(f) and _window_holds(root, path, f)


CARRY_DEPTH = 20
CHANGELOG_LINE = re.compile(r"[-+](## \[.*|\[[^\]]+\]: \S+|\s*)$")
VERSION_LINE = re.compile(r'[-+]\s*("version"\s*:\s*"[^"]*",?|version\s*=\s*"[^"]*")\s*$')


def carry(root, path):
    """(exit, line): the record moved to the current store over a version-bump-only diff, or why not."""
    prior = load(path)
    if prior is None or prior[0] is None:
        return 1, "refused: no record store to carry"
    old, rows, history = prior
    phys = os.path.realpath(os.path.abspath(root))
    now = identity(phys, path)
    if old == now:
        return 0, "current"
    if " dirty " in now or not now.startswith("tree "):
        return 1, "refused: the lane is not a clean git tree"
    revs = subprocess.run(["git", "-C", phys, "rev-list", "--max-count=%d" % CARRY_DEPTH, "HEAD"],
                          capture_output=True, text=True).stdout.split()
    base = next((r for r in revs if identity(phys, path, r) == old), None)
    if base is None:
        return 1, "refused: none of the last %d commits has the record's store" % CARRY_DEPTH
    held = os.path.realpath(os.path.join(phys, "CLAUDE.md"))
    if git_top(os.path.dirname(held)) == git_top(phys):
        blocks = [subprocess.run(["git", "-C", phys, "show", r + ":./CLAUDE.md"], capture_output=True) for r in (base, "HEAD")]
        if [claude_sections(phys, ("Lane",), b.stdout.decode("utf-8-sig", "surrogateescape") if b.returncode == 0 else "")
                for b in blocks] != [claude_sections(phys, ("Lane",))] * 2:
            return 1, "refused: the ## Lane block changed since the record's store"
    working = (lane_key(phys, "working") or "").strip().strip("`'\"").split("<", 1)[0].strip().strip("/")
    skip = os.path.realpath(os.path.join(phys, working)) if working else None
    leave = feature_file(phys)
    spec = [m.strip("`'\"") or "." for m in (mount_list(lane_key(phys, "mounts")) or ["."])
            if not mount_repo(phys, m.strip("`'\""))] + ["CHANGELOG.md"]
    names = subprocess.run(["git", "--literal-pathspecs", "-C", phys, "diff", "--name-only", "-z", "--relative", base, "HEAD",
                            "--"] + spec, capture_output=True).stdout.split(b"\0")
    for name in [os.fsdecode(n) for n in names if n]:
        real = os.path.realpath(os.path.join(phys, name))
        if real == os.path.realpath(path) or (skip and inside(real, skip)) or leave(name) or name == "CLAUDE.md":
            continue
        body = subprocess.run(["git", "--literal-pathspecs", "-C", phys, "diff", "-U0", "--relative", base, "HEAD", "--", name],
                              capture_output=True, text=True).stdout.split("\n")
        changed = [ln for ln in body if ln[:1] in ("+", "-") and not ln.startswith(("+++", "---"))]
        shape = CHANGELOG_LINE if os.path.basename(name) == "CHANGELOG.md" else (
            VERSION_LINE if name.endswith((".json", ".toml")) else None)
        bad = [ln for ln in changed if shape is None or not shape.match(ln)]
        if bad or not changed:
            return 1, "refused: %s changed beyond a version field or a CHANGELOG heading (%s)" % (
                name, (bad[0][:80] if bad else "a file added or removed"))
    history = [ln.replace("store=%s," % old, "store=%s," % now) if ln.startswith("round: ") else ln for ln in history]
    src = load_sources(path)
    write(path, now, rows, history, src if src[0] else None)
    return 0, "carried: %s..HEAD holds only version fields and CHANGELOG headings; the record is at the current store" % base[:12]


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
        store = first[len("store: "):].partition(SOURCES)[0].strip()  # the lane part; load_sources reads the rest
    elif first.startswith("head: "):
        old = first[len("head: "):].strip()
        store = None if old in ("", "none") else "git " + old
    else:
        store = None
    rows = [ln for ln in lines[1:] if ln.startswith(ROW_KINDS)]
    history = [ln for ln in lines[1:] if ln.startswith(("round: ", "build-fail: ", "fr-target: ")) or (ln.startswith("matrix@") and ": " in ln)]
    return store, rows, history


def write(path, store, rows, history, sources=None):
    """Write the whole record atomically: a fresh temp file in its folder, flushed to disk, then renamed over it.
    sources = (digest, files) adds the sources part and the `source:` lines."""
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".gate-record-", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write("store: %s%s\n" % (store, SOURCES + sources[0] if sources else ""))
            for ln in (["source: " + f for f in sources[1]] if sources else []) + rows + history:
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


def update(path, root, mutate, expect=None, sources=None):
    """Rewrite the record at the current store: rows of another store dropped, history kept, mutate(rows, history).
    With `expect` (the identity the caller validated its rows at), a store that differs now is Moved: nothing is written.
    sources (the feature-review writer's briefed files) sets the sources part; any
    other write keeps the record's part while its files still give it, and else drops it with the feature-review rows."""
    store = identity(root, path)
    if expect is not None and store != expect:
        raise Moved("the lane's store changed while the rows were validated (%s, now %s)" % (expect, store))
    prior = load(path)
    rows, history, src = [], [], None
    if prior is not None:
        rows = prior[1] if prior[0] == store else []
        history = prior[2]
        old, files = load_sources(path)
        if old and rows:
            if sources_current(root, path):  # a closed feature or open debrief window keeps its part as recorded
                src = (old, files)
            else:
                rows = [ln for ln in rows if not ln.startswith(("feature-review: ", CLOSED, PAST_CAP))]
    rows, history = mutate(store, rows, history)
    if sources is not None:
        src = (sources_digest(root, list(sources)), list(sources))
    elif not any(ln.startswith("feature-review: ") for ln in rows):
        src = None
    write(path, store, rows, history, src)
    return store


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
    if rec is None or rec[0] is None or rec[0] != (ident or identity(root, path)):
        return 1, "gate owed"
    store, rows, history = rec
    owed = []
    for r in reads:
        if r == "gate-recompute":
            mine = [ln for ln in rows if ln.startswith("gate-recompute: ")]
            ok = bool(mine) and all(gate_row_ok(ln) for ln in mine)
        elif r == "feature-review":
            mine = [ln for ln in rows if ln.startswith("feature-review: ")]
            sound = feature_review_problem(mine, fr_doc_lane(root)) is None  # a hand-edited or inconsistent set is never current
            fresh = sources_current(root, path)  # a moved spec, log or rule owes the read again
            ok = sound and fresh and (mine[0].startswith("feature-review: verdict | PASS | ")
                                      or fr_closed_count(rows) > 0)  # a FAIL verdict is owed until its rows are fixed or closed
            if sound and fresh and not ok and not fr_record_only(mine):
                r = "feature-review FAIL"  # its own owed line: the FAIL rows go to tasks, the reviewer is not rerun
        else:
            rounds = [round_fields(ln) for ln in history if ln.startswith("round: ")]
            last = rounds[-1] if rounds else {}
            snap = [ln for ln in history if ln.startswith("matrix@%s: " % last.get("n", "?"))]
            ok = last.get("store") == store and bool(snap) and all(matrix_ok(ln) for ln in snap) \
                and not leaks_missing(rows, last.get("leaks"))  # a closed row is a counted leak
        if not ok:
            owed.append(r)
    if owed:
        return 1, "Inspect owed: " + ", ".join(owed)
    return 0, "current"


def report(root, path):
    """The Inspect report of the record at path, derived from the record and the lane's store on every call and never
    written: {record, store, lane, state, owed, sections}. state is the check line over every read; each section (the
    three reads, then the skill-doctor rows) carries a status and its rows. A read the check line names, a run that
    left a unit out, a FAIL row, an open P1 or a moved store reads owed; no section reads current that the check line
    does not."""
    rec = load(path)
    lane = identity(root, path)
    rep = {"record": path, "store": None, "lane": lane, "state": "gate owed", "owed": [], "sections": []}
    if rec is None:
        rep["owed"].append("gate owed: no record")
        return rep
    store, rows, history = rec
    rep["store"] = store
    moved = store != lane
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
    if moved:
        st = stale
    elif "feature-review FAIL" in named:
        st = "owed: verdict FAIL, each FAIL row without `record:` goes to a new task"
    elif "feature-review" in named:
        st = "owed"
    elif fr_closed_count(rows):
        st = "current, verdict FAIL closed by the operator (%d rows)" % fr_closed_count(rows)
    else:
        st = "current, verdict PASS"
    rep["sections"].append(("feature-review", st, fr))

    sd = mine("skill-doctor: ")
    open_p1 = [r.split(" ")[0] for r in sd if not re.search(r" open-P1=0( |$)", r)]  # no count reads open
    if moved:
        st = stale
    elif open_p1:
        st = "owed: open P1 in %d file(s)" % len(open_p1)
        rep["owed"].append("skill-doctor owed: open P1 in " + ", ".join(open_p1))
    else:
        st = "%d row(s), open-P1=0" % len(sd)
    rep["sections"].append(("skill-doctor", st, sd))
    return rep


def report_text(rep, root=None):
    """The report as lines, the record path shown relative to root when given."""
    rel = os.path.relpath(rep["record"], root) if root else rep["record"]
    out = ["Inspect record  %s" % rel,
           "  store   %s" % ("%s (current)" % rep["store"] if rep["store"] and rep["store"] == rep["lane"]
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
        missing = leaks_missing(rows, given["leaks"]) if "leaks" in given else []
        if missing:
            raise Refused("leaks names no item <class>/<id>/<finder> for the closed row(s) %s" % ", ".join(missing))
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
    if not argv or argv[0] not in ("identity", "check", "round", "report",
                                   "debrief-open", "debrief-seal", "debrief-window", "carry", "close"):
        raise Error("usage: " + __doc__.strip().splitlines()[2].strip() + " | check ... | round ...")
    cmd, opts, sets, i = argv[0], {}, [], 1
    while i < len(argv):
        k = argv[i]
        if i + 1 >= len(argv) or k not in ("--root", "--record", "--reads", "--matrix-from", "--set",
                                                    "--row", "--words", "--session", "--date"):
            raise Error("usage: unknown or incomplete option %s" % k)
        if k == "--set":
            sets.append(argv[i + 1])
        else:
            opts[k[2:]] = argv[i + 1]
        i += 2
    need = {"identity": ("root",), "check": ("root", "record", "reads"), "round": ("root", "record", "matrix-from"),
            "report": ("root", "record"), "debrief-open": ("root", "record"), "debrief-seal": ("root", "record"),
            "debrief-window": ("root", "record"), "carry": ("root", "record"),
            "close": ("root", "record", "row")}[cmd]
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
        if cmd == "identity":
            print("store: " + identity(o["root"], o.get("record")))
            return 0
        if cmd == "check":
            code, text = check(o["root"], o["record"], [r for r in o["reads"].split(",") if r])
            print(text)
            return code
        if cmd == "report":
            rep = report(o["root"], o["record"])
            print("\n".join(report_text(rep, o["root"])))
            return 1 if rep["owed"] else 0
        if cmd == "close":
            code, text = close(o["root"], o["record"], o["row"], o.get("words"), o.get("session"), o.get("date"))
            print(text)
            return code
        if cmd == "carry":
            code, text = carry(o["root"], o["record"])
            print(text)
            return code
        if cmd == "debrief-window":
            code, text = debrief_window(o["record"])
            print(text)
            return code
        if cmd in ("debrief-open", "debrief-seal"):
            code, text = (debrief_open if cmd == "debrief-open" else debrief_seal)(o["root"], o["record"])
            print(text)
            return code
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
