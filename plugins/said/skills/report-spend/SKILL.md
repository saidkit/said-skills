---
name: report-spend
description: "The said:report-spend skill."
---

# Report spend: where a feature's time and money went

## Contract

- It changes nothing but the span file and the page: no commit, no other edit.

## Invocation

`/said:report-spend <feature-id>`, at any time, during the build or after it.

## Steps

1. Run `python3 ${CLAUDE_SKILL_DIR}/spans.py <feature-id> --root <lane-root> --page`, where `<lane-root>` holds the `CLAUDE.md` with the feature's `## Lane` block. It takes in what the logs hold by now; an unfinished task is marked so.
2. A page was made only if it prints `report: <path>.html: ...`. Without that line, answer with what it printed and no more.
3. Else link the page and tell in a few lines where the time and the money went and what was done twice, each with its figure. Take the figures from the script's output and the page; repeat what it says it could not read, never as zero.
