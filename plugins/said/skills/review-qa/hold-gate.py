#!/usr/bin/env python3
"""hold-gate -- the deterministic anti-self-default checker for a SAID task.

A task may wait on an operator question by carrying a `**Blocked-on question:** <id>`
marker (a peer of `**Status:**` / `**Priority:**`, authored write-once). While the
question is open the task is held. The hold is lifted by an append-only record in the
task log's `## Lifted holds` section that cites the principal's answer, the held id being the question:

  - <id> lifted-by: session <session id> -- "<the principal's words>" -- <date> [record: <path>:<line>] [supersedes: <prior>]

This gate verifies the STRUCTURAL attribution predicate as DATA -- never a
free-form prose judgement. For each marker it returns PASS iff:
  1. a `## Lifted holds` record for <id> exists (the last one wins -- append-only,
     a later record supersedes an earlier one);
  2. its words, one line of any length, stand as whole words in a turn that came in from outside the
     agent in the named session, found by its id in any project folder of the transcript store
     (the gate record's check of the principal's words), a `>` line apart; on a task not Done that turn also answers
     this question: it names <id>, by the id, an option's id, the number of the shown item that asks it, a quote from
     it or a word for all the questions shown, the words standing in what it says of <id>; or
     it names no question and the text shown just before it names <id> and no other open one; the
     operator's pick in a dialog the agent opened counts so for the one question that dialog names;
     a Done task closed on or before the log's latest `## Debrief close (<date>)` footer, whose
     session is no longer in the store, has its lift read on its form, a round having read it;
  3. the lift date is a real calendar date and, on a Done task (state word in any letter case),
     not after the close (the task's own first `**Status:**` date, which must be a calendar
     date); a Todo task's date bounds nothing, so a task reopened in place keeps its earlier
     lift of the session form.
With `[record: <path>:<line>]` the words were said before the question was asked: the operator typed them himself in that
session, and on a task not Done that line, its path from the lane root, quotes them. It never lifts a task built ahead, nor one held by a repeated gate FAIL.
A record written before this form, `- <id> lifted-by: user@WR-<seconds> -- "<quote>" -- <date>`,
is read as a recorded lift on its form on a Done task only: the fixed role word `user`, an old
record id, a non-empty quote and the date rule above; on an open task it HOLDs, the gate running
before the close. A record of neither form HOLDs, naming both;
an actor in the deny-list (grant, standing-autonomy, default, assistant, subagent, arm) is exactly
the blanket-grant self-default this gate exists to catch.
A task built before the answer carries in its body `Built ahead (YYYY-MM-DD) on <id>: <option id>`, with
`, undone (YYYY-MM-DD)` at its end once the build is reverted. While that line stands, a lift passes only when
the answer names one option and it is the one built: by the option's id, by its letter, number or text as the question showed them,
by the pick of it in a dialog, or by a bare yes to a question whose shown text marks that one option as recommended. An option is a
body line `- <id>-<name>: <text>` of a task that waits on the question. An answer that names none, two or another one HOLDs. On a
Done task a quote that begins with an option's id is read as it stands, and a lift the round read is not read again.
Otherwise HOLD.

THE GRAMMAR -- read by a line parser, never a regular expression. Each line is
classified on its own (a trailing CR is dropped):
  - a task heading: `## ` (two hashes, then a space or tab) and the heading text;
    the heading `## Lifted holds` (any letter case) opens the record section;
  - the marker: `**Blocked-on question:**` (label in any letter case) at the start of
    the line, then one id made of ASCII letters, digits, `_` and `-`; anything else
    after the label makes the marker malformed (HOLD, never unguarded);
  - the status date: a `**Status:**` line whose first `(` opens `YYYY-MM-DD)`;
  - a record: `- `, the id, ` lifted-by: `, then `session` and a session id, or an actor with
    optionally `@` and an old record id (`WR-<10 ASCII digits>`), ` -- `, a double-quoted quote with no `"` inside, ` -- `, a
    `YYYY-MM-DD` date, optionally ` [record: <path>:<line>]` (the session form), optionally ` [supersedes: <prior>]`. Runs of spaces between parts are allowed.

Exit 0 = every markered task PASS (an unmarkered task is unguarded, PASS). Exit 1 =
>=1 HOLD. Exit 2 = config error (nothing to check, a vacuous root).

Ships inside the said plugin beside the Inspect skill that runs it (review-qa),
run natively -- never a vendored per-project copy. Feature-agnostic: pass task
logs and the lane root; it knows nothing about any one feature.
"""
from __future__ import annotations

