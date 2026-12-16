"""python3 -m todo_md check <file> [--profile backlog|todo] [--section NAME]...

Prints every finding as `<file>:<line>: <error|warning> <code>: <message>`. Exit 0: no error finding (warnings may
print); 1: at least one error finding; 2: the file is not readable as UTF-8 text, or the command is wrong."""
import argparse
import os
import sys

from .reader import PROFILES, read


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m todo_md", description="Read a todo-md file and print its findings.")
    sub = parser.add_subparsers(dest="command")
    check = sub.add_parser("check", help="print the findings of one file")
    check.add_argument("file")
    check.add_argument("--profile", choices=PROFILES, help="default: backlog when the file name holds `backlog`, else todo")
    check.add_argument("--section", action="append", default=[], help="a section name a backlog may use (repeatable)")
    args = parser.parse_args(argv)
    if args.command != "check":
        parser.print_usage(sys.stderr)
        return 2
    try:
        with open(args.file, encoding="utf-8-sig") as fh:
            text = fh.read()
    except (OSError, UnicodeDecodeError) as e:
        print("%s: not readable: %s" % (args.file, e), file=sys.stderr)
        return 2
    profile = args.profile or ("backlog" if "backlog" in os.path.basename(args.file) else "todo")
    base = os.path.dirname(os.path.abspath(args.file))
    result = read(text, profile, sections=args.section, exists=lambda target: os.path.exists(os.path.join(base, target)))
    for f in result["findings"]:
        level = "warning" if f["severity"] == "warn" else "error"
        print("%s:%d: %s %s: %s" % (args.file, f["line"], level, f["code"], f["message"]))
    return 1 if any(f["severity"] != "warn" for f in result["findings"]) else 0


if __name__ == "__main__":
    sys.exit(main())
