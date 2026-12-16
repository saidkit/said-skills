#!/usr/bin/env python3
"""Write one reviewer row into the feature's gate record.

  gate_record_row.py --root <lane-root> --out <record> --file <path> --open-p1 <n> --reviewer <id>
                     [--base <rev> [--task-base <rev>]]
  gate_record_row.py --kind feature-review --root <lane-root> --out <record> --workdir <dir> --feature <id>
                     [--decisions <file>...] [--sources <file>...]
                     [--past-cap-session <id> --past-cap-words '<the principal's words>']

The row is `skill-doctor: <file> open-P1=<n> reviewer=<id>`, with ` base=<sha>` after it when --base names the
commit the review read the change from (written as its full sha), one per file: a second call for the same file
replaces it. With --task-base (it needs --base) the row is refused (exit 1) when <file> is not a file the task owes
a row for (doctor_owed.py: the skill text the diff <task base>..HEAD adds or changes) or when the base is after the
task base, neither the task base nor an ancestor of it. <file> is written relative to the lane root, an absolute spelling inside it included; a path outside the
lane is an error. The record is written through gate_record.py: its first line is the store identity of the physical
lane root; a record written at another store keeps its round and matrix lines and drops its rows, so no
`gate-recompute:` row is ever typed here and a stale one is never carried to a new store. The feature-review form
runs the validator itself (said_status.feature_review_output, the code behind `said_status.py --feature-review`) on
<workdir>/review-feature-<id>.md (on a doc lane review-doc-editorial-<id>.md) and writes only the `feature-review: ` rows it produced, replacing every earlier
feature-review row of the record; it takes no rows from a file or stdin, so a row is never typed. With --decisions
(the decision records the reviewer was briefed with), each decision id of those records needs a row in Covers or
Uncovered decisions: the `Q-<n>` ids of a `scope.md` section D, the `DL-`/`CL-` first words of any other file (a
ledger), fenced lines skipped; a missing one is owed, a named file that is not there or cannot be read an error. It prints the rows
it wrote. Exit 0 written, 1 refused (the validator's owed lines are printed, nothing written), 2 missing arguments or
a record, lane or validator error (`error: <why>`, nothing written). --sources (the lane-relative files the read was
briefed with, given by review_feature.py) sets the store's sources part. --past-cap-session and --past-cap-words
(together, feature-review only) write `fr-past-cap: <session> | <date> | <words>` beside the rows, the date today:
the principal's words that let this read through past the cap. The words are checked as `gate_record.py close` checks
them; words that did not come in from outside the agent in that session are refused (exit 1, nothing written). The row goes with the
feature-review rows: a new filing replaces it.
"""
import argparse, os, re, subprocess, sys

class Parser(argparse.ArgumentParser):
    def error(self, message):
        print("error: %s" % message)  # the line the skills promise on stdout, exit 2
        sys.exit(2)


ap = Parser()
ap.add_argument("--kind", choices=("skill-doctor", "feature-review"), default="skill-doctor")
ap.add_argument("--workdir")
ap.add_argument("--feature")
ap.add_argument("--rows-from")
ap.add_argument("--decisions", nargs="+")
ap.add_argument("--sources", nargs="+")
ap.add_argument("--base")
ap.add_argument("--task-base")
ap.add_argument("--past-cap-session")
ap.add_argument("--past-cap-words")
for a in ("root", "out", "file", "open-p1", "reviewer"):
    ap.add_argument("--" + a, required=False)
a = ap.parse_args()
fr = a.kind == "feature-review"
if not fr and (a.decisions or a.sources):
    ap.error("--decisions and --sources are taken by --kind feature-review only")
if fr and (a.base or a.task_base):
    ap.error("--base and --task-base are taken by --kind skill-doctor only")
if a.task_base and not a.base:
    ap.error("--task-base needs --base")
if (a.past_cap_session is None) != (a.past_cap_words is None):
    ap.error("--past-cap-session and --past-cap-words go together")
if not fr and a.past_cap_session is not None:
    ap.error("--past-cap-session and --past-cap-words are taken by --kind feature-review only")
if fr and a.rows_from is not None:
    ap.error("--rows-from is not taken by --kind feature-review: the rows come from the validator")
for name in (("root", "out", "workdir", "feature") if fr else ("root", "out", "file", "open_p1", "reviewer")):
    if not getattr(a, name):
        ap.error("--%s is required" % name.replace("_", "-"))
new_rows = []
if fr:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.dont_write_bytecode = True
    import gate_record as _gr  # noqa: E402
    try:
        seen_at = _gr.identity(os.path.realpath(os.path.abspath(a.root)), a.out)  # the store the rows are validated at
    except (_gr.Error, OSError) as e:
        print("error: %s" % e)
        sys.exit(2)
    import said_status as _ss  # noqa: E402
    rc, lines = _ss.feature_review_output(a.root, a.workdir, a.feature, a.decisions or ())
    if rc == 2:
        print(lines[0])
        sys.exit(2)
    if rc == 1:
        print("\n".join(lines))
        sys.exit(1)
    why = _gr.feature_review_problem(lines, _gr.fr_doc_lane(os.path.realpath(os.path.abspath(a.root))))
    if why:
        print("feature review owed: the validator output is not a feature-review record (%s)" % why)
        sys.exit(1)
    new_rows = lines
    past_cap = []
    if a.past_cap_session is not None:  # the principal's words, checked before anything is written
        bad = _gr.operator_words(os.path.realpath(os.path.abspath(a.root)), a.past_cap_words, a.past_cap_session)
        if bad:
            print("refused: %s: %s" % bad)
            sys.exit(1)
        import datetime
        past_cap = ["%s%s | %s | %s" % (_gr.PAST_CAP, a.past_cap_session, datetime.date.today().isoformat(),
                                        a.past_cap_words.strip())]