import argparse
import datetime
import glob
import os
import sys

MARKER_LABEL = "**Blocked-on question:**"
# The one pattern that recognises the retired spellings -- only to HOLD with the rename, never to accept them.
OLD_SPELLINGS = {"marker": "**Blocked-on decision:**", "section": "decisions", "field": "resolved-by:"}
RENAME = ("old spelling -- rename the marker to `**Blocked-on question:**`, the section to "
          "`## Lifted holds`, the field to `lifted-by:`")
STATUS_LABEL = "**Status:**"
SECTION_NAME = "lifted holds"
FIELD_NAME = "lifted-by:"
ID_CHARS = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
DIGITS = frozenset("0123456789")

# The deny-list names the self-default actors for a precise message (the grant-basis self-default).
DENY = ("grant", "standing-autonomy", "default", "assistant", "subagent", "arm")


class ConfigError(Exception):
    """A misconfiguration -- exit 2, never PASS or HOLD."""


# --- the line parser ----------------------------------------------------------

def is_id(tok):
    return bool(tok) and all(c in ID_CHARS for c in tok)


def is_date(tok):
    return (len(tok) == 10 and tok[4] == "-" and tok[7] == "-"
            and all(tok[i] in DIGITS for i in (0, 1, 2, 3, 5, 6, 8, 9)))


def calendar_date(tok):
    """True for a `YYYY-MM-DD` that names a real day."""
    if not is_date(tok):
        return False
    try:
        datetime.date(int(tok[:4]), int(tok[5:7]), int(tok[8:]))
    except ValueError:
        return False
    return True


def heading2(line):
    """The text of a level-2 heading, else None."""
    if not line.startswith("##") or line.startswith("###"):
        return None
    if line[2:3] not in (" ", "\t"):
        return None
    return line[3:].strip()


def marker_rest(line):
    """The text after the marker label when the line is a marker line, else None."""
    if line[:len(MARKER_LABEL)].lower() != MARKER_LABEL.lower():
        return None
    return line[len(MARKER_LABEL):].strip()


def status_date(line):
    """The `(YYYY-MM-DD)` date of a `**Status:**` line, else None."""
    if not line.startswith(STATUS_LABEL):
        return None
    k = line.find("(", len(STATUS_LABEL))
    if k < 0 or line[k + 11:k + 12] != ")":
        return None
    d = line[k + 1:k + 11]
    return d if is_date(d) else None


class Cursor:
    """A left-to-right reader over one line."""

    def __init__(self, text):
        self.s, self.i = text, 0

    def spaces(self, at_least=0):
        j = self.i
        while self.i < len(self.s) and self.s[self.i] in " \t":
            self.i += 1
        return self.i - j >= at_least

    def word(self, w):
        if self.s.startswith(w, self.i):
            self.i += len(w)
            return True
        return False

    def token(self):
        j = self.i
        while self.i < len(self.s) and self.s[self.i] in ID_CHARS:
            self.i += 1
        return self.s[j:self.i]

    def upto(self, ch):
        k = self.s.find(ch, self.i)
        if k < 0:
            return None
        out, self.i = self.s[self.i:k], k + 1
        return out

    def rest(self):
        return self.s[self.i:]


def record_field(line):
    """(id, field) for a line shaped `- <id> <field>:`, else None -- any field word, old or new."""
    c = Cursor(line)
    if not c.word("-") or not c.spaces(1):
        return None
    rid = c.token()
    if not is_id(rid) or not c.spaces(1):
        return None
    j = c.i
    while c.i < len(c.s) and c.s[c.i] not in " \t":
        c.i += 1
    word = c.s[j:c.i]
    k = word.find(":")  # the field ends at its colon, with or without a space after it
    return (rid, word[:k + 1]) if k > 0 else None


