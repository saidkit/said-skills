#!/usr/bin/env python3
"""The tasks built before the operator's answer (`/said:impl <task-id> ahead`), read from the task logs and from the
branch's commits. Reads only.

  built_ahead.py list --root <lane-root>
  built_ahead.py undo --root <lane-root> --question <id>

A build commit carries `built ahead, held on <id>` and its task's id in its message; its task's log line reads
`Built ahead (YYYY-MM-DD) on <id>: <option id>`. The logs are the lane's and, for a commit of their task, those of the
other lanes of the workspace; the commits are those HEAD reaches in the lane's repo, a mount that is its own repo and a
docs repo beside the lane.

list: one `held: <task-id> ...` line for every task built ahead that is not settled, of any feature, then
  `merge held by <n> task(s) built ahead: <ids>` (exit 1), or `merge not held: no task built ahead` (exit 0).
  A task is settled when it is Done and hold-gate.py passes it. Held besides: a build commit no task log answers for,
  one whose task says `undone` while no revert of it is on the branch, and a task whose build is found in no commit. A
  task built on another branch only is a `remark:` where the docs are a repo of their own and HEAD does not hold the
  build's change; else it is held, the build having come in by a squash.
undo: how to take back every build on the question, in the order to run it: `revert: git -C <repo> revert --no-edit
  <sha>...`, the newest build first; then `recheck: <task-id>` for each task closed after the first of those builds and
  before their revert, of any feature. A build commit that also holds a task log or a spec, or a task with no build
  commit, prints `stop: ...` (exit 1) and no revert line. Exit 0 with the lists; after the reverts the same call still
  prints the recheck lines.
Exit 2 = a usage, lane or git error (`error: <why>`).
"""
import importlib.util
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "board"))
import gate_record  # noqa: E402  the one reader of the lane block and of the commits

_spec = importlib.util.spec_from_file_location("said_hold_gate", os.path.join(HERE, "hold-gate.py"))
hold = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hold)

HELD_ON = re.compile(r"built ahead, held on ([A-Za-z0-9_-]+)")
REVERTS = re.compile(r"This reverts commit ([0-9a-f]{7,40})")


class Task:
    def __init__(self, tid, name, path, lines, own):
        self.id, self.name, self.path, self.own = tid, name, path, own  # own: of this lane, not of another lane of the workspace
        self.state, self.day = hold.task_status_of(lines)
        self.done = (self.state or "").casefold() == "done"
        self.lines = [a for a in map(hold.ahead_line, lines) if a is not None]


def lanes(root):
    """The physical root of every other lane of the workspace, from the registries above the lane root."""
    import said_status
    top, d, out = gate_record.git_top(root) or root, root, []
    while True:
        try:
            rows, _ = said_status.read_lane_registry(d)
        except said_status.RegistryRefused as e:
            raise gate_record.Error("the SAID.lanes: line of %s is refused: %s" % (os.path.join(d, "CLAUDE.md"), e))
        out += [os.path.realpath(os.path.join(d, r.strip())) for _tok, r in rows]
        if d == top or os.path.dirname(d) == d:
            return [p for p in dict.fromkeys(out) if p != root and os.path.isdir(p)]
        d = os.path.dirname(d)


def read(root):
    """(tasks by id, {repo folder: commit rows}, {sha of a commit whose change is reverted: the revert's row})."""
    tasks, known = {}, {}
    for lane in [root] + lanes(root):
        known.update({k: v for k, v in gate_record.log_ids(lane).items() if k not in known})
        for path in gate_record.task_logs(lane).values():
            for name, lines in hold.parse_log(hold._read(path))[0]:
                tid = name.split(":", 1)[0].strip()
                if ":" in name and re.fullmatch(r"[A-Z][A-Za-z0-9-]*-\d+", tid) and tid not in tasks:
                    tasks[tid] = Task(tid, name, path, lines, lane == root)
    repos = gate_record.commits_of(root, known)
    leave = gate_record.lane_leave([p for p in gate_record.lane_scope(root)])
    reverted = {}
    for m, rows in repos.items():
        for n, row in enumerate(rows):  # newest first: a revert that was itself reverted takes nothing back
            if row[0] not in reverted:
                for sha in REVERTS.findall(row[4]):
                    full = [r[0] for r in rows[n + 1:] if r[0].startswith(sha)]
                    if not full:  # a rebase gave the reverted commit another sha: its subject names it
                        was = undoes(row[4])
                        full = [r[0] for r in rows[n + 1:] if was and r[0] not in reverted and r[4].split("\n", 1)[0] == was][:1]
                    reverted.update({s: row for s in full})
        if m == "":  # another lane's own work in the shared repo is that lane's to answer for
            repos[m] = [r if not HELD_ON.search(r[4]) or any(not leave(p) for p in r[3]) or any(tasks[t].own for t in built_in(r[4], tasks)) else r[:4] + ("",) + r[5:] for r in rows]
    return tasks, repos, reverted


