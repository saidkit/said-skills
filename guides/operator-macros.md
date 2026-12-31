# Operator macros

The words `said!!` and `flow!!` need no macro: type `said!! <directive>` or `<directive> as said!!`, and the skill `said:said` runs the whole chain; `flow!!` does the same with `said:flow` for a feature that spans several lanes. Each skill says itself when it goes on without you, and prints a `goal:` line every turn, which is the completion condition of a plain `/goal`.

**If you pasted the blocks `said!!` and `flow!!` from an earlier release, delete them** from your `CLAUDE.md`: they are loaded at every turn and add nothing.

One macro is left, `task-comments!!`, in **[`guides/CLAUDE.md`](./CLAUDE.md)**: it trims the comments in code that point to a task, by hand. `said:impl` keeps the same rule by itself while it builds.

## Install

Paste the contents of **[`guides/CLAUDE.md`](./CLAUDE.md)** into **`~/.claude/CLAUDE.md`** (every project) or a project's **`./CLAUDE.md`** (that project only).

## Notes

- **The autonomy words come from MagicKit:** `run!!` and `proceed!!` live in the [MagicKit macro block](https://github.com/saidkit/magic-skills/blob/main/guides/operator-macros.md).
- **`!!` marks a word meant for the agent,** not the English word. One form each: no bare word, no single `!`.
- **A `goal: stop -- CONTEXT-CHECKPOINT` is a planned stop,** not a failure: `/clear`, then the same directive again; the skill resumes from the files.