# Look-alike folding for attempted markers: zero-width and soft-hyphen characters dropped, dash
# look-alikes made `-`, the common Cyrillic/Greek homoglyphs of Latin letters made Latin.
_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"))
_DASHES = dict.fromkeys(map(ord, "\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe63\uff0d"), "-")
_HOMOGLYPHS = str.maketrans("\u0430\u0435\u043e\u0440\u0441\u0443\u0445\u043a\u0456\u0458\u0412\u041a\u041c\u041d\u041e\u0420\u0421\u0422\u0425\u0410\u0415"
                            "\u03bf\u03ba\u03b5\u0391\u0392\u0395\u039a\u039f\u03a4\u0131\u017f",
                            "aeopcyxkijBKMHOPCTXAEokeABEKOTis")


def _fold(line):
    import unicodedata
    t = unicodedata.normalize("NFKC", line).translate(_ZERO_WIDTH).translate(_DASHES)
    return t.translate(_HOMOGLYPHS).casefold()


_DECORATION = " \t>-*+_#`'\"([{]})"


def _undecorate(t):
    """A folded line with its leading decoration removed: indentation, bullets, quotes, brackets,
    emphasis, heading hashes, HTML tags and comments, checkboxes, list letters and numbers."""
    while True:
        before = t
        t = t.lstrip(_DECORATION)
        if t.startswith("<!--"):
            t = t[4:]
        elif t.startswith("<"):
            k = t.find(">")
            t = t[k + 1:] if 0 < k < 40 else t
        if t[:2] == "x]":
            t = t[2:]
        if len(t) >= 2 and "a" <= t[0] <= "z" and t[1] in ".)" and t[2:3] in (" ", "\t", "*", "_"):
            t = t[2:]
        k = 0
        while k < len(t) and t[k] in DIGITS:
            k += 1
        if k and t[k:k + 1] in (".", ")"):
            t = t[k + 1:]
        if t == before:
            return t


def marker_like(line):
    """True when a line reads as an attempted marker, however decorated (indent, bullets, checkboxes,
    numbering, quotes, brackets, HTML, emphasis, look-alike characters): its first word, once the
    decoration is removed, is `blocked` / `blocking` (any joiner to the next word), and it names a
    question or a decision, or a colon follows within twenty letters. Plain prose (`Blocked on the
    migration; ...`, `No blocking decision`) is not one."""
    t = _undecorate(_fold(line))
    letters = "".join(c for c in t if "a" <= c <= "z")
    if not (letters.startswith("blocked") or letters.startswith("blocking")):
        return False
    j = 0
    while j < len(t) and not ("a" <= t[j] <= "z"):
        j += 1
    if t[j:j + 5] != "block":
        return False  # a letter outside a-z (an unmapped look-alike) before the word: not this rule
    head = letters[:40]
    if "question" in head or "decision" in head:
        return True
    k = t.find(":")
    return k >= 0 and len([c for c in t[:k] if "a" <= c <= "z"]) <= 20


def stray_markers(text):
    """[(line_no, kind, line)] for every marker the task grammar does not accept as a task's marker:
    `half` -- a marker-like line not in the exact form (bulleted, indented, colon outside the bold,
    doubled space, look-alike or full-width characters); `outside` -- an exact marker that sits before
    the first task heading or inside `## Lifted holds`. Each fails closed: HOLD, never unguarded."""
    found, in_task = [], False
    old = OLD_SPELLINGS["marker"].lower()
    for n, raw in enumerate(text.split("\n"), 1):
        line = raw[:-1] if raw.endswith("\r") else raw
        name = heading2(line)
        if name is not None:
            in_task = name.lower() != SECTION_NAME
            continue
        if line[:len(old)].lower() == old:
            continue  # the old marker is reported by old_spellings
        if marker_rest(line) is not None:
            if not in_task:
                found.append((n, "outside", line))
        elif marker_like(line):
            found.append((n, "half", line))
    return found