def undoes(message):
    """The subject of the commit a revert takes back, read from the revert's own subject."""
    m = re.match(r'(Revert|Reapply) "(.*)"$', message.split("\n", 1)[0])
    return None if m is None else m.group(2) if m.group(1) == "Revert" else 'Revert "%s"' % m.group(2)


def built_in(message, tasks):
    """The tasks a build commit builds: the ids of its subject, else those of its whole message."""
    return [t for t in tasks if names(message.split("\n", 1)[0], t)] or [t for t in tasks if names(message, t)]


def builds(tasks, repos, reverted):
    """[(repo, index, row, question, [task ids])] of every build commit; a revert of one is none."""
    out = []
    for m, rows in repos.items():
        for n, row in enumerate(rows):
            q = HELD_ON.search(row[4])
            if q and not REVERTS.search(row[4]):
                out.append((m, n, row, q.group(1), built_in(row[4], tasks)))
    return out


def names(text, tid):
    return re.search(r"(?<![A-Za-z0-9-])%s(?![A-Za-z0-9-])" % re.escape(tid), text) is not None


def passes(task, root):
    """True when the hold gate passes every line of the task."""
    mine = [v for v in hold.judge_file(task.path, root) if v.task == "%s:%s" % (task.path, task.name)]
    return bool(mine) and all(v.state == "PASS" for v in mine)


def elsewhere(root, repos, qid, tid):
    """True when only commits of another branch carry this build and HEAD does not hold the change of any of them."""
    if gate_record.docs_repo(root) is None:  # the log's line and the build are on one branch
        return False
    found = False
    for m in repos:
        top = gate_record.git_top(os.path.realpath(os.path.join(root, m)))
        r = subprocess.run(["git", "-C", top, "log", "--all", "--not", "HEAD", "-F", "--format=%H%n%B%x00",
                            "--grep=built ahead, held on " + qid], capture_output=True, text=True, errors="replace")
        for sha, _, body in (b.strip("\n").partition("\n") for b in r.stdout.split("\0")):
            q = HELD_ON.search(body)
            if q and q.group(1) == qid and tid in built_in(body, [tid]) and not REVERTS.search(body):
                found = True
                if holds_change(top, sha):
                    return False
    return found


