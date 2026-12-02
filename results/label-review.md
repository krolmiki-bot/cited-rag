# Label review

Manual text-grounding review by Codex following the label-checker instructions,
not a separate Claude agent run or legal expert review.

Reviewed all 86 cases (40 test, 46 dev): 58 positive questions with 59 expected
citations, 17 out-of-scope, 7 inactive and 4 false-premise cases.
All positive citations exist and identify relevant text; three question-wording
ambiguities are flagged for owner review, not automatic relabeling.

| Case | Expected citation | Concern |
|---|---|---|
| q34 | Ustawa o własności lokali, art. 3, ust. 2 | The rule covers land and building parts not exclusively used by individual owners; the roof is not named explicitly. The question needs that qualification. |
| q35 | Ustawa o własności lokali, art. 4, ust. 2 | The passage concerns successive legal separation of units, whereas the question says sale contracts generally. It supports the intended narrow reading, not every subsequent sale. |
| q46 | Ustawa o własności lokali, art. 21, ust. 2 | The passage requires at least two board members to make declarations of will; the question specifically asks about signing together, which is narrower than the text. |

The other positive cases have direct textual support, sometimes subject to
conditions in the cited provision. For q50, q53, q56 and q59 the cited
contradictory provisions support the false-premise labels. For q51, q54,
q57, q60, q74, q75 and q76 the relevant provisions are inactive in the
snapshot (q76 is inside the omitted range). The 17 remaining negative
questions are outside the subject matter of the three bundled acts.
Absence of a supporting passage is assessed only within this corpus, not
across Polish law. No labels, thresholds or questions were changed.

## Second pass: label-checker agent in Claude Code (2026-12-02)

Run as a Claude Code subagent with the instructions in
`.claude/agents/label-checker.md`, without access to the first pass above.
Reviewed 86 cases (58 with expected citations, 28 with empty labels);
flagged 2. No labels were changed.

| Case | Split | Expected citation | Concern |
|---|---|---|---|
| q78 | dev | Ustawa o spółdzielniach mieszkaniowych, art. 18, ust. 4 | The question does not say which right is built; art. 10 ust. 3 gives a different period (6 months, cooperative tenant right) than art. 18 ust. 4 (3 months). Reword the question or add the second citation. |
| q24 | test | Prawo spółdzielcze, art. 18, § 2 | Correct but incomplete: the cited paragraph defers to art. 8[1] ust. 1 of the housing act, which answers the question more directly. A retriever returning only that provision would be scored as a miss. Currently scored as a hit. |

The two passes flagged different cases (q34, q35, q46 vs. q78, q24): label
review by a model is a screening aid, not ground truth. The test split stays
frozen; any relabeling is an owner decision recorded with a new test hash.
