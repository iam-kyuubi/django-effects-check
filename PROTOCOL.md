# Round two protocol: Django, database rows only

Written before any round two change was run. Round one (all effects, Django and FastAPI) is in `round1/` and
missed its threshold for correct differences: 36 of 46, 78%, needed 80%. This round uses new changes, not a re-count.

**Question:** if we show only changed database rows, are the differences right, and do they show anything
that comparing HTTP responses or function values does not?

**Sample:** 5 changes from each of 6 Django apps, chosen by `select_changes.py`: newest first, non-test code really
changed. For the three apps already used in round one (healthchecks, babybuddy, bugsink) selection starts
after the oldest round one change. The other three (wger, recipes, django-helpdesk) were not run before.
The noise rules were tuned on round one, so results are also reported separately for the three unseen apps.
`quicktest.py` (a test launcher in django-helpdesk) was added to the test-file filter after seeing the first list,
before any run. No change is replaced later.

**Method:** the base version's own tests run on both versions, each twice. A second pass replays varied copies of the
recorded requests. Rows added, deleted and updated are compared as sets per table. A column that differs between
two identical runs is ignored for that comparison. Row keys, secrets, random strings and exact times are masked.
Tables Django writes for itself are ignored: sessions, content types, permissions list, migrations, admin log.

**Same thresholds as round one (all four needed):**

| | Continue if |
|---|---|
| Runs | at least 20 of 30 changes give a comparison (at least one test reached the changed code on both sides) |
| Right | at least 80% of the shown differences are real and reproducible |
| New | at least 3 changes with a database difference that neither other tool shows |
| Fast | median under 2 minutes for the comparison after setup |

**Judging**
- One shown difference is one table in one change.
- "Real" means reading the code change explains it. Noise, or an effect of our own recorder, is not real.
- api-shadow "shows" a change if its diff engine reports a finding on it that carries the same effect.
- RealDiff v0.4.0 is run only on changes where we show a real difference, with the scope and Python 3.13
  workarounds from round one and a 40 minute limit. If it cannot analyse a change, that is reported as "no result",
  separately from "analysed and did not show it".
- Fewer than 5 shown differences in total means "Right" is not decided by a percentage worth trusting. It is then reported as undecided.
- Reported next to "New", without changing the threshold: how many of those changes an existing test already fails on
  for the same reason, and how many look unintended. These decide how much a pass is worth.

**Fixes:** setup and runner faults may be fixed until a change runs. Once any round two difference has been seen,
the masking and ignore rules are frozen.

**Known limits:** key values are masked, so a row linked to the wrong record is missed. A change to how far ahead a
date is set is missed. Tables above 1500 rows are skipped. At most 250 tests per change.