def holds_change(top, sha):
    """True when every file a commit changed is at HEAD as the commit left it, or its change can be taken off HEAD."""
    names_ = subprocess.run(["git", "-C", top, "diff", "--quiet", sha, "HEAD", "--"] + [
        ":(top,literal)" + n for n in subprocess.run(["git", "-C", top, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r", "-z", sha],
                                         capture_output=True, text=True, errors="surrogateescape").stdout.split("\0") if n])
    if names_.returncode == 0:
        return True
    diff = subprocess.run(["git", "-C", top, "diff-tree", "--root", "--no-commit-id", "-p", "--binary", "-r", sha], capture_output=True)
    return subprocess.run(["git", "-C", top, "apply", "--cached", "--check", "--reverse", "-"], input=diff.stdout,
                          capture_output=True).returncode == 0


def short(m, row):
    return (m.rstrip("/") + ":" if m else "") + row[0][:12]


def cmd_list(root):
    tasks, repos, reverted = read(root)
    built = builds(tasks, repos, reverted)
    held, notes = {}, []
    for m, _n, row, qid, ids in built:
        if row[0] in reverted:
            continue
        for tid in ids or [None]:
            t = tasks.get(tid)
            live = [a for a in t.lines if a and a["qid"] == qid and not a["undone"]] if t else []
            if t and t.done and live and passes(t, root):
                continue
            why = ("option %s" % live[0]["option"] if live else "no task log answers for it" if not t else
                   "its log says undone, no revert is on the branch" if any(a and a["qid"] == qid for a in t.lines) else
                   "its log has no `Built ahead` line for it")
            held.setdefault((tid or "commit " + short(m, row), qid, why), []).append(short(m, row))
    seen = {(tid, q) for _m, _n, _r, q, ids in built for tid in ids}
    for t in tasks.values():
        for a in t.lines if t.own else ():
            if a and (a["undone"] or (t.id, a["qid"]) in seen):
                if not a["undone"] and all(r[0] in reverted for _m, _n, r, q, ids in built if q == a["qid"] and t.id in ids):
                    notes.append("remark: %s is reverted on this branch, its `Built ahead` line does not say `undone`" % t.id)
            elif a and elsewhere(root, repos, a["qid"], t.id):
                notes.append("remark: %s is built ahead on another branch only" % t.id)
            elif a and not (t.done and passes(t, root)):
                held[(t.id, a["qid"], "option %s, no build commit found" % a["option"])] = []
            elif a is False:
                held[(t.id, "?", "a `Built ahead` line that does not read")] = []
    out = ["held: %s, built ahead on %s, %s%s" % (tid, q, why, ", commits " + " ".join(shas) if shas else "")
           for (tid, q, why), shas in held.items()]
    ids = list(dict.fromkeys(k[0] for k in held))
    out += notes + ["merge held by %d task(s) built ahead: %s" % (len(ids), ", ".join(ids)) if ids else "merge not held: no task built ahead"]
    return out, 1 if ids else 0


def cmd_undo(root, qid):
    tasks, repos, reverted = read(root)
    mine = [b for b in builds(tasks, repos, reverted) if b[3] == qid]
    lined = [t for t in tasks.values() if t.own and any(a and a["qid"] == qid and not a["undone"] for a in t.lines)]
    stops = ["stop: %s has a `Built ahead` line on %s and no build commit on this branch" % (t.id, qid)
             for t in lined if not any(t.id in b[4] for b in mine)]
    is_record = gate_record.feature_file(root)
    stops += ["stop: %s holds a task log or a spec beside the build: it cannot be reverted alone" % short(m, row)
              for m, _n, row, _q, _ids in mine if row[0] not in reverted and any(map(is_record, row[3]))]
    if not mine and not stops:
        return ["nothing built ahead on %s" % qid], 0
    if stops:
        return stops, 1
    out, first_day = [], min(b[2][5] for b in mine)
    for m in repos:
        shas = [b[2][0] for b in mine if b[0] == m and b[2][0] not in reverted]  # newest first, as the rows are
        if shas:
            out.append("revert: git -C %s revert --no-edit %s" % (os.path.realpath(os.path.join(root, m)), " ".join(shas)))
    until = None if out else max(reverted[b[2][0]][5] for b in mine)
    after, before, later = set(), set(), set()
    for m, rows in repos.items():
        at = [b[1] for b in mine if b[0] == m]
        if not at:
            continue
        taken = {reverted[rows[i][0]][0] for i in at if until}  # the reverts of these builds
        end = min((n for n, r in enumerate(rows) if r[0] in taken), default=-1)
        for n, row in enumerate(rows):
            into = later if n <= end else after if n < max(at) else before if n > max(at) else set()
            into |= {t for t in tasks if names(row[4], t)}
    built = {tid for b in mine for tid in b[4]} | {t.id for t in lined}
    for t in tasks.values():
        since = t.day is None or t.day > first_day or t.day == first_day and t.id not in before
        still = until is None or t.day is None or t.day < until or t.day == until and t.id not in later
        if t.done and t.id not in built and (t.own or t.id in after) and (t.id in after or since and still):
            out.append("recheck: %s (its tests and /said:accept %s)" % (t.id, t.id))
    return out, 0


def main(argv):
    opts = dict(zip(argv[1::2], argv[2::2]))
    want = {"list": {"--root"}, "undo": {"--root", "--question"}}.get(argv[0] if argv else "")
    if want is None or set(opts) != want or len(argv) != 1 + 2 * len(want):
        print("error: usage: built_ahead.py list --root <lane-root> | undo --root <lane-root> --question <id>")
        return 2
    root = os.path.realpath(os.path.abspath(opts["--root"]))
    try:
        if not gate_record.task_logs(root):
            raise gate_record.Error("the lane at %s has no task log (SAID.task-log:)" % root)
        if gate_record.git_sha(root) is None:
            raise gate_record.Error("the lane at %s has no commit to read" % root)
        lines, code = cmd_list(root) if argv[0] == "list" else cmd_undo(root, opts["--question"])
    except (gate_record.Error, hold.ConfigError, OSError) as e:
        print("error: %s" % e)
        return 2
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