def old_spellings(text):
    """[(line_no, kind, detail)] for every retired spelling in a task log: the old marker label on any
    line, the retired section (a level-2 heading named OLD_SPELLINGS["section"] whose section holds a
    record line), or the old field on any record line. That heading with no record line is not said's."""
    found, in_old = [], False
    for n, raw in enumerate(text.split("\n"), 1):
        line = raw[:-1] if raw.endswith("\r") else raw
        name = heading2(line)
        if name is not None:
            in_old = name.lower() == OLD_SPELLINGS["section"]
            continue
        label = OLD_SPELLINGS["marker"]
        if line[:len(label)].lower() == label.lower():
            found.append((n, "marker", line[len(label):].strip()))
            continue
        rf = record_field(line)
        if rf and rf[1].lower() == OLD_SPELLINGS["field"]:
            found.append((n, "field", rf[0]))
        elif rf and in_old and rf[1].lower() == FIELD_NAME:
            found.append((n, "section", rf[0]))
    return found


def parse_record(line):
    """One record line -> dict(id, actor, turn, session, quote, date, record, sup), else None."""
    c = Cursor(line)
    if not c.word("-") or not c.spaces(1):
        return None
    rid = c.token()
    if not is_id(rid) or not c.spaces(1) or not c.word(FIELD_NAME):
        return None
    c.spaces()
    actor = c.token()
    if not actor:
        return None
    turn = session = None
    if actor == "session":  # the operator's words in a named session
        if not c.spaces(1):
            return None
        session = c.token()
        if not session or not session.strip("-"):
            return None
    elif c.word("@"):
        turn = c.token()
        if not turn:
            return None
    if not c.spaces(1) or not c.word("--") or not c.spaces(1) or not c.word('"'):
        return None
    quote = c.upto('"')
    if quote is None or not c.spaces(1) or not c.word("--") or not c.spaces(1):
        return None
    date = c.s[c.i:c.i + 10]
    if not is_date(date):
        return None
    c.i += 10
    sup = cite = None
    at = c.i
    if session and c.spaces(1) and c.word("[record:"):
        cite = (c.upto("]") or "").strip()
        if not cite:
            return None
    else:
        c.i = at
    if c.spaces(1) and c.word("[supersedes:"):
        c.spaces()
        sup = c.upto("]")
        if sup is None or not sup.strip():
            return None
        sup = sup.strip()
        c.spaces()
    if c.rest():
        return None
    return {"id": rid, "actor": actor, "turn": turn, "session": session, "quote": quote, "date": date, "record": cite, "sup": sup}


def parse_log(text):
    """A task log -> (tasks, records): tasks = [(name, [lines])] for every level-2 section
    except `## Lifted holds`; records = every well-formed record line in those sections."""
    tasks, records, cur, in_ledger = [], [], None, False
    for raw in text.split("\n"):
        line = raw[:-1] if raw.endswith("\r") else raw
        name = heading2(line)
        if name is not None:
            in_ledger = name.lower() == SECTION_NAME
            cur = None if in_ledger else (name, [])
            if cur is not None:
                tasks.append(cur)
            continue
        if in_ledger:
            rec = parse_record(line)
            if rec:
                records.append(rec)
        elif cur is not None:
            cur[1].append(line)
    return tasks, records


# --- inputs -------------------------------------------------------------------

def _read(path):
    """A file's text (a leading byte-order mark dropped); an unreadable file is a ConfigError."""
    try:
        with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
            return fh.read()
    except OSError as e:
        raise ConfigError(f"cannot read {shown(path)}: {e.strerror or e}")


def old_record_id(tok):
    """True for `WR-<10 ASCII digits>` with an optional `-<digits>` suffix."""
    if not tok.startswith("WR-") or len(tok) < 13 or not all(c in DIGITS for c in tok[3:13]):
        return False
    rest = tok[13:]
    return rest == "" or (rest[:1] == "-" and len(rest) > 1 and all(c in DIGITS for c in rest[1:]))


def shown(text, cap=80):
    """Log-derived text as printed: printable ASCII only, capped (builder-authored input)."""
    return "".join(c if 0x20 <= ord(c) < 0x7f else "?" for c in str(text))[:cap]


