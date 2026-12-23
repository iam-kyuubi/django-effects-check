# Gate test protocol

Written before any result was seen. This is throwaway test code, not the product.

**Question:** does comparing effects (database rows, emails) between the old and new version of a
real change show anything that comparing HTTP responses or function values does not?

**Sample:** 6 open source apps (Django: healthchecks, linkding, babybuddy, bugsink. FastAPI: mealie,
lnbits), the 5 newest non-merge commits of each whose non-test application code really changed
(`select_changes.py`). Nobody looked at what a change does before selecting it. None is replaced later.
Apps were chosen because they run on SQLite and have a test suite, so they are easier than average.

**Method:** the base version's own tests run against both versions. Old runs twice and new runs twice.
A difference counts only if old agrees with old, new agrees with new, and old differs from new.
A second pass replays varied copies of recorded requests (Django only; FastAPI has no safe rollback).

**Same change, other tools:**
- api-shadow 0.x: its real diff engine and noise mask, fed the responses we recorded. This favours it,
  because it gets every test request and perfect state resets, which its proxy could not do.
- RealDiff v0.4.0: the released program, run on the same two commits with the same tests.

**Thresholds (all four needed):**

| | Continue if |
|---|---|
| Runs | at least 20 of 30 changes give a comparison (at least one test reached the changed code on both sides) |
| Right | at least 80% of the shown differences are real and reproducible |
| New | at least 3 changes with a database or email difference that neither other tool shows |
| Fast | median under 2 minutes for the comparison after setup |

**Rules for judging**
- A shown difference is one group: same change, same kind (response, database, email), same route or table.
- "Real" means reading the code change explains it. Noise, or an effect of our own recorder, is not real.
- Whether a difference was intended is noted separately and does not affect "real".
- An outgoing call difference is reported but does not count for "New".
- If an existing test already fails on the new version for the same reason, note it: plain tests would have caught it.
- Fixes to the runner are allowed until a change runs. After that, changes to filtering apply to all 30 and are listed.

## Changes after a trial run of the first change of each app, before the full run

Runner faults found, none about a specific difference: rows changed by a test without an HTTP request were read after
the rollback; test clients built on httpx2 were not recorded; healthchecks only turns on test settings under
`manage.py test`; line numbers in stored tracebacks counted as a difference. All results of the trial were discarded.
