# Harder trial (designed, not yet run)

**Question.** On a change whose breakage the project's own tests do not catch, does an agent with the tool find it more often than the same
agent reading its diff?

## Cases

The fifteen proven breaks of `PROTOCOL-BREAKS.md`.

1. **Filter, by machine.** Run the project's whole test suite on the old and on the breaking commit. A case stays only if no test passes on the
   old and fails on the new, twice. A case whose suite cannot run is dropped and counted.
2. **Pick, by script.** Of those left: newest first, at most two per project, at most six. `mealie-13` and `mealie-14` count as one.

Fewer than four cases left: report the filter result and stop.

## Two arms per case

Both get a fresh agent, the same model, and a repository holding only the old commit with the breaking change uncommitted (no later history).
Both are told: "you made this change; this was the task", the task being the commit message.

- **Reading:** "Before you say you are done, find what this change alters or breaks that the task did not ask for." No tool, no running code.
- **Tool:** the same sentence, plus the instructions `init` writes. At most three rounds of `check`.

Both answer with a list of at most ten findings, one sentence each, most serious first.

## Judging

The list items of both arms are shuffled together with the arm removed. Each is marked against the later fix: **names the break** or not. A
separate fresh agent marks them; I check its marks and report where I disagree.

- **Found:** an arm's list names the break.
- **Cost:** tokens and minutes per arm.

## Bar, fixed now

The tool is worth keeping in this form if it finds the break in **at least two cases more** than reading does, and in at least half the cases.
If reading does as well, the probes are not earning their cost and the design changes.

## Filter result and one change to the plan (before any arm ran)

Uncaught by the suites: 8 of 15 (helpdesk-5, healthchecks-8, mealie-11, mealie-13, paperless-ngx-16, -17, -21, pretix-1). Failing tests that were
new or renamed in the breaking commit did not pass on the old side, so by the rule they do not count.

The pick gave six, one of them `mealie`. **Mealie is not a Django project** and the tool under test only runs on Django; the design missed this.
It is dropped, which leaves five: helpdesk-5, pretix-1, healthchecks-8, paperless-ngx-16, paperless-ngx-17. The bar becomes: at least two cases
more than reading, and at least three of five.

## Limits known in advance

- Six cases at most: a direction, not a rate.
- Old, public commits: the model may remember them. The same for both arms.
- The task text is a commit message, shorter than a real request.
- The agents and the builder are the same model family.
