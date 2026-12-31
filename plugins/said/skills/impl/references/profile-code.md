# impl profile: code
PROFILE-HEADER, code, 5 slots

## gate
Resolution chain, first match wins: **Primary** the `## Lane` `SAID.commands:` umbrella target (`pre-commit`, `qa`, `check`, `all`), **Secondary** a `Makefile` (prefer `make pre-commit`, else `make qa` / `check` / `all`), **Tertiary** a `package.json` (scripts `pre-commit` / `qa` / `check` / `validate`, invoked per lockfile), **Quaternary** ask the operator once ("full quality-gate command + per-step typecheck + per-step test?"), cache for the session, never persist.
Bind `<typecheck>` to the fast per-rule verifier, `<tests>` to the test command, `<lint>` to the linter, `<quality-gates-umbrella>` to the full chain.
An answer of *none* leaves a placeholder unbound: it is not a gate to invent, and no unbound placeholder blocks a close.

## carve-out
Structural (declarative-test / no-test): pure folder moves, import retargeting, and edits to documentation that is **not the lane's deliverable** (a README, a comment).
New behaviour never qualifies.

## tag
Tag every changed callsite, **source code only**, in one of three forms; a line of the project's own rules goes before them:
- `// <task-id>`: the task builds one requirement or none, or the line serves no single one.
- `// <task-id> <requirement-id>`: it builds several, and this line serves that one; the id in full.
- `// <task-id> -- <cause>`: a technical cause that no requirement names and the code does not show, at most ten words.

A longer reason goes into the task or a decision record. Tags written before stay as they are.

## parity
`SAID.surface: web` -> at Phase C walk the migrated URL side-by-side with the reference URL, enumerate every visible difference, and close the parity bullet only on an empty diff; a non-empty diff returns to Phase B.
Any other surface -> no parity walk; the lane's declared Checkers carry the contract check, and the parity bullet is `[N/A — non-visual surface]`.

## code-review
On: Phase C spawns the generic read-only code-review over the task's diff. Its prompt carries the forms of `tag` and the project's own line on comments, if any; where there is such a line, a new tag that breaks it is a soft finding, else one in none of the forms.
`SAID.code-review: off` overrides — log `code-review SKIPPED — lane declares SAID.code-review: off`.
