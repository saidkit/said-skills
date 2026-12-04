#!/usr/bin/env python3
"""The mechanical part of review-qa in one run.

  qa_checks.py <feature-id> --root <lane-root> [--task <task-id>]... [--base <rev>] [--head <rev>]

Scope: every Done task of the feature's task log (`SAID.task-log:`), or the `--task` ids. For each task in scope it
checks the `### Fix` body holds a line that is neither blank nor an HTML comment (R-QA-07) and runs
`earned-rules.py check` on it (the `Rules applied:` line; a lane with no `## Earned rules` reads WARN). Then it reads the lane's
`<SAID.docs-root>qa/feature-qa-checklist.md` and, for each row of its table, its last column `command`:
  - `-`, or a command with a `<file>` slot: READ IN SESSION (a judgment, or one run per changed file);
  - the lane's own `SAID.commands:` value: BY RECOMPUTE (the gate recompute runs it once);
  - a command with a `<task-id>` or `<task-base>` slot: run once per task in scope; `<task-base>` is the task's
    `Task base: <sha>` line in its `### Fix`;
  - any other: run once. Slots `<feature-id>`, `<tasks-log>`, `<said-plugin>` (this plugin's root) always fill;
    `<base>` and `<head>` fill from --base and --head (--head defaults to HEAD when --base is given).
A row with no id, or fewer cells than its header, is ERROR (`no id`, `short row`); an escaped pipe stays a pipe inside its
cell. A command with a slot left unfilled is NOT RUN, naming the slot. A run command is run from the lane root by the
shell, its stdin empty: its verdict is FAIL when the first word of its output is FAIL, that word on exit 0 when it is PASS or WARN, else PASS on exit 0, ERROR on
exit 2 (the command's own error, read in session against the row's applies-to) and FAIL on any other exit. One row a check, `| <section> | <check> | <verdict> | <evidence> |`, then the last line
`review-qa checks: PASS|FAIL, <n> row(s): <p> PASS, <f> FAIL, <w> WARN, <r> not run`. A checklist with no
`command` column prints `review-qa checks: the checklist has no command column` and lists every row READ IN SESSION;
no checklist runs only the Fix check, after the line `review-qa checks: no checklist at <path>`.
Exit 0 no FAIL, 1 a FAIL, 2 an error (`error: <why>`).
"""
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "board"))
import gate_record  # noqa: E402  the one reader of the lane block

PLUGIN = os.path.realpath(os.path.join(HERE, "..", ".."))
HEADING = re.compile(r"^## ([A-Z][A-Za-z0-9-]*-[0-9]+):")
SLOT = re.compile(r"<[a-z-]+>")
ESC = "\0"  # an escaped pipe inside a cell


class Error(Exception):
    pass


def key(root, name, fid=None):
    v = (gate_record.lane_key(root, name) or "").strip().strip("`'\"")
    return v.replace("<id>", fid) if fid else v


def tasks(path):
    """Each task of the log: (id, status word, Fix body lines)."""
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        raise Error("no task log at %s" % path)
    out, cur, in_fix = [], None, False
    for ln in text.split("\n"):
        if ln.startswith("## "):
            m = HEADING.match(ln)
            cur, in_fix = ([m.group(1), "", []] if m else None), False
            if cur:
                out.append(cur)
        elif cur is None:
            continue
        elif ln.startswith("### "):
            in_fix = ln.strip() == "### Fix"
        elif in_fix:
            cur[2].append(ln)
        elif not cur[1]:
            s = re.match(r"\*\*Status:\*\*\s*(\w+)", ln)
            cur[1] = s.group(1) if s else ""
    return [tuple(t) for t in out]


def filled(body):
    text = re.sub(r"<!--.*?-->", "", "\n".join(body), flags=re.S)
    return any(l.strip() for l in text.split("\n"))


def rows(path):
    """(id, command, why-unreadable) per row of each `| id |` table; with no command column every row is `-` (read in session)."""
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().split("\n")
    except OSError:
        print("review-qa checks: no checklist at %s" % path)
        return []
    heads = [n for n, l in enumerate(lines) if re.match(r"\s*\|\s*id\s*\|", l, re.I)]
    nocmd = not heads or "command" not in [c.strip().lower() for c in lines[heads[0]].split("|")]
    if nocmd:
        print("review-qa checks: the checklist has no command column")
    out = []
    for h in heads:  # every id table of the file, a sectioned checklist included
        width = len(lines[h].strip().rstrip("|").split("|")[1:])
        for n, l in enumerate(lines[h + 1:], h + 1):
            if not l.strip().startswith("|"):
                break
            cells = [c.strip().replace(ESC, "|") for c in l.strip().replace("\\|", ESC).rstrip("|").split("|")[1:]]
            rid = cells[0].strip("*` ") if cells else ""
            if cells and all(re.fullmatch(r":?-+:?", c) for c in cells):
                continue  # the separator row
            if not rid:
                out.append(("row-%d" % (n + 1), None, "no id"))
            elif not nocmd and len(cells) < width:
                out.append((rid, None, "short row: %d of %d cells" % (len(cells), width)))
            else:  # every row, whatever its id spelling
                out.append((rid, "-" if nocmd else cells[-1].strip("`").strip(), None))
    return out


