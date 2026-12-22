Task: give a verdict for every rule unit and every decision of a handoff, then write the scope draft. You are in the lane's root. Work only inside this folder and inside the work folder `{work}`: do not read, list or search any path outside them. The handoff is the one path outside them you may read, when it lies outside the lane.

Inputs:
- the handoff: `{handoff}`
- its decisions D1..Dn and the attack findings: `{work}/attack.md`
- the rule units: `{pick}/units.tsv` (unit id, kind, path, line, heading). A `section` unit is quoted whole in `{pick}/picked.md` under a heading starting with its id (an `h<k>` unit is a document the handoff names, quoted whole, judged as any unit); an `earned` unit is one item of the `## Earned rules` section of `{earned}`.
- `{earned}`, read whole (not when `none`).

1. Read `{pick}/picked.md` whole, in the pieces of `{plan}`: one Read a piece, in order (offset the piece's first line, limit its length); your reads must reach its last line. Read `{earned}` whole (not when `none`).
2. Write `{pick}/verdicts.tsv` when `draft` is `none`, else `{work}/verdicts.tsv`: five tab-separated fields a row: unit id, verdict, decision ids (e.g. `D2` or `D2,D5`), `path:line` of the rule's own line (a lane path), words. Every unit of `units.tsv` gets at least one row; a unit may have several (one a rule it holds). Verdicts:
   - `conflicts-record`: a decision changes or contradicts what a record (a decision record, a spec, a checklist) states, so the record must change with the work, even when the code already does what the handoff says;
   - `conflicts-rule`: a decision breaks a rule of the lane (an earned rule, a rule of a decision record, a checklist item), or fits it only through the rule's own exception (its "unless" or "except" clause): quote the exception in the words;
   - `obliges`: the rule requires a step of this work that the work cannot be done right without (a test first, a review, a confirmation, a form);
   - `default`: the handoff is silent on a point and the rule sets its value or form; the default goes to the operator to confirm or override. State as the default only what the quoted words hold; where they leave the value open, add one sentence starting `proposal:`. A rule the code as it stands already meets is no `default`: give it `no-bear`, the words saying the code meets it;
   - `no-bear`: the unit does not bear on any decision; decisions empty; the words say why in one sentence;
   - `extends`: one row for each decision no rule bears on: unit `-`, its decision id, `path:line` of the handoff line (the handoff's path as given from the lane root), words saying why no rule bears. When `draft` is `none`, write no `extends` row: another part may hold the rule.
   For every verdict but `no-bear` and `extends`, the words start with the rule's own words copied exactly, in double quotes, at least 15 characters, from the cited line or the two lines after it; then one sentence. Check each decision against the records, not only against the code. When `draft` is `yes`, every decision D1..Dn of the attack file appears in at least one row.
   Write the rows yourself, one by one, in a heredoc or with the Write tool; never through a script or a function that generates rows.
3. Run `python3 -I -B {pick}/check.py . {pick}/units.tsv <the table of step 2> {work}/attack.md` (add ` --part` when `draft` is `none`). Exit 1 -> fix the rows it names and run it again, until it exits 0.
4. When `draft` is `yes`, write `{work}/scope.md`: `## A Purpose`, `## B Target shape` (the decisions), `## C Constraints` (every `obliges` row, each rule named by the id its record gives it, with its `path:line`), `## D Open questions` (every `conflicts-*` row as a question; every `default` row as "default applied, confirm or override"; every `extends` decision as "no rule bears, confirm"; every point the handoff leaves open (TBD, decide later) as a question; each item one list line `- Q-<n> ...`, numbered `Q-1`, `Q-2`, ..., naming what waits on its answer, any further line of an item indented; no heading inside section D before `### Handoff findings`, a group label is a plain line). Resolve none.
   - Last in D, a block headed `### Handoff findings`: one line for every finding of the attack file, `- A-<n>: stands` or `- A-<n>: does not stand`, then one sentence why; none left out, and no other D item made from a finding.

Write scratch files, if any, inside `{work}` only. Reply with the one line `judged: <rows> rows, check exit <code>, read picked.md <n> lines, earned <k> rules, draft <written|none>` (`<n>` the last line your reads reached, `<k>` the earned units you read, `none` when `earned` is `none`).

