#!/usr/bin/env python3
"""record-check: the feature's records, checked before a paid read, by the readers the gates already ship.

    record_check.py <feature-id> --root <lane-root> [--task <task-id>]

Runs, over the feature the lane's `SAID.feature-spec:`, `SAID.task-log:` and `SAID.working:` keys name:
  covers  `review-qa/covers-read.py` over the task log (with the working dir's `rulings.md` when it exists): each
          `stale-cite: FAIL` line, a backticked or otherwise malformed id included;
  table   `debrief/debrief-rows.py table` over the spec and the task log: each `stale:`, `extra:` or `missing:` line;
  hold    `review-qa/hold-gate.py check` over the task log, only when it holds a `**Blocked-on question:**` marker:
          each held marker (a lift with no ruling it can verify, a lane with no rulings list included);
  main    the lane repo's local default branch behind its remote: a note, never a finding.
With --task, only the findings that name that task id are kept (impl's close report on the task's own lines).
Prints one `record check: <check>: <line>` per finding, `record check: note: <line>` per note, then
`record-check: <n> finding(s)`. Read-only. Exit 0 with no finding, 1 with one, 2 with `error: <why>`.
"""
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gate_record  # noqa: E402

COVERS = os.path.join(SKILLS, "review-qa", "covers-read.py")
TABLE = os.path.join(SKILLS, "debrief", "debrief-rows.py")
HOLD = os.path.join(SKILLS, "review-qa", "hold-gate.py")
MARKER = re.compile(r"(?im)^\*\*blocked-on question:\*\*")


class Error(Exception):
    pass


def lane_path(root, key, fid):
    value = (gate_record.lane_key(root, key) or "").strip().strip("`'\"")
    if not value:
        raise Error("the lane declares no SAID.%s: key" % key)
    return os.path.normpath(os.path.join(root, value.replace("<id>", fid)))


def run(script, args):
    r = subprocess.run([sys.executable, "-I", script] + args, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def covers(root, log, working):
    args = ["--task-file", log, "--root", root, "--working", working]
    rulings = os.path.join(working, "rulings.md")
    if os.path.isfile(rulings):
        args += ["--rulings", rulings]
    code, out = run(COVERS, args)
    if code == 2:
        raise Error("covers-read: %s" % out.strip().split("\n")[-1])
    return [ln[len("stale-cite: FAIL "):] for ln in out.split("\n") if ln.startswith("stale-cite: FAIL ")]


def table(spec, log):
    code, out = run(TABLE, ["table", spec, log])
    if code == 2:
        raise Error("debrief-rows table: %s" % out.strip().split("\n")[-1])
    return [ln for ln in out.split("\n") if ln.startswith(("stale: ", "extra: ", "missing: "))]


def hold(root, log, working):
    with open(log, encoding="utf-8", errors="replace") as fh:
        if not MARKER.search(fh.read()):
            return []
    rulings = os.path.join(working, "rulings.md")
    if not os.path.isfile(rulings):  # a marker with no rulings list: no lift can be verified
        return ["a **Blocked-on question:** marker and no rulings list at %s" % os.path.relpath(rulings, root)]
    top = subprocess.run(["git", "-C", os.path.dirname(rulings), "rev-parse", "--show-toplevel"], capture_output=True,
                         text=True).stdout.strip() or root  # a ruling's paths resolve from the list's own repo
    code, out = run(HOLD, ["check", "--tasks", log, "--root", top, "--rulings", rulings])
    if code not in (0, 1):
        raise Error("hold-gate: %s" % out.strip().split("\n")[-1])
    return [ln.strip()[len("[HOLD] "):] for ln in out.split("\n") if ln.strip().startswith("[HOLD] ")]


def main_behind(root):
    def git(*a):
        r = subprocess.run(["git", "-C", root] + list(a), capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else ""
    remote = git("symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD")  # origin/main or origin/master
    if not remote:
        return []
    local = remote.split("/", 1)[1]
    n = git("rev-list", "--count", "%s..%s" % (local, remote))
    return ["local %s is %s commit(s) behind %s" % (local, n, remote)] if n and n != "0" else []


def check(fid, root):
    root = os.path.realpath(os.path.abspath(root))
    spec, log = lane_path(root, "feature-spec", fid), lane_path(root, "task-log", fid)
    working = lane_path(root, "working", fid)
    if not os.path.isfile(spec) or not os.path.isfile(log):
        raise Error("the feature has no spec or no task log (%s)" % os.path.relpath(spec, root))
    found = [("covers", x) for x in covers(root, log, working)]
    found += [("table", x) for x in table(spec, log)]
    found += [("hold", x) for x in hold(root, log, working)]
    return found, main_behind(root)


def of_task(found, tid):
    """The findings whose line names tid as a whole id."""
    mark = re.compile(r"(?<![A-Za-z0-9_-])%s(?![A-Za-z0-9_-])" % re.escape(tid))
    return [(k, line) for k, line in found if mark.search(line)]


def main(argv):
    opts = dict(zip(argv[1::2], argv[2::2]))
    if len(argv) not in (3, 5) or "--root" not in opts or set(opts) - {"--root", "--task"}:
        print("usage: record_check.py <feature-id> --root <lane-root> [--task <task-id>]")
        return 2
    try:
        found, notes = check(argv[0], opts["--root"])
        if "--task" in opts:
            found = of_task(found, opts["--task"])
    except (Error, OSError) as e:
        print("error: %s" % e)
        return 2
    for kind, line in found:
        print("record check: %s: %s" % (kind, line))
    for line in notes:
        print("record check: note: %s" % line)
    print("record-check: %d finding(s)" % len(found))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