def resolve_task_files(roots):
    """(files, empty_roots) -- a root matching zero files is a vacuity error, never a
    silent PASS (a typo'd glob or a wrong cwd)."""
    files, empty = [], []
    for root in roots:
        got = []
        if os.path.isfile(root):
            got = [root]
        elif os.path.isdir(root):
            got = [os.path.join(dp, fn) for dp, _dn, fns in os.walk(root)
                   for fn in fns if fn.endswith(".md")]
        else:
            got = [p for p in glob.glob(root, recursive=True) if os.path.isfile(p)]
        (files.extend(sorted(got)) if got else empty.append(root))
    return files, empty


# --- the predicate ------------------------------------------------------------

class Verdict:
    __slots__ = ("state", "task", "qid", "reason")

    def __init__(self, state, task, qid, reason):
        self.state, self.task, self.qid, self.reason = state, task, qid, reason

    def __str__(self):  # every builder-derived part printed as printable ASCII, capped
        head = f"  [{self.state}] {shown(self.task, 160)}"
        reason = shown(self.reason, 1000)  # its builder-derived parts are capped where they are built
        return head + (f" (question {shown(self.qid, 40)}): {reason}" if self.qid else f": {reason}")


FORMS = ('a lift is `- <id> lifted-by: session <session id> -- "<the principal\'s words>" -- <date>`; '
         'a line written before it reads `user@WR-<seconds>` in place of the session')


