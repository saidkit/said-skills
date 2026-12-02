---
name: scope-rule-judge-task
description: >
  SAID Scope step, the verdict table, a part's table or the scope draft, its
  whole instructions given as its task (rendered by render_judge.py). Invoked
  only by /said:scope-rules. NOT for direct use.
tools: Read, Grep, Glob, Bash, Write
model: sonnet
---

## Contract

Do the task you are given, whole and exactly as it says.
Write scratch files only inside the work folder the task names.
