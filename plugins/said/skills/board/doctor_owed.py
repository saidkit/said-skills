#!/usr/bin/env python3
"""The skill-doctor rows a feature owes, derived from its diff, never from a hand list.

  doctor_owed.py --root <lane-root> --record <record> --base <base> [--reviewer <plugin>]

The owed files are the files the diff `<base>..<the record's store>` adds or changes (a deleted file owes
nothing) that are skill text: under the lane's `SAID.mounts:` (the lane root when `none` or absent) with a text
extension (.md, .json, .txt, .tsv, .yaml, .yml; a script owes no row), plus the lane root's `CHANGELOG.md`. A file
is covered by a `skill-doctor: <file> open-P1=0 reviewer=<id> base=<sha>` row of the record whose base is that
base or an ancestor of it, so the review read the whole change. No record yet: every owed file reads `no row`. Each owed file not covered prints
`skill-doctor owed: <file> (<why>)`: no row, an open P1, a row with no base, or a row whose base is after
it. A row belongs to its file: it holds while the file at HEAD has the bytes the row's `file=<sha1>` names, whatever
else moved; a row that names none holds at the record's own store only. An uncommitted change of the feature's own
files adds `gate owed: ... commit the change`: the diff reads commits only. An uncommitted file that is not the feature's
alone (gate_record.whose()) is named on a `WARN: left out:` line and owes nothing. The last line is `skill-doctor: current, <n> file(s) covered` or `skill-doctor: <k> of <n> file(s) owed`.
--reviewer names the plugin that brings the review. When Claude Code's list of installed plugins can be read and does
not hold it, a review nobody could make is a remark: such a file prints `WARN: skill text not reviewed: <file> (<why>)`
and owes nothing, and the last line is `skill-doctor: not reviewed, <k> of <n> file(s)`. An open P1 on record and an
uncommitted change still owe. A list that is absent or cannot be read changes nothing.
Exit 0 nothing owed, 1 something owed, 2 a usage, record, lane or git error (`error: <why>`).
"""
import hashlib
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate_record  # noqa: E402  the one reader of the record and the lane block

TEXT = (".md", ".json", ".txt", ".tsv", ".yaml", ".yml")  # a reference a skill reads; a script is run, not read


class Error(Exception):
    pass


def git(root, *args):
    r = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def resolve(root, rev):
    """The full commit sha of rev in the lane's repository."""
    rc, out = git(root, "rev-parse", "--verify", "--quiet", rev + "^{commit}")
    if rc != 0 or not re.fullmatch(r"[0-9a-f]{40}", out):
        raise Error("%s is not a commit of the lane" % rev)
    return out


def in_mounts(root, f):
    """True for a lane-relative path under the lane's `SAID.mounts:`, the lane root when `none` or absent."""
    mounts = [m.strip("`'\"").strip("/") for m in gate_record.mount_list(gate_record.lane_key(root, "mounts"))] or [""]
    return any(m in ("", ".") or f.startswith(m + "/") for m in mounts)


def owed_files(root, base, tip):
    """The skill-text files the diff base..tip adds or changes, lane-relative, sorted."""
    rc, out = git(root, "diff", "--name-only", "--diff-filter=d", "-M", base, tip)
    if rc != 0:
        raise Error("git diff %s..%s failed" % (base[:12], tip[:12]))
    owed = []
    for f in out.split("\n"):
        if not f:
            continue
        if f == "CHANGELOG.md" or (in_mounts(root, f) and f.lower().endswith(TEXT)):
            owed.append(f)
    return sorted(set(owed))


def is_after(root, row_base, task_base):
    """True when row_base is neither the task base nor an ancestor of it."""
    if row_base == task_base:
        return False
    rc, _ = git(root, "merge-base", "--is-ancestor", row_base, task_base)
    return rc != 0


def digest_at(root, rev, path):
    """The sha1 of a file's bytes at rev, None when it is not there."""
    r = subprocess.run(["git", "-C", root, "show", "%s:./%s" % (rev, path)], capture_output=True)
    return hashlib.sha1(r.stdout).hexdigest() if r.returncode == 0 else None


