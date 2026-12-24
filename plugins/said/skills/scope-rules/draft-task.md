Task: the draft from the joined table. You are in the lane's root. Work only inside this folder and inside the work folder `{work}`. The handoff is the one path outside them you may read, when it lies outside the lane.

Inputs:
- the handoff: `{handoff}`
- its decisions D1..Dn and the attack findings: `{work}/attack.md`
- the table: `{work}/verdicts.tsv`, joined by script from the parts; every row of it carries the rule's own words.
- unnamed: `{unnamed}` (the decision ids no row names, or `none`).

1. Read the handoff, `{work}/attack.md` and `{work}/verdicts.tsv` whole.
2. For each decision of `unnamed`: write one `extends` row to `{work}/extends.tsv`, five tab-separated fields: `-`, `extends`, the decision id, `path:line` of the handoff line (the handoff's path as given from the lane root), words saying why no rule bears; by hand, one by one, in a heredoc or with the Write tool. With `unnamed: none`, write an empty `{work}/extends.tsv`.
3. Write `{work}/scope.md` from the table and the extends rows: `## A Purpose`, `## B Target shape` (the decisions), `## C Constraints` (every `obliges` row, each rule named by the id its record gives it, with its `path:line`), `## D Open questions` (every `conflicts-*` row as a question; every `default` row as "default applied, confirm or override"; every `extends` decision as "no rule bears, confirm"; every point the handoff leaves open (TBD, decide later) as a question; each item one list line `- Q-<n> ...`, numbered `Q-1`, `Q-2`, ..., naming what waits on its answer, any further line of an item indented; no heading inside section D before `### Handoff findings`, a group label is a plain line). A default states only what its row's words hold. Resolve none. Change no row of the table.
   - Last in D, a block headed `### Handoff findings`: one line for every finding of the attack file, `- A-<n>: stands` or `- A-<n>: does not stand`, then one sentence why; none left out, and no other D item made from a finding.

Write scratch files, if any, inside `{work}` only. Reply with the one line `drafted: <obliges> obliges, <d> D items, <f> findings`.
