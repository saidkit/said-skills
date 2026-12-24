#!/usr/bin/env python3
"""Tell an old red test from a new one: the gate record of this feature against a run from before it.

  old_red.py --root <lane-root> --record <gate record> --baseline <gate record of the run before the feature>

Both files are written by the gate recompute (`board/gate_recompute.sh` with SAID_GATE_OUT). A FAIL row of the record is
old when the same unit has a FAIL row in the baseline and every id the row names stands in that row. An old row is rewritten in the record as `EXPECTED <ids>`, the word every reader of the record takes for a known red.
Everything else stays red: a unit the baseline does not hold or skipped, one id more than before, an id the baseline
holds as EXPECTED (its declaration ran out or was taken away since), a FAIL row that cannot be read, a row naming no test
(`no-fail-id`, `no-result`, `not-run`, `timeout-<n>s`, `unit:<error>`) and the lane command. A slice of a unit is
compared with the row of the whole unit when the baseline ran it whole.
Prints `old red: <unit> <ids>` or `new red: <unit> <ids not in the baseline>` a FAIL row, then
`old_red: <n> old, <m> new`. Exit 0 no new red, 1 a new red, 2 an error (`error: <why>`, nothing written).
"""
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "board"))
import gate_record  # noqa: E402  the one reader and writer of the record

ROW = re.compile(r"^gate-recompute: (.+?) exit=(-?\d+) (FAIL|EXPECTED)(?: (.*))?$")
NO_TEST = re.compile(r"^(no-fail-id|no-result|not-run|timeout-\d+s|unit:.*)$")


def reds(rows):
    """{unit: the ids its FAIL row names} of a record's rows."""
    return {m.group(1): (m.group(4) or "").split() for m in map(ROW.match, rows) if m and m.group(3) == "FAIL"}


def new_ids(unit, ids, before):
    """The ids of one FAIL row the baseline does not hold; a row that names no test is new as a whole."""
    if unit == "commands" or not ids or any(NO_TEST.match(i) for i in ids):
        return ids or ["no test named"]
    known = before.get(unit, before.get(unit.split(":")[0], []))
    return [i for i in ids if i not in known]


def main(argv):
    opts = dict(zip(argv[::2], argv[1::2]))
    if len(argv) != 6 or set(opts) != {"--root", "--record", "--baseline"}:
        print("error: usage: old_red.py --root <lane-root> --record <record> --baseline <record>")
        return 2
    root, path, base = (os.path.realpath(os.path.abspath(opts[k])) for k in ("--root", "--record", "--baseline"))
    try:
        baseline, record = gate_record.load(base), gate_record.load(path)
        if baseline is None or record is None:
            raise gate_record.Error("no gate record at %s" % (base if baseline is None else path))
        if not any(r.startswith("gate-recompute: ") for r in baseline[1]):
            raise gate_record.Error("the baseline holds no gate-recompute row: %s" % base)
        before, out, old, new = reds(baseline[1]), [], 0, 0

        def mutate(store, rows, history):
            nonlocal old, new
            for r in rows:
                m = ROW.match(r)
                if not m and re.match(r"gate-recompute: .*\bFAIL\b", r):
                    new += 1
                    print("new red: a row that cannot be read: %s" % r)
                if m and m.group(3) == "FAIL":
                    unit, ids = m.group(1), (m.group(4) or "").split()
                    fresh = new_ids(unit, ids, before)
                    old, new = old + (not fresh), new + bool(fresh)
                    print("%s red: %s %s" % (("new", unit, " ".join(fresh)) if fresh else ("old", unit, " ".join(ids))))
                    if not fresh:
                        r = "gate-recompute: %s exit=%s EXPECTED %s" % (unit, m.group(2), " ".join(ids))
                out.append(r)
            return out, history

        gate_record.update(path, root, mutate, expect=record[0])
    except (gate_record.Error, OSError) as e:
        print("error: %s" % e)
        return 2
    print("old_red: %d old, %d new" % (old, new))
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