elif not re.fullmatch(r"[0-9]+", a.open_p1):
    print("refused: --open-p1 is a count")
    sys.exit(1)
for name, val in (() if fr else (("file", a.file), ("reviewer", a.reviewer))):
    if not val or not val.isascii() or re.search(r"\s", val) or any(ord(c) < 32 or ord(c) == 127 for c in val):
        print("refused: --%s is one ASCII token without whitespace" % name)
        sys.exit(1)
if not fr:  # the row names the file lane-relative, whatever spelling was given; a path outside the lane is refused
    f = os.path.normpath(a.file)
    if os.path.isabs(f):
        tops = (os.path.realpath(os.path.abspath(a.root)), os.path.normpath(os.path.abspath(a.root)))
        top = next((t for t in tops if f.startswith(t.rstrip(os.sep) + os.sep)), None)
        f = os.path.relpath(f, top) if top else ".."
    if f in (".", "..") or f.startswith(".." + os.sep):
        print("error: --file %s is outside the lane root" % a.file)
        sys.exit(2)
    a.file = f
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import gate_record  # noqa: E402  the one reader and writer of the record

if a.base:  # the review's base, and with --task-base the owed set and the base order
    import doctor_owed  # noqa: E402
    phys = os.path.realpath(os.path.abspath(a.root))
    try:
        a.base = doctor_owed.resolve(phys, a.base)
        if a.task_base:
            tb = doctor_owed.resolve(phys, a.task_base)
            head = doctor_owed.resolve(phys, "HEAD")
            if a.file not in doctor_owed.owed_files(phys, tb, head):
                print("refused: --file %s is not skill text the task's diff %s..%s changes" % (a.file, tb[:12], head[:12]))
                sys.exit(1)
            if doctor_owed.is_after(phys, a.base, tb):
                print("refused: --base %s is after the task base %s" % (a.base[:12], tb[:12]))
                sys.exit(1)
    except doctor_owed.Error as e:
        print("error: %s" % e)
        sys.exit(2)

mine = "skill-doctor: %s " % a.file if not fr else ""
klass = gate_record.fr_class_rows(new_rows) if fr else []
seen_class = 0
build = gate_record.fr_build_rows(new_rows) if fr else []
seen_build = 0


def mutate(store, rows, history):
    if fr:
        global seen_class
        held = [l for l in rows if l.startswith("feature-review: ")]
        kept = [l for l in rows if not l.startswith(("feature-review: ", "fr-closed: ", gate_record.PAST_CAP, "record-fail: "))]
        if klass:  # the same rows again are a retried write, not a new read
            seen_class = gate_record.record_fails(rows) + (held != new_rows)
            kept.append("record-fail: %d" % seen_class)
        elif not any(l.startswith("feature-review: verdict | PASS") for l in new_rows) and gate_record.record_fails(rows):
            kept.append("record-fail: %d" % gate_record.record_fails(rows))
        global seen_build
        prior = gate_record.build_fails(history)
        history = [l for l in history if not l.startswith("build-fail: ")]
        if build:  # a filed read with a build FAIL row; the same rows again are a retried write
            seen_build = prior + (held != new_rows)
        elif any(l.startswith("feature-review: verdict | PASS") for l in new_rows):
            seen_build = 0
        else:
            seen_build = prior
        if seen_build:
            history = ["build-fail: %d" % seen_build] + history
        target = subprocess.run(["git", "-C", os.path.realpath(os.path.abspath(a.root)), "rev-parse", "HEAD"],
                                capture_output=True, text=True).stdout.strip()  # the reply's target-sha, checked = HEAD
        name = "review-%s-%s.md" % ("doc-editorial" if gate_record.fr_doc_lane(os.path.realpath(os.path.abspath(a.root)))
                                    else "feature", a.feature)  # the verdict file the validator read
        filed = gate_record.file_digest(os.path.join(a.workdir, name))
        said = "FAIL" if any(l.startswith("feature-review: verdict | FAIL") for l in new_rows) else "PASS"
        docs = gate_record.docs_repo(os.path.realpath(os.path.abspath(a.root)))
        docs_at = subprocess.run(["git", "-C", docs, "rev-parse", "HEAD"], capture_output=True,
                                 text=True).stdout.strip() if docs else ""  # the docs commit the read saw
        history = [l for l in history if not l.startswith("fr-target: ")] + (
            ["fr-target: %s %s %s%s" % (target, filed, said, " " + docs_at if docs_at else "")]
            if target and filed else [])  # the verdict outlives its rows
        return kept + new_rows + past_cap, history
    rows = [l for l in rows if not l.startswith(mine)]
    tail = " base=%s" % a.base if a.base else ""
    return rows + ["skill-doctor: %s open-P1=%s reviewer=%s%s" % (a.file, a.open_p1, a.reviewer, tail)], history


try:
    gate_record.update(a.out, os.path.realpath(os.path.abspath(a.root)), mutate, expect=seen_at if fr else None,
                       sources=a.sources if fr else None)
except gate_record.Moved as e:
    print("feature review owed: %s" % e)
    sys.exit(1)
except (gate_record.Error, OSError) as e:
    print("error: %s" % e)
    sys.exit(2)
if fr:
    print("\n".join(new_rows))
    if build:
        print("build-FAIL reads on this feature: %d" % seen_build)
    if klass:
        held = " -- OPERATOR-QUESTION-HELD" if seen_class >= 2 and gate_record.fr_record_only(new_rows) else ""
        print("record-class: %d row(s) (%s), FAIL reads on this store: %d%s" % (len(klass), ", ".join(klass), seen_class, held))