def _gate_record():
    """The gate record module of the sibling board skill."""
    import importlib.util
    board = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "board")
    if board not in sys.path:
        sys.path.insert(0, board)  # the gate record imports the backlog engine beside it
    spec = importlib.util.spec_from_file_location("said_gate_record", os.path.join(board, "gate_record.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _session_gone(root, session):
    """True when the transcript store exists and no path of the session is in it (a link or a folder counts as present)."""
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    if not os.path.isdir(os.path.join(base, "projects")):
        return False
    files = _gate_record()._session_files(os.path.realpath(os.path.abspath(root)), session)
    return not any(os.path.exists(f) or os.path.islink(f) for f in files)


def _first_date(text):
    """The first calendar `YYYY-MM-DD` in `text` with no digit on either side, else None."""
    for i in range(len(text) - 9):
        tok = text[i:i + 10]
        if calendar_date(tok) and not text[i - 1:i].isdigit() and not text[i + 10:i + 11].isdigit():
            return tok
    return None


def debrief_closed(text):
    """The latest date of the task log's `## Debrief close` footers (the first date in each heading), or None.
    Lines are split as the log reader splits them; a fenced block is skipped."""
    last, fence = None, False
    for line in text.split("\n"):
        line = line[:-1] if line.endswith("\r") else line
        mark = line.lstrip()[:3]
        if mark in ("```", "~~~") and (not fence or fence == mark):
            fence = False if fence else mark
            continue
        head = None if fence else heading2(line)
        if head is not None and head.casefold().startswith("debrief close"):
            day = _first_date(head[len("debrief close"):])
            if day:
                last = max(last or day, day)
    return last


def other_questions(tasks, records, rec, root):
    """What the check of an answer needs of the log's other questions: `closed`, the ids whose every task was Done before the
    day of the lift `rec`; `lifts`, {id: the words of its last lift in the same session, or "" for one with none}; `past`, {id: the
    day of its last lift}, for a lift by a record or in another session that stands above `rec` and passes."""
    qid, day, gate = rec["id"], rec["date"], _gate_record()
    states = {}
    for _name, lines in tasks:
        state, done = task_status_of(lines)
        for other in markers_of(lines)[0]:
            states.setdefault(other, []).append((state or "").casefold() == "done" and calendar_date(done or "") and done < day)
    last = {q: next((r for r in reversed(records) if r["id"] == q and r["session"]), None) for q in states if q != qid and is_id(q)}

    def passes(q, r):
        how = {"typed": True} if r["record"] else {"about": q, "lifts": dict.fromkeys(set(states) - {q}, "")}
        return not (gate.operator_words(root, r["quote"], r["session"], **how) or r["record"] and gate.record_quotes(root, r["record"], r["quote"]))
    above = {q: r for q, r in last.items() if r and (r["record"] or r["session"] != rec["session"])
             and records.index(r) < records.index(rec) and r["date"] <= day}
    return {"closed": [q for q, past in states.items() if q != qid and all(past)],
            "lifts": {q: r["quote"] if r and not r["record"] and r["session"] == rec["session"] else "" for q, r in last.items()},
            "past": {q: r["date"] for q, r in above.items() if passes(q, r)}}


def judge_marker(task_name, task_status, qid, records, root, closed=None, tasks=()):
    """PASS/HOLD for one marker -- the structural predicate only. `closed`: the date of the log's latest debrief close;
    `tasks`: the log's tasks, for the other questions an answer may name."""
    recs = [r for r in records if r["id"] == qid]
    if not recs:
        return Verdict("HOLD", task_name, qid, "no well-formed `## Lifted holds` record for it -- " + FORMS)
    r = recs[-1]  # append-only: the last record supersedes any earlier one
    actor = r["actor"]
    if r["session"]:
        form = "the operator's words in session %s" % shown(r["session"], 60)
    elif actor == "user" and r["turn"] and old_record_id(r["turn"]):  # an old line: a recorded lift on its form
        if (task_status[0] or "").casefold() != "done":  # the gate runs before the close: an open task needs the session form
            return Verdict("HOLD", task_name, qid, "a line of the old form lifts only a task closed before it; "
                           "lift an open task with the operator's words -- " + FORMS)
        form = "a recorded lift on its old form (record %s)" % r["turn"]
    elif actor.lower() in DENY:
        return Verdict("HOLD", task_name, qid,
                       f"lifted-by actor '{actor}' is a self-default basis, not the operator -- {FORMS}")
    else:
        return Verdict("HOLD", task_name, qid, f"lifted-by '{shown(actor, 40)}"
                       + (f"@{shown(r['turn'], 40)}" if r["turn"] else "") + f"' is of neither form -- {FORMS}")
    if not r["quote"].strip():
        return Verdict("HOLD", task_name, qid, "the lift carries an empty quote (no verbatim evidence)")
    state, status_day = task_status
    done = (state or "").casefold() == "done"
    if done and not calendar_date(status_day or ""):
        return Verdict("HOLD", task_name, qid,
                       "the Done task's `**Status:**` line carries no calendar date to bound the lift against")
    if not calendar_date(r["date"]):
        return Verdict("HOLD", task_name, qid, f"the lift date {r['date']} is not a calendar date")
    if done and r["date"] > status_day:
        return Verdict("HOLD", task_name, qid,
                       f"the lift ({r['date']}) is dated after the task closed ({status_day}) -- put the task "
                       "back to Todo, keep the lift, and close it again with a new date")
    if r["record"] and any(line.startswith("Gate FAIL: ") for _n, lines in tasks if qid in markers_of(lines)[0] for line in lines):
        return Verdict("HOLD", task_name, qid, "a record never lifts a task held by a repeated gate FAIL: ask the question")
    if r["session"]:
        try:
            how = {"typed": True} if r["record"] else {} if done else dict(other_questions(tasks, records, r, root), about=qid)
            bad = _gate_record().operator_words(root, r["quote"], r["session"], **how)
            why = _gate_record().record_quotes(root, r["record"], r["quote"]) if r["record"] and not (bad or done) else None
            gone = bool(bad and done and closed and status_day <= closed and bad[1].startswith("not words from outside")
                        and _session_gone(root, r["session"]))
        except Exception as e:  # a check that cannot run is a configuration error, never a verdict
            raise ConfigError("the check of the operator's words could not run: %s" % shown(repr(e), 120))
        if gone:
            return Verdict("PASS", task_name, qid, f"a lift the round read before the debrief close ({form}, "
                           f"{r['date']}; the session has left the transcript store)")
        if bad:
            return Verdict("HOLD", task_name, qid, ("" if bad[1].startswith("ask again") else "the lift's words: ") + bad[1])
        if why:
            return Verdict("HOLD", task_name, qid, "the record %s: %s; ask the question" % (shown(r["record"]), why))
    return Verdict("PASS", task_name, qid, f"operator-attributed ({form}, {r['date']})")


AHEAD = "Built ahead"


def ahead_line(line):
    """{day, qid, option, undone} of a `Built ahead (YYYY-MM-DD) on <id>: <option id>[, undone (YYYY-MM-DD)]` line (a list
    dash or a closing full stop allowed), False for a line that starts so and reads otherwise, None for any other line."""
    c = Cursor(line.strip().lstrip("-*` ").rstrip(".` "))
    if not c.s.casefold().startswith(tuple(AHEAD.casefold() + end for end in (" (", " on ", ":"))):
        return None
    if c.s[len(AHEAD):len(AHEAD) + 2] != " (":
        return False
    c.i = len(AHEAD) + 2
    day, c.i = c.s[c.i:c.i + 10], c.i + 10
    if not calendar_date(day) or not c.word(") on "):
        return False
    qid = c.token()
    if not is_id(qid) or not c.word(": "):
        return False
    option = c.token()
    if not option.startswith(qid + "-") or len(option) == len(qid) + 1:
        return False
    undone = c.word(", undone (")
    if undone:
        if not calendar_date(c.s[c.i:c.i + 10]) or c.s[c.i + 10:] != ")":
            return False
    elif c.rest():
        return False
    return {"day": day, "qid": qid, "option": option, "undone": undone}


def options_of(tasks, qid):
    """{option id: its text} of a question: each `- <id>-<name>: <text>` body line of a task that waits on it."""
    out = {}
    for _name, lines in tasks:
        if qid not in markers_of(lines)[0]:
            continue
        for line in lines:
            c = Cursor(line.strip())
            if c.word("-") and c.spaces(1):
                tok = c.token()
                if tok.startswith(qid + "-") and len(tok) > len(qid) + 1 and c.word(":"):
                    out.setdefault(tok, c.rest().strip())
    return out


def quoted_option(words, options):
    """The one option id a quote begins with, when it names no other and asks nothing; else None."""
    named = options & set("".join(ch if ch in ID_CHARS else " " for ch in words).split())
    return next((n for n in named if len(named) == 1 and "?" not in words and words.startswith(n)), None)


def judge_built(task_name, state, qid, built, tasks, records, root):
    """The answer against the build of a task built ahead: None when it names one option and that is the built one, else the
    HOLD. `state`: the task's state word."""
    options, done = options_of(tasks, qid), (state or "").casefold() == "done"
    last = [r for r in records if r["id"] == qid][-1]
    if last["record"]:
        return Verdict("HOLD", task_name, qid, "a record never lifts a task built ahead: ask which option, by its id")
    if built not in options:
        return Verdict("HOLD", task_name, qid, "built ahead on `%s`, no option line `- %s: ...` of the question" % (shown(built, 40), shown(built, 40)))
    option, why = quoted_option(last["quote"], set(options)) if done else None, ""
    if not option and last["session"]:
        if done and _session_gone(root, last["session"]):
            return None  # the round read the answer; `judge_marker` holds a lift no round read
        try:
            option, why = _gate_record().chosen(root, last["quote"], last["session"], qid, options, done, **other_questions(tasks, records, last, root))
        except Exception as e:  # a check that cannot run is a configuration error, never a verdict
            raise ConfigError("the check of the operator's words could not run: %s" % shown(repr(e), 120))
    if option == built:
        return None
    if option:
        why = "the answer is `%s`, the build is `%s`: undo the build first (built_ahead.py undo)" % (option, built)
    else:
        why = "ask again, answer as: %s -- the answer %s" % (
            shown(" or ".join(sorted(options)), 120), why or "names none of the question's options")
    return Verdict("HOLD", task_name, qid, why)


def markers_of(lines):
    """[(rest)] for every marker line in a task's lines, plus the task's status date."""
    found, date = [], None
    for line in lines:
        rest = marker_rest(line)
        if rest is not None:
            found.append(rest)
        elif date is None:
            date = status_date(line)
    return found, date


def task_status_of(lines):
    """(state word, date) from the task's own first `**Status:**` line, else (None, None). The state
    is the first word after the label (`Todo`, `Done`, ...); the date is that line's `(YYYY-MM-DD)`."""
    for line in lines:
        if line.startswith(STATUS_LABEL):
            return line[len(STATUS_LABEL):].strip().split(" ")[0].split("(")[0], status_date(line)
    return None, None


def judge_file(path, root):
    """Every markered task in a log -> a Verdict; an unmarkered log yields one 'no marker' PASS.
    A retired spelling anywhere in the log HOLDs (no exemption by status or date)."""
    text = _read(path)
    tasks, records = parse_log(text)
    closed = debrief_closed(text)
    verdicts = [Verdict("HOLD", f"{path}:{n}", None, f"{kind} `{shown(detail, 40)}`: {RENAME}")
                for n, kind, detail in old_spellings(text)]
    for n, kind, line in stray_markers(text):
        if "decision" in line.casefold():
            why = f"a half-recognised marker in the old spelling: {RENAME}"
        elif kind == "outside":
            why = "a marker outside any task (before the first `## ` task heading or in `## Lifted holds`)"
        else:
            why = "a half-recognised marker -- write it as `**Blocked-on question:** <id>` at the start of the line"
        verdicts.append(Verdict("HOLD", f"{path}:{n}", None, f"`{shown(line.strip(), 50)}`: {why}"))
    for name, lines in tasks:
        found, _date = markers_of(lines)
        tstat, lifted = task_status_of(lines), set()
        for rest in found:  # every marker on the task is judged -- a second one is never shadowed
            if not is_id(rest):
                verdicts.append(Verdict("HOLD", f"{path}:{name}", rest or "(empty)",
                                        "malformed `Blocked-on question` marker -- expected a bare `<id>`"))
                continue
            verdicts.append(judge_marker(f"{path}:{name}", tstat, rest, records, root, closed, tasks))
            lifted |= {rest} if verdicts[-1].state == "PASS" else set()
        for built in [a for a in map(ahead_line, lines) if a is not None]:
            if not built:
                verdicts.append(Verdict("HOLD", f"{path}:{name}", None, "malformed `Built ahead` line -- expected "
                                        "`Built ahead (YYYY-MM-DD) on <id>: <option id>[, undone (YYYY-MM-DD)]`"))
            elif built["undone"]:
                continue
            elif built["qid"] not in found:
                verdicts.append(Verdict("HOLD", f"{path}:{name}", built["qid"], "built ahead with no `Blocked-on question` marker for it"))
            elif built["qid"] in lifted:
                verdicts.extend(filter(None, [judge_built(f"{path}:{name}", tstat[0], built["qid"], built["option"], tasks, records, root)]))
    if not verdicts:
        verdicts.append(Verdict("PASS", path, None, "no `Blocked-on question` marker -- unguarded"))
    return verdicts


# --- driver -------------------------------------------------------------------

BANNER = "hold-gate -- structural attribution predicate for a lifted hold\n" + "-" * 60


def cmd_check(args):
    if not args.tasks:
        raise ConfigError("nothing to check: pass --tasks")
    task_files, empty = resolve_task_files(args.tasks)
    if empty:
        raise ConfigError("a --tasks root matched zero files (a gate that scans nothing must not PASS): "
                          + ", ".join(empty))

    root = os.path.realpath(os.path.abspath(args.root or os.getcwd()))
    verdicts = []
    for p in task_files:
        verdicts.extend(judge_file(p, root))

    holds = [v for v in verdicts if v.state == "HOLD"]
    print(BANNER)
    print(f"scope: {len(task_files)} task file(s), lane root: {shown(root, 160)}")
    print("-" * 60)
    for v in verdicts:
        print(v)
    print("-" * 60)
    print(f"{'HOLD' if holds else 'PASS'}, {len(verdicts) - len(holds)} PASS, {len(holds)} HOLD")
    print("(structural predicate only; the semantic 'answers, not merely mentions' check is agent-side)")
    return 1 if holds else 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="hold-gate", description="anti-self-default hold gate")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="check task logs against their `## Lifted holds` records")
    c.add_argument("--tasks", nargs="*", default=[], help="task-log files/dirs/globs")
    c.add_argument("--root", default=None, help="the lane root, whose transcript store holds the sessions (default: cwd)")
    c.set_defaults(fn=cmd_check)
    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except ConfigError as e:
        print(BANNER)
        print(f"  [CONFIG] {e}")
        print("-" * 60)
        print("CONFIG-ERROR, nothing was checked -- fix the inputs.")
        return 2


if __name__ == "__main__":
    sys.exit(main())