def rows_by_file(rows):
    """{file: (open_p1, reviewer, base or None, file digest or None)} of the record's skill-doctor rows; a malformed row
    is skipped."""
    out = {}
    for ln in rows:
        if ln.startswith("skill-doctor: "):
            m = gate_record.SD_ROW.fullmatch(ln)
            if m:
                out[m.group(1)] = (int(m.group(2)), m.group(3), m.group(4), m.group(5))
    return out


def not_installed(plugin):
    """True only when the list of installed plugins reads well and names no such plugin."""
    home = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    try:
        with open(os.path.join(home, "plugins", "installed_plugins.json"), encoding="utf-8") as fh:
            have = json.load(fh)["plugins"]
    except (OSError, ValueError, KeyError, TypeError):
        return False
    return isinstance(have, dict) and not any(k.split("@")[0] == plugin for k in have)


def owed(root, record, base, reviewer=None):
    """(lines, owed count): the remarks, the owed lines, the gate-owed line and the last line."""
    root = os.path.realpath(os.path.abspath(root))
    rec = gate_record.load(record)
    if rec is None:  # the first read of a feature comes before any gate run
        rec = (gate_record.identity(root, record), [], [])
    store, rows, _ = rec
    m = re.fullmatch(r"(?:git ([0-9a-f]{40})|tree [0-9a-f]{64})( dirty [0-9a-f]{64})?", store or "")
    if not m:
        raise Error("the record's store %r is not a git store" % store)
    tip, task_base = m.group(1) or resolve(root, "HEAD"), resolve(root, base)  # a tree store names no commit
    files = owed_files(root, task_base, tip)
    have = rows_by_file(rows)
    lane = gate_record.identity(root, record)
    no_reader = bool(reviewer) and not_installed(reviewer)
    out, remarks = [], []
    for f in files:
        if f not in have:
            why = "no row"
        elif have[f][0] != 0:
            why = "open-P1=%d" % have[f][0]
        elif have[f][2] is None:
            why = "row has no base"
        elif is_after(root, have[f][2], task_base):
            why = "row base %s is after the task base %s" % (have[f][2][:12], task_base[:12])
        elif have[f][3] is None and store != lane:
            why = "the row is of another store and names no file digest"
        elif have[f][3] is not None and have[f][3] != digest_at(root, tip, f):
            why = "the file changed after its review"
        else:
            continue
        if no_reader and not (f in have and have[f][0]):
            remarks.append("WARN: skill text not reviewed: %s (%s)" % (f, why))
            continue
        out.append("skill-doctor owed: %s (%s)" % (f, why))
    n = len(out)
    fid, left = gate_record.record_feature(record), None
    dirty = " dirty " in lane or any(gate_record.file_digest(os.path.join(root, f)) != digest_at(root, tip, f) for f in files)
    if fid and dirty:
        work = os.path.dirname(os.path.abspath(record))
        dirty = any(f in files or in_mounts(root, f) for f in gate_record.own_dirty(root, work, fid, files, (task_base,)))
        left = gate_record.left_out(root, work, fid, files, (task_base,))
    if dirty:
        out.append("gate owed: the feature's own files have an uncommitted change: commit the change")
    held = not n and not dirty
    if held and remarks:
        out.append("skill-doctor: not reviewed, %d of %d file(s)" % (len(remarks), len(files)))
    else:
        out.append("skill-doctor: current, %d file(s) covered" % len(files) if held
                   else "skill-doctor: %d of %d file(s) owed" % (n, len(files)))
    return (["WARN: " + left] if left else []) + remarks + out, 0 if held else max(n, 1)


def main(argv):
    args = {}
    it = iter(argv)
    for a in it:
        if a not in ("--root", "--record", "--base", "--reviewer"):
            print("error: unknown argument %s" % a)
            return 2
        args[a] = next(it, None)
        if not args[a]:
            print("error: %s takes a value" % a)
            return 2
    for k in ("--root", "--record", "--base"):
        if not args.get(k):
            print("error: %s is required" % k)
            return 2
    try:
        lines, n = owed(args["--root"], args["--record"], args["--base"], args.get("--reviewer"))
    except (Error, gate_record.Error, OSError) as e:
        print("error: %s" % e)
        return 2
    print("\n".join(lines))
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
