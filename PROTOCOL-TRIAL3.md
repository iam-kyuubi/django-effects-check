# Trial 3: is running worth it for checking claims?

Fixed before any agent of this trial ran.

**Question.** A reading review produces claims. Does running the code decide them differently from a second careful reading?

**Claims.** All 29 findings of the reading arm of trial 2, unedited.

**Two checkers per case**, fresh agents, same model, same task and claims:

- **Re-reading:** reads the code; runs nothing.
- **Running:** the tool, at most three rounds of `check`.

Each gives every claim one verdict: `true`, `false`, `partly` or `undecided`, with one line of evidence. The running checker says for each whether
the verdict rests on something it ran.

**Count.** A *disagreement* is a claim where one says `false` or `partly` and the other `true`, or where one decides and the other cannot. I check
every disagreement in which the running verdict rests on execution, against the probe's recorded output and the code, and say who is right.

**Bar.** Running is worth keeping as a checker if in at least **4 of the 29 claims** (about one in seven) it rests on execution, the re-reading
checker said otherwise or could not decide, and my review agrees with running. Fewer: it is not.

**Limits.** Claims from one model on five changes. The reviewer of disagreements built the tool.