def run(root, cmd):
    r = subprocess.run(cmd, shell=True, cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    text = (r.stdout + r.stderr).strip()
    first = (text.split() or [""])[0].rstrip(":")
    verdict = first if first == "FAIL" or (first in ("PASS", "WARN") and r.returncode == 0) else {
        0: "PASS", 2: "ERROR"}.get(r.returncode, "FAIL")
    ev = " ".join(text.split())
    ev = ("exit %d; " % r.returncode) + (ev[-160:] if len(ev) > 160 else ev)
    return verdict, ev.replace("|", "/")


def main(argv):
    if not argv or argv[0].startswith("-"):
        print("error: usage: qa_checks.py <feature-id> --root <lane-root> [--task <id>]... [--base <rev>] [--head <rev>]")
        return 2
    fid, opts, want, i = argv[0], {}, [], 1
    while i < len(argv):
        if i + 1 >= len(argv) or argv[i] not in ("--root", "--task", "--base", "--head"):
            print("error: unknown or incomplete option %s" % argv[i])
            return 2
        if argv[i] == "--task":
            want.append(argv[i + 1])
        else:
            opts[argv[i][2:]] = argv[i + 1]
        i += 2
    root = os.path.realpath(os.path.abspath(opts.get("root", ".")))
    try:
        log = os.path.join(root, key(root, "task-log", fid))
        if not key(root, "task-log"):
            raise Error("the lane declares no SAID.task-log: key")
        every = tasks(log)
        ids = [t[0] for t in every]
        for w in want:
            if w not in ids:
                raise Error("no task %s in %s" % (w, log))
        scope = [t for t in every if t[1] == "Done" and (not want or t[0] in want)]
        table = rows(os.path.join(root, key(root, "docs-root") or "docs/", "qa", "feature-qa-checklist.md"))
    except Error as e:
        print("error: %s" % e)
        return 2
    out = []
    for tid, _, body in scope:
        ok = filled(body)
        out.append(("fix/%s" % tid, "R-QA-07 Fix filled", "PASS" if ok else "FAIL",
                    "a line in its `### Fix`" if ok else "`### Fix` is empty or a scaffold comment"))
        v, ev = run(root, "%s %s check --claude-md %s --task-file %s --task-id %s --adr-date 2026-09-08" % (
            sys.executable, os.path.join(HERE, "earned-rules.py"), os.path.join(root, "CLAUDE.md"), log, tid))
        out.append(("rules/%s" % tid, "Rules applied", v, ev))
    lane_cmd = key(root, "commands")
    base = opts.get("base")
    fixed = {"<feature-id>": fid, "<tasks-log>": log, "<said-plugin>": PLUGIN}
    if base:
        fixed.update({"<base>": base, "<head>": opts.get("head", "HEAD")})
    for rid, cmd, bad in table:
        if bad:
            out.append((rid, rid, "ERROR", bad))
            continue
        if cmd in ("", "-") or "<file>" in cmd:
            out.append((rid, rid, "READ IN SESSION", "no command" if cmd in ("", "-") else "one run per changed file"))
            continue
        if lane_cmd and cmd == lane_cmd:
            out.append((rid, rid, "BY RECOMPUTE", "the lane command; the gate recompute runs it"))
            continue
        per_task = "<task-id>" in cmd or "<task-base>" in cmd
        for tid, _, body in (scope if per_task else [(None, None, [])]):
            slots = dict(fixed)
            if tid:
                slots["<task-id>"] = tid
                tb = next((m.group(1) for m in (re.match(r"\s*-?\s*Task base:\s*`?([0-9a-f]{7,40})", l) for l in body) if m), None)
                if tb:
                    slots["<task-base>"] = tb
            c = SLOT.sub(lambda m: slots.get(m.group(0), m.group(0)), cmd)
            check = "%s %s" % (rid, tid) if tid else rid
            left = [s for s in SLOT.findall(c) if s in ("<feature-id>", "<task-id>", "<task-base>", "<tasks-log>", "<base>", "<head>", "<said-plugin>")]
            if left:
                out.append((rid, check, "NOT RUN", "slot %s not given" % ", ".join(sorted(set(left)))))
                continue
            v, ev = run(root, c)
            out.append((rid, check, v, ev))
    print("| section | check | verdict | evidence |")
    print("|---|---|---|---|")
    for r in out:
        print("| %s | %s | %s | %s |" % r)
    n = lambda v: sum(1 for r in out if r[2] == v)
    fails = n("FAIL")
    print("review-qa checks: %s, %d row(s): %d PASS, %d FAIL, %d WARN, %d not run" % (
        "FAIL" if fails else "PASS", len(out), n("PASS"), fails, n("WARN"), len(out) - n("PASS") - fails - n("WARN")))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
